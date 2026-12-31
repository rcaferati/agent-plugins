"""Run with Python 3.11+, the three tagged repositories and the portable MCP ZIP."""
from copy import deepcopy
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build as b

SOURCES = Path(sys.argv.pop(1)).resolve() if len(sys.argv) > 1 else None
RAW = (ROOT / "sources.json").read_bytes()
SPEC = b.inventory(RAW)


class Catalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not SOURCES or not SOURCES.is_dir():
            raise ValueError("Pass the local source directory as the first argument")
        cls.files = b.generate(SPEC, SOURCES)

    def test_rebuild_and_independent_packages(self):
        self.assertEqual(self.files, b.generated_tree(ROOT))
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for name in ("first", "second"):
                out = root / name
                b.write_new(out, b.generate(SPEC, SOURCES))
                self.assertEqual(b.generated_tree(out), self.files)
                with self.assertRaises(FileExistsError):
                    b.write_new(out, self.files)
            for plugin in SPEC["plugins"]:
                name = plugin["name"]
                repo = plugin["repository"].split("/")[1]
                single = root / name
                single.mkdir()
                (single / repo).symlink_to(SOURCES / repo, target_is_directory=True)
                subset = b.generate(SPEC, single, name)
                self.assertEqual(subset, b.generated_tree(ROOT, name))
                self.assertEqual(sum(p.endswith("/SKILL.md") for p in subset), 1)
                links = b.check_links({p: data for p, data in subset.items() if "/skills/" in p})
                self.assertEqual(links, {"cape": 57, "cape-render": 2, "creative-figma": 0}[name])

    def test_invalid_inventory(self):
        with self.assertRaises(ValueError):
            b.inventory(RAW.replace(b'"format":', b'"format": 1, "format":'))
        with self.assertRaises(ValueError):
            b.inventory(RAW.replace(b'"LICENSE.md":', b'"LICENSE.md": {}, "LICENSE.md":'))
        changes = [
            ("", "format", 1), ("reservedOriginalVersions", "creative-figma", []),
            ("reservedOriginalVersions", "creative-figma", ["0.2.1", "0.2.1"]),
            ("reservedOriginalVersions", "creative-figma", ["0.2.1", "0.2.3-rc"]),
            ("plugins/2", "upstreamPluginVersion", "0.2.0"),
            ("", "unknown", True), ("", "marketplace", "Caferati"),
            ("policy", "installation", "INSTALLED_BY_DEFAULT"),
            ("plugins/0", "name", "CAPE"), ("plugins/0", "tag", "main"),
            ("plugins/1", "name", "cape"), ("plugins/1", "pluginVersion", "01.2.3"),
            ("plugins/2", "pluginVersion", "0.2.1"), ("plugins/2", "license", "CC0-1.0"),
            ("plugins/2", "commands", []), ("plugins/2", "commit", "HEAD"),
            ("plugins/1", "npm", "cape-render@0.1.2"), ("plugins/0", "skillDigest", "0"*64),
            ("plugins/0/files/LICENSE.md", "mode", "100755"),
            ("plugins/0/files", "../escape", {"sha256": "0"*64, "mode": "100644"}),
            ("plugins/0/metadata", "hooks", {}), ("plugins/1/metadata/extensions", "extra", {}),
            ("plugins/1/metadata/extensions/com.openai", "requires_local_executor", False),
            ("plugins/0/metadata/extensions/com.openai/interface", "unknown", "ignored"),
            ("plugins/0/metadata/extensions/com.openai/interface", "displayName", "Other"),
        ]
        for path, key, value in changes:
            spec = deepcopy(SPEC)
            ref = spec
            for part in filter(None, path.split("/")):
                ref = ref[int(part)] if isinstance(ref, list) else ref[part]
            ref[key] = value
            with self.subTest(path=path, key=key), self.assertRaises(ValueError):
                b.inventory(b.encode(spec))
        bad = deepcopy(SPEC)
        bad["plugins"][1] = bad["plugins"][0]
        with self.assertRaises(ValueError):
            b.inventory(b.encode(bad))

    def test_mcp_is_independent_and_complete(self):
        with tempfile.TemporaryDirectory() as folder:
            isolated = Path(folder)
            zip_path = isolated / b.MCP_ARCHIVE
            shutil.copyfile(SOURCES / b.MCP_ARCHIVE, zip_path)
            files = b.generate(SPEC, isolated, "cape-mcp")
            self.assertEqual(files, b.generated_tree(ROOT, "cape-mcp"))
            prefix = "plugins/cape-mcp/"
            with ZipFile(zip_path) as archive:
                expected = {prefix + "server/" + key: archive.read(key) for key in archive.namelist()}
            self.assertEqual(len(expected), 22)
            self.assertEqual(files.keys() - expected.keys(), {prefix + "plugin.json", prefix + "mcp.json"})
            self.assertEqual(expected, {key: files[key] for key in expected})
            plugin = b.unpack(files[prefix + "plugin.json"])
            self.assertEqual(plugin["name"], "cape-mcp")
            self.assertIs(plugin["extensions"]["com.openai"]["requires_local_executor"], True)
            self.assertEqual(plugin["license"], "MIT AND CC-BY-4.0 AND CC0-1.0")
            launch = b.unpack(files[prefix + "mcp.json"])
            self.assertEqual(launch["mcpServers"], {"cape-mcp": {
                "type": "stdio", "command": "python3.11", "cwd": "${PLUGIN_ROOT}",
                "args": ["-ISB", "${PLUGIN_ROOT}/server/cape_principle_mcp/bootstrap.py"],
            }})
            catalog = b.unpack(self.files[b.CATALOG])["plugins"]
            self.assertEqual([e["name"] for e in catalog], [*b.PRODUCTS, "cape-mcp"])
            self.assertEqual(catalog[-1], dict(name="cape-mcp", source=dict(source="local",
                              path="./plugins/cape-mcp"), policy=SPEC["policy"], category="Developer Tools"))

    def test_mcp_rejects_unverified_archive(self):
        with tempfile.TemporaryDirectory() as folder:
            isolated = Path(folder)
            archive = isolated / b.MCP_ARCHIVE
            source = SOURCES / b.MCP_ARCHIVE
            with self.assertRaises(FileNotFoundError):
                b.generate(SPEC, isolated, b.MCP)
            archive.symlink_to(source.resolve())
            with self.assertRaises(ValueError):
                b.generate(SPEC, isolated, b.MCP)
            archive.unlink()
            raw = source.read_bytes()
            for damaged in (raw[:-1], raw[:-1] + bytes([raw[-1] ^ 1])):
                archive.write_bytes(damaged)
                with self.assertRaises(ValueError):
                    b.generate(SPEC, isolated, b.MCP)

    def test_mcp_release_boundary(self):
        prefix = "plugins/cape-mcp/"
        first = {k: v for k, v in self.files.items() if not k.startswith(prefix)}
        catalog = b.unpack(first[b.CATALOG])
        catalog["plugins"].pop()
        first[b.CATALOG] = b.encode(catalog)
        b.release_guard(SPEC, self.files, SPEC, first)
        b.release_guard(SPEC, self.files, SPEC, self.files)
        b.release_guard(SPEC, b.generated_tree(ROOT, b.MCP), SPEC, self.files, b.MCP)
        for target in ("mcp.json", "server/cape_principle_mcp/bootstrap.py", "skills/cape/SKILL.md"):
            altered = self.files | {prefix + target: b"unexpected"}
            for only in (None, b.MCP):
                with self.assertRaisesRegex(ValueError, "MCP changed"):
                    b.release_guard(SPEC, altered, SPEC, self.files, only)
        bad = b.unpack(self.files[b.CATALOG])
        bad["plugins"][-1]["policy"]["installation"] = "INSTALLED_BY_DEFAULT"
        with self.assertRaisesRegex(ValueError, "catalog drift"):
            b.release_guard(SPEC, self.files | {b.CATALOG: b.encode(bad)}, SPEC, self.files)
        with self.assertRaisesRegex(ValueError, "inconsistent MCP"):
            b.release_guard(SPEC, self.files, SPEC, first | {b.CATALOG: self.files[b.CATALOG]})
        with self.assertRaisesRegex(ValueError, "missing MCP manifest"):
            b.release_guard(SPEC, first, SPEC, self.files)
        key = prefix + "plugin.json"
        x, y, z = b.version(b.MCP_MANIFEST["version"])
        later = self.files | {key: b.encode(dict(b.MCP_MANIFEST, version=f"{x}.{y}.{z + 1}"))}
        b.release_guard(SPEC, later, SPEC, self.files)
        with self.assertRaisesRegex(ValueError, "MCP downgrade"):
            b.release_guard(SPEC, self.files, SPEC, later)

    def test_bad_sources(self):
        for key, value in [("commit", "0"*40), ("tag", "v999.0.0")]:
            bad = deepcopy(SPEC)
            bad["plugins"][0][key] = value
            with self.assertRaises(ValueError):
                b.generate(bad, SOURCES)
        bad = deepcopy(SPEC)
        bad["plugins"][1]["files"]["LICENSE"]["sha256"] = "0"*64
        with self.assertRaises(ValueError):
            b.generate(bad, SOURCES)
        with tempfile.TemporaryDirectory() as td, self.assertRaises(ValueError):
            b.generate(SPEC, Path(td))
        bad = deepcopy(SPEC)
        bad["plugins"][2]["metadata"]["description"] = "Changed meaning"
        with self.assertRaises(ValueError):
            b.generate(bad, SOURCES)

    def test_catalog_drift(self):
        for path, value in [("name", "Cape"), ("name", "creative-figma"),
                            ("source", {"source": "local", "path": "./plugins/missing"}),
                            ("extra", True), ("policy", {})]:
            bad = self.files.copy()
            catalog = b.unpack(bad[b.CATALOG])
            catalog["plugins"][0][path] = value
            bad[b.CATALOG] = b.encode(catalog)
            with self.assertRaises(ValueError):
                b.compare(self.files, bad)

    def test_original_catalog(self):
        original = b.unpack(b.pinned(SPEC["plugins"][2], SOURCES)[b.CATALOG])
        root, = [e for e in original["plugins"] if e["name"] == "creative-figma"]
        cape, render = b.unpack(self.files[b.CATALOG])["plugins"][:2]
        for i, entry in enumerate([cape, render], 1):
            entry["source"] = {"source": "git-subdir",
                               "url": "https://github.com/rcaferati/agent-plugins.git",
                               "path": "plugins/" + entry["name"], "sha": str(i)*40}

        def validate(entries):
            b.check_original_catalog(SPEC, b.encode(dict(original, plugins=entries)))

        for entries in ([root], [root, cape], [render, root], [cape, root, render]):
            validate(entries)
        for entries in ([], [cape], [root, root], [root, cape, cape],
                        [root, dict(cape, name="other")], [root, dict(cape, category="Design")],
                        [dict(root, source={"source": "local", "path": "./other"})],
                        [dict(root, policy={})], [root, dict(render, policy={})]):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                validate(entries)
        for key, value in [("url", "https://example.org/other.git"), ("source", "local"),
                           ("ref", "main"), ("path", "plugins/cape-render"),
                           ("sha", "main"), ("sha", "0"*40), ("sha", "a"*39)]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                validate([root, dict(cape, source=cape["source"] | {key: value})])
        for change in ({"name": "other"}, {"interface": {}}, {"extra": True}):
            with self.assertRaises(ValueError):
                b.check_original_catalog(SPEC, b.encode(original | change))

    def test_original_and_compact_versions(self):
        p = SPEC["plugins"][2]
        blobs = b.pinned(p, SOURCES)
        original = b.unpack(blobs["plugin.json"])
        self.assertEqual(original["version"], p["upstreamPluginVersion"])
        major = max(b.version(v)[0] for v in
                    [*SPEC["reservedOriginalVersions"]["creative-figma"], p["pluginVersion"]]) + 1
        full, wrapper = f"{major}.0.0", f"{major}.0.1"
        later = dict(original, version=full)
        changed = blobs | {"plugin.json": b.encode(later)}
        with self.assertRaisesRegex(ValueError, "wrong upstream version"):
            b.package(SPEC, p, changed)
        trial = deepcopy(SPEC)
        trial["reservedOriginalVersions"]["creative-figma"].append(full)
        trial["plugins"][2].update(upstreamPluginVersion=full, pluginVersion=wrapper)
        trial = b.inventory(b.encode(trial))
        package = b.package(trial, trial["plugins"][2], changed)
        compact = b.unpack(package["plugins/creative-figma/plugin.json"])
        self.assertEqual(compact, dict(original, version=wrapper))
        collision = deepcopy(SPEC)
        collision["plugins"][2]["pluginVersion"] = SPEC["reservedOriginalVersions"]["creative-figma"][-1]
        with self.assertRaisesRegex(ValueError, "collides"):
            b.inventory(b.encode(collision))
        with self.assertRaisesRegex(ValueError, "runtime manifest mismatch"):
            b.pinned(dict(p, npm=p["npm"]+"0"), SOURCES)

    def test_version_history(self):
        # Model the first schema transition independently of later upstream releases.
        current = deepcopy(SPEC)
        current["plugins"][2].update(tag="v0.2.1", upstreamPluginVersion="0.2.1", pluginVersion="0.2.2")
        current["reservedOriginalVersions"]["creative-figma"] = ["0.2.1", "0.2.3"]
        old = deepcopy(current)
        old["format"] = 1
        del old["reservedOriginalVersions"]
        del old["plugins"][2]["upstreamPluginVersion"]
        with self.assertRaises(ValueError):
            b.inventory(b.encode(old))
        legacy = b.inventory(b.encode(old), historical=True)
        b.release_guard(current, self.files, legacy, self.files)
        with self.assertRaisesRegex(ValueError, "removed original"):
            b.release_guard(legacy, self.files, current, self.files)
        later = deepcopy(current)
        later["plugins"][2]["pluginVersion"] = "0.2.4"
        later["reservedOriginalVersions"]["creative-figma"].insert(1, "0.2.2")
        with self.assertRaisesRegex(ValueError, "overlaps"):
            b.release_guard(b.inventory(b.encode(later)), self.files, current, self.files)

    def test_installation_routes(self):
        readme = (ROOT / "README.md").read_text()
        primary, alternate = readme.split("### Alternative for a local checkout")
        self.assertEqual([s for s in primary.splitlines() if s.startswith("codex ")], [
            "codex plugin marketplace list",
            "codex plugin marketplace add rcaferati/agent-plugins",
            "codex plugin list --available --json",
            *[f"codex plugin add {name}@caferati" for name in b.PRODUCTS],
            "codex plugin add cape-mcp@caferati",
        ])
        self.assertIn('codex plugin marketplace add "$(pwd -P)"', alternate)
        self.assertIn("keep that registration", primary)
        self.assertIn("portable and plugin copies", primary)
        self.assertLess(primary.index("codex mcp list --json"), primary.index("codex plugin add cape-mcp@caferati"))
        self.assertIn("codex plugin remove cape-mcp@caferati", primary)

    def test_files_and_links(self):
        name = "plugins/cape/skills/cape/SKILL.md"
        for attack in ("symlink", "executable", "extra", "missing", "edited", "subtree", "unknown catalog"):
            with self.subTest(attack=attack), tempfile.TemporaryDirectory() as folder:
                root = Path(folder) / "build"
                b.write_new(root, self.files)
                file = root / name
                if attack == "symlink":
                    file.unlink()
                    file.symlink_to(ROOT / name)
                elif attack == "executable":
                    file.chmod(0o755)
                elif attack == "extra":
                    (file.parent / "unlisted.md").touch()
                elif attack == "missing":
                    (file.parent / "references/guide.md").unlink()
                elif attack == "edited":
                    file.write_bytes(file.read_bytes() + b"\n")
                elif attack == "subtree":
                    shutil.rmtree(root / "plugins/cape-render")
                else:
                    (root / ".agents/extra.json").touch()
                with self.assertRaises(ValueError):
                    b.compare(self.files, b.generated_tree(root))
        for link in ("missing.md", "#missing", "../escape", "file:///private-key"):
            with self.assertRaises(ValueError):
                b.check_links({"SKILL.md": f"[wrong]({link})".encode()})

    def test_independent_upgrade(self):
        for i, name in enumerate(b.PRODUCTS):
            with self.subTest(name=name):
                spec = deepcopy(SPEC)
                p = spec["plugins"][i]
                x, y, z = b.version(p["pluginVersion"])
                while f"{x}.{y}.{z+1}" in spec["reservedOriginalVersions"].get(name, []):
                    z += 1
                p["pluginVersion"] = f"{x}.{y}.{z+1}"
                files = b.generate(b.inventory(b.encode(spec)), SOURCES)
                changed = {k for k in self.files if files[k] != self.files[k]}
                self.assertEqual(changed, {f"plugins/{name}/plugin.json"})
                b.release_guard(spec, files, SPEC, self.files)
                with self.assertRaises(ValueError):
                    b.release_guard(SPEC, self.files, spec, files)
                with self.assertRaises(ValueError):
                    b.release_guard(SPEC, files, SPEC, self.files)
                with self.assertRaises(ValueError):
                    b.release_guard(SPEC, dict(self.files, **{f"plugins/{name}/extra": b""}),
                                    SPEC, self.files)


if __name__ == "__main__":
    unittest.main()
