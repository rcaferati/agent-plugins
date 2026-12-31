# Caferati agent plugins

Use **CAPE** to compare agent architectures, diagnose a limitation or turn a conclusion into project guidance. Its seven recipes and fifteen conclusions work without the CAPE CLI. The two drawing tools below use separate local commands.

## Start with CAPE

Check for an existing `cape` skill first. If the enabled copy is the one you want, use it. For example, ask your agent “All three drafts use the same layout. Which CAPE conclusions could explain the repetition? Check what the tool allowed and propose one test.”

**GitHub Copilot CLI** · Run `copilot skill list --json` in the project. An existing project or personal skill can take precedence over a plugin. If you need a copy, follow the portable instructions below. If you installed a plugin, also check `copilot plugin list --json`. Verify the source and enabled state in a fresh session.

**Gemini CLI** · Run `gemini skills list` from the trusted project root. Check the location. A nested directory can select a personal copy instead. Gemini prefers project skills over personal skills and `.agents` over `.gemini` within each scope. For a Gemini-only installation, use the reviewed skill folder with `gemini skills install "$checkout/skills/cape" --scope workspace` or choose `--scope user`. Here `$checkout` is the absolute path to a local checkout of the [CAPE research release](https://github.com/rcaferati/cape-principle/tree/v1.0.0).

**Codex** · Check your skills and installed plugins. If you need CAPE, use the Caferati marketplace below or the portable skill. Choose one route.

### Portable skill

Use the complete [CAPE skill folder](https://github.com/rcaferati/cape-principle/tree/v1.0.0/skills/cape), including all ten references. For one project, place it at `.agents/skills/cape` in the project root. For personal use, place it at `~/.agents/skills/cape`. Restart the client and verify the selected copy.

Before installing, check the project and home directories for existing copies in `.agents/skills`, `.gemini/skills` and your client's own skill directory. Preserve any local changes. An unattended installation can replace a customized folder. Removing a shared copy affects every client using it. For a Gemini-native installation, check the scope and use `gemini skills uninstall cape --scope workspace` or `--scope user`. Check again for a previously hidden copy.

## Codex catalog

| I want to… | Codex plugin | What it needs |
| --- | --- | --- |
| Compare agent workflows, diagnose a limitation or write a project brief | [The CAPE Principle](plugins/cape/skills/cape/SKILL.md) · `cape@caferati` | The guidance works offline. The [CAPE CLI](https://www.npmjs.com/package/cape-principle/v/0.1.0) is optional. |
| Draw a series, revise a recipe or compare saved images | [CAPE Render](plugins/cape-render/skills/cape-render/SKILL.md) · `cape-render@caferati` | [CAPE Render 0.1.1](https://github.com/rcaferati/cape-render/tree/v0.1.1) provides `cape-render` and `cape-verify`. |
| Preview a drawing locally and deliver editable Figma layers | [Creative Figma CLI](plugins/creative-figma/skills/creative-figma/SKILL.md) · `creative-figma@caferati` | [Creative Figma CLI 0.2.1](https://github.com/rcaferati/creative-figma-cli/tree/v0.2.1) includes its own renderer. Only editor operations need a connected Figma file. |
| Query the research, trace a claim or check a finite model | [CAPE MCP](plugins/cape-mcp/server/docs/usage.md) · `cape-mcp@caferati` | Twelve read-only tools. Codex needs a trusted `python3.11` on its PATH. The server runs locally over stdio. |

## Install in Codex

Use a Codex CLI with `codex plugin` support. Check for an existing Caferati marketplace first.

```sh
codex plugin marketplace list
```

**If `caferati` is missing**, register the shared marketplace once from GitHub. An existing CLI installation can stay in place.

```sh
codex plugin marketplace add rcaferati/agent-plugins
```

**If `caferati` is already listed**, keep that registration and skip the command above. This includes registrations from `rcaferati/creative-figma-cli`. Codex rejects a second source with the same name.

Check which plugins your source offers and which are already installed.

```sh
codex plugin list --available --json
```

**Already using a portable skill?** Keep one copy of each skill. Codex can load both the portable and plugin copies. For example, if you already use portable Creative Figma and CAPE Render, add only `cape@caferati` to get CAPE.

Run only the lines for available plugins you want to add.

```sh
codex plugin add cape@caferati
codex plugin add cape-render@caferati
codex plugin add creative-figma@caferati
```

Start a new Codex session and check that each selected skill appears once. If a command is missing, use the corresponding product’s installation guide above. The marketplace never installs npm packages or a browser.

If your original catalog lacks a plugin, keep your registration and use the [portable CAPE skill](https://github.com/rcaferati/cape-principle/tree/v1.0.0/skills/cape) or [portable Render skill](https://github.com/rcaferati/cape-render/tree/v0.1.1/skills/cape-render). Copy the entire skill folder, including its references.

### Optional CAPE MCP server

The server works independently or alongside the CAPE skill. It bundles the [portable runtime](plugins/cape-mcp/server/README.md) and supplies no extra skill. Before adding it, run `codex mcp list --json` and inspect configured names, commands and active plugins. Skip installation if CAPE is already served under `cape` or another alias, or if `cape-mcp` is occupied, even by a disabled entry. On the tested client a manual `cape-mcp` registration took precedence. Confirm that Codex resolves `python3.11` to a trusted interpreter.

```sh
codex plugin add cape-mcp@caferati
```

In a fresh session, verify that all twelve tools are available. Try `get_conclusion` with `{"id":"13"}` and check the source. Your client may forward inputs or results to its provider. Review the [privacy guidance](plugins/cape-mcp/server/SECURITY.md). To remove only the adapter, run `codex plugin remove cape-mcp@caferati` and check the remaining tools and skills in a new session.

### Alternative for a local checkout

To test a local copy in a fresh profile, use its absolute path in place of the GitHub registration. Run this from the repository root and keep the checkout in place.

```sh
codex plugin marketplace add "$(pwd -P)"
codex plugin list --available --json
```

## Try one task

- **CAPE** — “Which decisions must still be possible after this handoff? Use the CAPE recipe on future freedom to check the plan.”
- **CAPE Render** — “Draw two colorways of the same poster. Keep the type and placement fixed. Compare both local prints.”
- **Creative Figma** — “Preview Night Bloom locally. Show me the image and keep the editor closed.”

For local drawing, use Node.js 22.13 or later. On macOS, both tools share a private render engine. If it is missing on Apple silicon, follow the setup guide for the tool you have installed, either [standalone CAPE Render](https://github.com/rcaferati/cape-render/blob/v0.1.1/docs/cli.md#macos-engine) or [Creative Figma’s bundled renderer](https://github.com/rcaferati/creative-figma-cli/blob/v0.2.1/docs/cape.md#macos-previews). Install the engine only once. Leave desktop Chrome closed. The generic browser path advice in the Render reference applies to other platforms. Saved print verification works without the engine.

For a handoff, use `cape-render "$RECIPE" --scene` and keep the recipe and complete output together. With Creative Figma installed, set `PRINT` to the returned print path and run `creative-figma check-print --recipe "$RECIPE" --print "$PRINT"`. This checks the saved input without redrawing. A preview grants no permission to change a document. Review and authorize a proposed write separately, then verify the actual result.

## Updates and recovery

The [skill inventory](sources.json) records independent plugin and product versions. The [builder](scripts/build.py) pins the MCP adapter and portable server separately. The Creative Figma wrapper is 0.2.2 because it packages only the skill, manifest and license. The original 0.2.1 plugin and the shared wrapper carry the same skill.

Before a Git marketplace refresh, check the source, revision and enabled state of installed siblings. Leave managed, pinned, customized or newer installations in place until the owner reviews a compatible update. For an ordinary registration, use `codex plugin marketplace upgrade caferati` after confirming the release supports that source. Recheck the available and installed versions in a new session. A failed refresh can advance the catalog while retaining an older plugin. Inspect both before retrying. Preserve working files and settings. Avoid editing caches, removing the registration or re-enabling a disabled plugin during recovery.

To remove just one installed plugin, specify its full ID, for example `codex plugin remove cape@caferati`. Recheck the remaining entries.

## Reproduce the packages

The [catalog](.agents/plugins/marketplace.json) points to four local subdirectories. For maintenance, use Python 3.11 or later and Git. Place tagged clones of `cape-principle`, `cape-render` and `creative-figma-cli` under a separate directory named `upstream` beside this checkout. Place the verified [cape-principle-mcp-0.1.0.zip](https://github.com/rcaferati/cape-mcp/releases/tag/v0.1.0) in the same directory. The builder verifies the ZIP digest and reads Git objects at the pinned commits. It never fetches, checks out a branch or edits a source repository.

```sh
python3 -IB scripts/build.py --sources ../upstream
python3 -IB tests/test_build.py ../upstream
```

To review one package independently, add `--only cape` for the skill or `--only cape-mcp` for the server. Each needs only its own inputs. To generate files, supply `--out` with a new directory. For a release, update the affected skill entry in `sources.json` or the MCP pins and declarations in `scripts/build.py`, increase its plugin version and pass `--previous` with the full commit of the last reviewed marketplace release. Compare the generated files before incorporating them. Check applicable npm archives separately against their recorded SHA-256. Verify unaffected siblings and rehearse the original registration before distributing a change.

For Creative Figma, record the source tag, npm runtime, original plugin (`upstreamPluginVersion`) and compact wrapper (`pluginVersion`) separately. Reserve versions of the full package in `reservedOriginalVersions` before assigning a wrapper version. A reservation does not announce a release. The original catalog may also list CAPE and Render at pinned commits. Verify that each pin is publicly accessible and installs correctly before distributing those entries.

## Support and privacy

For an installation issue, [report the client, version and failing step](https://github.com/rcaferati/agent-plugins/issues). For questions about CAPE or its evidence, [use the research repository](https://github.com/rcaferati/cape-principle/issues). Omit credentials, private paths and project content from public reports.

The CAPE skill contains Markdown instructions and references. It has no executable hooks or network service. Your agent client controls which context it sends to its provider. Review permissions before letting an agent read sensitive material or change files.

## Licensing

The [MIT license](LICENSE) covers marketplace code, manifests and configuration. The drawing tools retain their MIT notices. [CAPE’s notice](plugins/cape/NOTICE.md) identifies the CC0 1.0 guide and the CC BY 4.0 instructions and references. Preserve the credit and license and identify any changes when redistributing that writing.

The bundled [CAPE MCP notice](plugins/cape-mcp/server/NOTICE.md) maps the MIT software, CC BY 4.0 writing and CC0 guide and data to their respective terms.
