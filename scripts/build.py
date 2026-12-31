"""Reproduce Codex plugins offline from pinned Git objects and a portable release."""
import argparse
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import posixpath
import re
import stat
import subprocess
import sys
from urllib.parse import unquote
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ".agents/plugins/marketplace.json"
SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
# Package boundaries are policy. Pins and display text live in sources.json.
PRODUCTS = {
    "cape": ("cape-principle", "The CAPE Principle", [], "Developer Tools"),
    "cape-render": ("cape-render", "CAPE Render", ["cape-render", "cape-verify"], "Design"),
    "creative-figma": ("creative-figma-cli", "Creative Figma CLI", ["creative-figma"], "Design"),
}
LEGAL = {"LICENSE.md", "docs/LICENSES/CC-BY-4.0.txt", "docs/LICENSES/CC0-1.0.txt"}
SEMVER = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"
DIGEST = r"[0-9a-f]{64}"

# The optional MCP plugin has its own version and source. It contributes no skill.
MCP = "cape-mcp"
MCP_ARCHIVE = "cape-principle-mcp-0.1.0.zip"
MCP_SHA256 = "f6f17a87faf4e23a7538e2b88a81ccf934e3bb23cad6a4e5016e231c2dbdd45f"
MCP_MANIFEST = {
    "$schema": SCHEMA,
    "name": MCP,
    "version": "0.1.0",
    "description": ("CAPE means Creative Agency, Predictable Execution. Review an agent’s tools or workflow, "
                    "inspect the evidence behind a claim or check a finite model offline. Requires Python 3.11 on PATH."),
    "author": {"name": "Rafael Caferati"},
    "homepage": "https://github.com/rcaferati/cape-mcp#readme",
    "repository": "https://github.com/rcaferati/cape-mcp",
    "license": "MIT AND CC-BY-4.0 AND CC0-1.0",
    "keywords": ["cape", "mcp", "agents", "architecture"],
    "extensions": {"com.openai": {
        "requires_local_executor": True,
        "interface": {
            "displayName": "CAPE MCP",
            "shortDescription": "Review agent decisions offline",
            "longDescription": (
                "CAPE means Creative Agency, Predictable Execution. Use it to review an agent’s tools or workflow "
                "when a useful choice disappears, actions have surprising effects, or verification consumes the budget. "
                "Decide what should be free to change and what must stay predictable. Read a claim, inspect its "
                "evidence or check a finite model directly."),
            "category": "Developer Tools",
            "defaultPrompt": [
                "Use CAPE to find which restrictions might explain why an agent keeps repeating the same layout. "
                "Check the evidence."
            ],
        },
    }},
}
MCP_LAUNCH = {
    "$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json",
    "mcpServers": {MCP: {
        "type": "stdio", "command": "python3.11",
        "args": ["-ISB", "${PLUGIN_ROOT}/server/cape_principle_mcp/bootstrap.py"],
        "cwd": "${PLUGIN_ROOT}",
    }},
}
MCP_MEMBERS = {
    "README.md", "NOTICE.md", "SECURITY.md", "CONTRIBUTING.md",
    "docs/usage.md", "docs/installation.md",
    "LICENSES/MIT.txt", "LICENSES/CC-BY-4.0.txt", "LICENSES/CC0-1.0.txt",
    "cape_principle_mcp/data/manifest.json", "cape_principle_mcp/data/collection.json",
    *("cape_principle_mcp/" + m + ".py" for m in (
        "__init__", "bootstrap", "calculators", "discovery", "finite", "knowledge",
        "loopback", "mcp_schemas", "rpc", "server", "worker")),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()


def unique(pairs):
    result = {}
    for key, item in pairs:
        require(key not in result, f"duplicate key {key}")
        result[key] = item
    return result


def unpack(data):
    return json.loads(data, object_pairs_hook=unique)


def fields(obj, keys):
    require(isinstance(obj, dict) and obj.keys() == set(keys.split()), f"expected fields {keys}")


def version(text):
    require(isinstance(text, str) and re.fullmatch(SEMVER, text), "expected stable x.y.z")
    return tuple(map(int, text.split(".")))


def skill_path(name, path):
    prefix = f"skills/{name}/"
    if not path.startswith(prefix):
        return False
    relative = path[len(prefix):]
    return (relative == "SKILL.md" or
            name == "cape" and bool(re.fullmatch(r"references/[a-z0-9-]+\.md", relative)) or
            name == "cape-render" and relative in {"agents/openai.yaml", "references/workflow.md"})


def validate_plugin(p, reserved):
    original = isinstance(p, dict) and p.get("name") == "creative-figma"
    fields(p, "name repository tag commit npm archiveSHA256 skillDigest files "
              "pluginVersion license attribution commands metadata" +
              (" upstreamPluginVersion" if original else ""))
    name = p["name"]
    require(name in PRODUCTS, "unknown plugin")
    repo, label, commands, category = PRODUCTS[name]
    require(p["repository"] == "rcaferati/" + repo, "unexpected upstream")
    require(re.fullmatch("v" + SEMVER, p["tag"]), "bad tag")
    require(re.fullmatch("[0-9a-f]{40}", p["commit"]), "expected full commit")
    require(re.fullmatch(DIGEST, p["archiveSHA256"]) and
            re.fullmatch(DIGEST, p["skillDigest"]), "bad digest")
    package = "creative-figma" if name == "creative-figma" else repo
    require(re.fullmatch(re.escape(package) + "@" + SEMVER, p["npm"]), "bad npm identity")
    if name == "cape-render":
        require(p["tag"][1:] == p["npm"].split("@")[1], "runtime/tag mismatch")
    version(p["pluginVersion"])
    if original:
        require(p["upstreamPluginVersion"] in reserved, "unreserved original plugin version")
        require(version(p["pluginVersion"]) > (0, 2, 1) and p["pluginVersion"] not in reserved,
                "version collides with original plugin")
    require(p["commands"] == commands, "runtime mismatch")
    terms = "CC-BY-4.0 AND CC0-1.0" if name == "cape" else "MIT"
    credit = "Rafael Caferati and CAPE contributors (2026)" if name == "cape" else "Rafael Caferati (2026)"
    require(p["license"] == terms and p["attribution"] == credit, "incorrect attribution")
    meta = p["metadata"]
    fields(meta, "description keywords extensions")
    fields(meta["extensions"], "com.openai")
    ext = meta["extensions"]["com.openai"]
    fields(ext, "requires_local_executor interface")
    require(ext["requires_local_executor"] is bool(commands), "local executor mismatch")
    ui = ext["interface"]
    fields(ui, "displayName shortDescription category defaultPrompt")
    require((ui["displayName"], ui["category"]) == (label, category), "wrong presentation")
    for group in (meta["keywords"], ui["defaultPrompt"]):
        require(isinstance(group, list) and group, "missing presentation values")
    for text in [meta["description"], ui["shortDescription"], *meta["keywords"], *ui["defaultPrompt"]]:
        require(isinstance(text, str) and text.strip() and text.isprintable(), "invalid display text")
    files = p["files"]
    require(isinstance(files, dict), "invalid file inventory")
    extras = LEGAL if name == "cape" else {"LICENSE"}
    if name == "creative-figma":
        extras = extras | {"plugin.json", CATALOG}
    require({f for f in files if not skill_path(name, f)} == extras, "unexpected upstream file")
    prefix = f"skills/{name}/"
    require(prefix + "SKILL.md" in files, "missing skill")
    if name == "cape-render":
        require(prefix + "agents/openai.yaml" in files, "missing Render metadata")
    for item in files.values():
        fields(item, "mode sha256")
        require(item["mode"] == "100644" and re.fullmatch(DIGEST, item["sha256"]), "invalid file pin")
    entries = sorted((key[len(prefix):], info["sha256"]) for key, info in files.items()
                     if key.startswith(prefix))
    require(sha(json.dumps(entries, separators=(",", ":")).encode()) == p["skillDigest"],
            "incorrect skill tree")


def inventory(raw, *, historical=False):
    spec = unpack(raw)
    require(isinstance(spec, dict) and type(spec.get("format")) is int, "missing format")
    if historical and spec["format"] == 1:
        # The first inventory pinned the original manifest to the product tag.
        fields(spec, "format marketplace displayName author policy plugins")
        original, = [p for p in spec["plugins"] if p["name"] == "creative-figma"]
        require("upstreamPluginVersion" not in original, "unexpected legacy version")
        original["upstreamPluginVersion"] = original["tag"][1:]
        spec["reservedOriginalVersions"] = {"creative-figma": [original["upstreamPluginVersion"]]}
        spec["format"] = 2
    fields(spec, "format marketplace displayName author policy plugins reservedOriginalVersions")
    require(spec["format"] == 2, "unsupported format")
    fields(spec["reservedOriginalVersions"], "creative-figma")
    reserved = spec["reservedOriginalVersions"]["creative-figma"]
    require(isinstance(reserved, list) and reserved and
            reserved == sorted(set(reserved), key=version), "invalid original version reservations")
    require((spec["marketplace"], spec["displayName"], spec["author"]) ==
            ("caferati", "Caferati", "Rafael Caferati"), "unexpected publisher")
    require(spec["policy"] == {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
            "unexpected installation policy")
    require(isinstance(spec["plugins"], list), "expected plugins")
    for p in spec["plugins"]:
        validate_plugin(p, reserved)
    require([p["name"] for p in spec["plugins"]] == list(PRODUCTS), "expected three unique IDs in order")
    return spec


def git(repo, *args):
    require(repo.is_dir(), f"missing local Git repository {repo.name}")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_NO_REPLACE_OBJECTS="1",
               GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="file")
    r = subprocess.run(["git", "-C", repo, "--no-pager", *args], capture_output=True, env=env,
                       stdin=subprocess.DEVNULL, timeout=30)
    require(r.returncode == 0, f"cannot read {repo.name} {args[0]} {args[-1]}")
    return r.stdout


def pinned(p, sources):
    repo = sources / p["repository"].split("/")[1]
    rev = p["commit"]
    tag = "refs/tags/" + p["tag"] + "^{commit}"
    require(git(repo, "rev-parse", "--verify", tag).decode().strip() == rev, "release tag moved")
    if p["name"] == "creative-figma":
        # Check the runtime in the pinned Git tree, independently of both manifests.
        row = git(repo, "ls-tree", rev, "--", "package.json")
        require(row.startswith(b"100644 blob "), "missing or unsafe runtime manifest")
        runtime = unpack(git(repo, "cat-file", "blob", rev + ":package.json"))
        require(runtime["name"] == p["name"] and
                runtime["version"] == p["npm"].split("@")[1], "runtime manifest mismatch")
    paths = ["skills"] + [key for key in p["files"] if not key.startswith("skills/")]
    rows = git(repo, "ls-tree", "-rz", rev, "--", *paths).split(b"\0")
    blobs = {}
    for row in filter(None, rows):
        info, path = row.decode().split("\t", 1)
        mode, kind, oid = info.split()
        require(mode == "100644" and kind == "blob" and path in p["files"], f"unapproved file {path}")
        data = git(repo, "cat-file", "blob", oid)
        require(sha(data) == p["files"][path]["sha256"], f"digest mismatch {path}")
        blobs[path] = data
    require(blobs.keys() == p["files"].keys(), f"missing files for {p['name']}")
    return blobs


def check_links(files):
    """Validate relative Markdown links and anchors in a generated package."""
    count = 0
    for path, data in files.items():
        if not path.endswith(".md"):
            continue
        for link in re.findall(r"\]\(([^)]+)\)", data.decode()):
            if link.startswith("https://"):
                continue
            href, _, fragment = unquote(link).partition("#")
            dest = posixpath.normpath(posixpath.join(posixpath.dirname(path), href)) if href else path
            require(dest in files, f"broken link {path} -> {link}")
            if fragment:
                content = files[dest].decode()
                anchors = set(re.findall(r'<a id="([^"]+)">', content))
                for heading in re.findall(r"^#+ (.*)$", content, re.M):
                    anchors.add(re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-"))
                require(fragment in anchors, f"missing anchor {link}")
            count += 1
    return count


def check_original_catalog(spec, data):
    """Allow the original root plus only the reviewed, commit-pinned sibling routes."""
    catalog = unpack(data)
    fields(catalog, "name interface plugins")
    require(catalog["name"] == spec["marketplace"] and
            catalog["interface"] == {"displayName": spec["displayName"]}, "wrong marketplace")
    require(isinstance(catalog["plugins"], list), "invalid original entries")
    seen = set()
    for entry in catalog["plugins"]:
        fields(entry, "name source policy category")
        name = entry["name"]
        require(name in PRODUCTS and name not in seen, "unknown or duplicate original entry")
        seen.add(name)
        require(entry["policy"] == spec["policy"] and entry["category"] == PRODUCTS[name][3],
                "original catalog policy drift")
        if name == "creative-figma":
            require(entry["source"] == {"source": "local", "path": "./"}, "original source moved")
        else:
            source = entry["source"]
            fields(source, "source url path sha")
            require(source["source"] == "git-subdir" and
                    source["url"] == "https://github.com/rcaferati/agent-plugins.git" and
                    source["path"] == "plugins/" + name and
                    re.fullmatch("[0-9a-f]{40}", source["sha"]) and source["sha"] != "0"*40,
                    "unexpected sibling source or pin")
    require("creative-figma" in seen, "missing original plugin")


def package(spec, p, blobs):
    name = p["name"]
    url = "https://github.com/" + p["repository"]
    meta = p["metadata"]
    manifest = {"$schema": SCHEMA, "name": name, "version": p["pluginVersion"],
                "description": meta["description"], "author": {"name": spec["author"]},
                "homepage": url + "#readme", "repository": url, "license": p["license"],
                "keywords": meta["keywords"], "extensions": meta["extensions"]}
    if name == "creative-figma":
        original = unpack(blobs["plugin.json"])
        require(original["version"] == p["upstreamPluginVersion"], "wrong upstream version")
        require(manifest == dict(original, version=p["pluginVersion"]), "Creative Figma metadata drift")
        check_original_catalog(spec, blobs[CATALOG])
    result = {k: v for k, v in blobs.items() if k.startswith("skills/")}
    require(result[f"skills/{name}/SKILL.md"].startswith(f"---\nname: {name}\ndescription: ".encode()),
            "wrong skill name or frontmatter")
    result["plugin.json"] = encode(manifest)
    if name == "cape":
        for key in LEGAL - {"LICENSE.md"}:
            result[key.removeprefix("docs/")] = blobs[key]
        commit = p["commit"]
        result["NOTICE.md"] = f"""# The CAPE Principle for Agentic Systems

{p['attribution']}. The skill and its ten references are reproduced unchanged from [the research release]({url}/tree/{commit}/skills/cape).

The [guide](skills/cape/references/guide.md) carries the [CC0 1.0 dedication](LICENSES/CC0-1.0.txt). The instructions and remaining references carry [CC BY 4.0](LICENSES/CC-BY-4.0.txt). Keep the credit, notices, source and license when sharing that writing. Identify any changes.

See the [original terms]({url}/blob/{commit}/LICENSE.md) for the complete attribution policy. The marketplace manifest is MIT licensed.
""".encode()
    else:
        require(b"MIT License" in blobs["LICENSE"] and b"Rafael Caferati" in blobs["LICENSE"],
                "missing MIT notice")
        result["LICENSE"] = blobs["LICENSE"]
    check_links(result)
    return {f"plugins/{name}/{key}": data for key, data in result.items()}


def mcp_package(sources):
    path = sources / MCP_ARCHIVE
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_size == 713523, "unexpected MCP archive")
    raw = path.read_bytes()
    require(sha(raw) == MCP_SHA256, "MCP archive digest mismatch")
    with ZipFile(BytesIO(raw)) as archive:
        require(sorted(archive.namelist()) == sorted(MCP_MEMBERS), "unexpected MCP inventory")
        require(all(item.external_attr >> 16 == 0o100644 for item in archive.infolist()),
                "unexpected MCP member mode")
        files = {"server/" + name: archive.read(name) for name in sorted(MCP_MEMBERS)}
    files["plugin.json"] = encode(MCP_MANIFEST)
    files["mcp.json"] = encode(MCP_LAUNCH)
    check_links(files)
    return {f"plugins/{MCP}/{key}": data for key, data in files.items()}


def generate(spec, sources, only=None):
    result = {}
    entries = []
    for p in spec["plugins"]:
        name = p["name"]
        if only and only != name:
            continue
        result.update(package(spec, p, pinned(p, sources)))
        ui = p["metadata"]["extensions"]["com.openai"]["interface"]
        entries.append({"name": name, "source": {"source": "local", "path": "./plugins/" + name},
                        "policy": spec["policy"], "category": ui["category"]})
    if only in (None, MCP):
        result.update(mcp_package(sources))
        entries.append({"name": MCP, "source": {"source": "local", "path": "./plugins/" + MCP},
                        "policy": spec["policy"], "category": "Developer Tools"})
    if not only:
        result[CATALOG] = encode({"name": spec["marketplace"],
                                  "interface": {"displayName": spec["displayName"]}, "plugins": entries})
    require(result, "no matching package")
    return result


def generated_tree(root, only=None):
    paths = ["plugins/" + only] if only else ["plugins", ".agents"]
    result = {}
    for path in paths:
        folder = root / path
        require(not (root / "plugins").is_symlink(), "linked plugins folder")
        require(not folder.is_symlink() and folder.is_dir(), f"missing or linked directory {path}")
        for child in folder.rglob("*"):
            require(not child.is_symlink(), f"symlink {child}")
            if child.is_dir():
                require(any(child.iterdir()), f"empty directory {child}")
                continue
            mode = child.stat().st_mode
            require(stat.S_ISREG(mode) and not mode & 0o7111, f"invalid file mode {child}")
            result[child.relative_to(root).as_posix()] = child.read_bytes()
    return result


def compare(expected, actual):
    delta = [key for key in sorted(set(expected) | set(actual)) if expected.get(key) != actual.get(key)]
    require(not delta, "generated files differ: " + ", ".join(delta))


def release_guard(spec, files, old_spec, old_files, only=None):
    """Compare with the last reviewed tree, including the plugin's own catalog entry."""
    def part(tree, name):
        return {key: data for key, data in tree.items() if key.startswith(f"plugins/{name}/")}

    if only in (None, MCP):
        def adapter(tree, *, previous=False):
            payload = part(tree, MCP)
            entry = None
            if CATALOG in tree:
                rows = [e for e in unpack(tree[CATALOG])["plugins"] if e["name"] == MCP]
                require(len(rows) == int(bool(payload)), "inconsistent MCP catalog")
                entry = rows[0] if rows else None
            elif only is None:
                raise ValueError("missing catalog")
            if previous and not payload:
                return None, None
            require(f"plugins/{MCP}/plugin.json" in payload, "missing MCP manifest")
            plugin = unpack(payload[f"plugins/{MCP}/plugin.json"])
            require(plugin["name"] == MCP, "wrong MCP identity")
            return version(plugin["version"]), entry

        new_version, new_entry = adapter(files)
        old_version, old_entry = adapter(old_files, previous=True)
        if old_version is not None:
            require(new_version >= old_version, "MCP downgrade")
            if new_version == old_version:
                require(part(files, MCP) == part(old_files, MCP), "MCP changed without a new plugin version")
                require(only == MCP or new_entry == old_entry, "MCP catalog drift")

    if only in (None, "creative-figma"):
        prior = set(old_spec["reservedOriginalVersions"]["creative-figma"])
        current = set(spec["reservedOriginalVersions"]["creative-figma"])
        require(prior <= current, "removed original version reservation")
        old_wrapper = next(p for p in old_spec["plugins"] if p["name"] == "creative-figma")
        require(all(version(v) > version(old_wrapper["pluginVersion"]) for v in current - prior),
                "reservation overlaps earlier wrapper versions")
    for p, old in zip(spec["plugins"], old_spec["plugins"], strict=True):
        name = p["name"]
        if only and only != name:
            continue
        new_v, old_v = version(p["pluginVersion"]), version(old["pluginVersion"])
        require(new_v >= old_v, f"{name} downgrade")
        if new_v == old_v:
            require(p == old and part(files, name) == part(old_files, name),
                    f"{name} changed without a new plugin version")
            if not only:
                def entry(tree):
                    return next(e for e in unpack(tree[CATALOG])["plugins"] if e["name"] == name)
                require(entry(files) == entry(old_files), f"{name} catalog drift")


def previous(repo, commit):
    require(re.fullmatch("[0-9a-f]{40}", commit), "supply a full baseline commit")
    spec = inventory(git(repo, "show", commit + ":sources.json"), historical=True)
    result = {}
    for row in git(repo, "ls-tree", "-rz", commit, "--", ".agents", "plugins").split(b"\0"):
        if row:
            info, path = row.decode().split("\t", 1)
            mode, kind, oid = info.split()
            require((mode, kind) == ("100644", "blob"), "unsafe previous release")
            result[path] = git(repo, "cat-file", "blob", oid)
    return spec, result


def write_new(root, data):
    root.mkdir(exist_ok=False)
    for path, raw in sorted(data.items()):
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(raw)
        target.chmod(0o644)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True, help="directory of tagged Git repositories and MCP ZIP")
    parser.add_argument("--only", choices=(*PRODUCTS, MCP), help="build one plugin without its siblings")
    parser.add_argument("--out", type=Path, help="new folder to create instead of checking this tree")
    parser.add_argument("--previous", help="reviewed marketplace commit to enforce version boundaries")
    args = parser.parse_args()
    path = ROOT / "sources.json"
    require(not path.is_symlink(), "linked inventory")
    spec = inventory(path.read_bytes())
    files = generate(spec, args.sources, args.only)
    if args.previous:
        release_guard(spec, files, *previous(ROOT, args.previous), args.only)
    if args.out:
        write_new(args.out, files)
    compare(files, generated_tree(args.out or ROOT, args.only))
    print(f"Verified {len(files)} files for {args.only or spec['displayName']}.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        sys.exit(f"Build refused: {exc}")
