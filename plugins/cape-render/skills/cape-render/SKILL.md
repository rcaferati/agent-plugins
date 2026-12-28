---
name: cape-render
description: Draw or revise CAPE Render recipes, export PNG series, compare saved renders with cape-verify, or investigate font and capture issues. Use another workflow for editing a raw SVG document or a remote design file.
---

# Draw with CAPE Render

Use `--agent` for an image-capable host. Return `reply.content` as image blocks immediately. Never pass base64 as text. Use `--frame N` for detail. Iterate locally on the original recipe. Only send `print.path` to a downstream tool when a native handoff is intended. See docs/agent.md in the package.


Use the brief to decide what may vary and what must survive the next edit. Keep the editable recipe with the output. A single local print can complete the task.

## Get a first print

Use the installed `cape-render` and `cape-verify` from any project. For new Figma designs, follow the creative-figma skill and use `creative-figma preview --recipe FILE` for the same local rendering with an editable handoff. Inspect the returned `imagePath`. Keep changes to existing Figma layers on the native editing path. Rendering needs Node ≥22.13.0. On macOS use the installed private engine automatically. Leave the idle worker alone. Never switch to desktop Chrome for a missing engine or a failed preview. Comparing saved prints works offline without Chrome.

Write a standalone `.mjs` file with one named default function. Put helpers inside. Use plain JavaScript, JSON options and familiar SVG geometry. No imports, DOM, file access or network calls inside the recipe. For example, save as `marks.mjs` in a new work directory.

```js
export default function marks({ svg, circle }, { ink = '#172044' }) {
  return svg({ width:240, height:80, fill:'#F8EAC8' },
    [40, 120, 200].map((cx, i) => circle({
      name:'Mark ' + (i + 1), cx, cy:40, r:24, fill:i === 1 ? '#FF5229' : ink
    })))
}
```

Pass the path to the CLI from the checkout root. If the file is at the root, use

```sh
cape-render marks.mjs
cape-render marks.mjs --options '{"ink":"#006452"}'
```

Read each stdout report’s `directory`. The default creates a new folder for every render. To place it elsewhere give `--out` a fresh path. The outer marks should change and the center should stay orange.

## Revise without interrupting exploration

Start from the user's source when supplied. Share decisions in helpers and keep deliberate exceptions explicit. Paint back to front. Return one `svg` or up to eight in order. See `LANGUAGE.md` for attributes and [workflow notes](references/workflow.md) for sessions, fonts and comparisons.

For ordinary exploration, render and inspect the artwork. Keep moving between alternatives without running a comparison on every draft. Check completion in `render.json`, view the actual frames and consult `layout.json` for text, geometry, fonts and warnings. For a revision, check both the requested effect and a detail that must survive.

Use `cape-verify` when the brief calls for a precise comparison or a specific risk warrants it. Choose protected details from the brief before measuring. Intentional layout changes can fail a strict comparison. Inspect those changes against the brief.

**Scope a failure to the promise it affects.** A difference is a finding about two prints. Keep making independent drafts, edits and exports. If exact preservation is required, withhold that sign-off until the check passes. Otherwise report relevant differences and deliver usable work with its editable source. Never silently relax a requirement, retry until pixels match or call a failed check a pass.
