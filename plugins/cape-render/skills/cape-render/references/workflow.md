# Workflow notes

[Back to the skill](../SKILL.md)

## Choose a capture

Use `--scale 2` for double density with the same logical crop. With `--children` only direct child frames of returned roots are exported. Use the normal mode for separate roots. Choose one method when comparing revisions. The comparison sheet is a labeled overview. Inspect individual `frame-01.png` and subsequent files for delivery.

## Add type

Use `text('Window', { x:120, y:40, textAnchor:'middle', dominantBaseline:'middle', fontFamily:'Inter', fontSize:18 })`. Declare each used weight and style in an adjacent `<stem>.fonts.json` array of `family`, `style` and `path` objects. Paths resolve from that list. The source example `--fonts examples/orbit-svg.fonts.json` pins Inter Regular and Bold plus IBM Plex Mono Medium. Explicit pins replace the adjacent list. A missing requested face can fail. Without pins the browser may substitute. Inspect the actual text and face records.

## Reuse a browser

Run the CLI with `--session` alone. Write one JSON object per line. For a recipe named `marks.mjs` in the working directory, send

```json
{"id":"variant","args":["marks.mjs","--options","{\"ink\":\"#006452\"}"]}
```

Read the ordered replies. Check each `id` and `ok`. Keep stdin open to continue and close it to drain. Browser reuse saves startup work. Every job begins with a fresh recipe environment, so pass all necessary options each time.

## Compare only when useful

Use `node bin/cape-verify.mjs BEFORE AFTER` in the source checkout or `./node_modules/.bin/cape-verify BEFORE AFTER` in an installed project. Both arguments are completed output directories. Without regions, every frame pixel is protected. The entire recorded layout and environment are always checked.

For a recolor, permit only the intended rectangle with `--allow x,y,w,h` in output pixels. Add `--protect 3:x,y,w,h` for a fixed detail on frame 3. `--expect-change` requires a change in each allowed region on every targeted frame. Inspect the actual color separately. For a redesign, compare the intended relationships and content directly. A rectangle cannot exempt a structural change.

Capture the exit status and JSON separately from subsequent work. Avoid chaining unrelated renders to verifier success.

- **0** · The specified checks passed. Confirm the visual intent separately.
- **2** · Review `structure`, `protected` and `unmet`. Fix regressions that matter to the brief. If `variation-observed` recurs with fixed inputs, report that evidence and the failed exact check. It proves neither a harmless change nor its cause. Continue independent work.
- **1 or 130** · Invalid or interrupted check. Keep both outputs. Resolve missing or suspect evidence before relying on it. A failed check alone does not invalidate an independently confirmed render.

If uncertainty matters, prefer independent matching `--control DIR` prints already available. Only request `--diagnose RECIPE` for trusted revised input when further renders are justified. It can start two extra browsers by default. See `docs/verification.md` in the matching package. Keep the original evidence.

## Diagnose a problem

- Read `error` and `hint` in stderr for one failed render or in the session reply. Correct the input before submitting another job.
- If Chrome is missing, point `CAPE_RENDER_CHROME` at the local executable. For cropped ink, inspect frame dimensions, transforms and clipping. A small text warning warrants a readability check.
- If a reply is lost, inspect the destination first. Check that `render.json` describes the expected inputs and compare its SHA-256 values with frame, comparison and layout bytes. A partial directory stays occupied. Preserve it and use a new directory if another render is warranted.
