# Proactive visual inspection

Before asking the user to review a build, open the original and candidate at actual pixel size. Keep a magnified view in addition to the full frame. A fit-to-window preview can conceal chopped dots, flattened hooks and mixed Han styles. Use matched content, camera, scale and active UI state. Record any unavoidable mismatch, including a cropped user report. Inspect the exported screenshot itself. OCR returning the expected sentence does not prove that it looks right.

## Select samples before testing

- Start from the effective files inside the release. Simulate the engine's actual continuation, literal newlines, ruby and page rules. Include indent, punctuation, antialiasing, outline, emphasis, variables and the page cursor. Rank the longest rendered line, fullest page, last-line height, narrowest button and greatest risk of fallback. Capture those cases as well as an ordinary early sentence. Do not use one fixed character count across projects.
- Choose a sentence mixing target-only and shared Han forms, CJK brackets, punctuation, numerals and any symbols present. Compare the same key at normal speed, after advance, in LOG and after fresh reload. Check low dots, horizontal tips, quote feet, final descenders and separately rendered speaker labels. Inspect the style of repeated characters inside one font role. Record the active face, real raster source, weight and fallback. Look for old bitmap atlases, baked glyphs and cached per-save fonts before changing font size.
- Compare authored titles against the actual original artwork. Check the fill and outline independently, relative stroke thickness, tilt, angle of each line, spacing and hierarchy. A localized mark may reflow vertically. Document the reason and the substitute typeface. Include menu thumbnails, watermark and header. Test both pages or tabs if the title or logo occurs more than once.
- Cover actual choices and unlock states, options, both confirmations, auto-generated title, occupied and empty slot rows, save title after relaunch, LOG scroll, hover and voice replay. Keep a case matrix with source key, route, build hash, dimensions, font evidence, expected and observed text, screenshot, verdict and reviewer. Mark unobserved surfaces separately. Save failing images before changing anything.

## Optional pixel checks

Use `python -B scripts/review_frames.py path/to/cases.json` from this skill with Pillow, NumPy and SciPy. Keep per-game settings private. Each case has a unique id, kind, source file and image-space rectangle with exclusive right and bottom edges. Input files are relative to the case file. The following illustrates a pale glyph against a darker background. Measure your own coordinates and cutoffs.

```json
{"cases":[
  {"id":"quote","kind":"bracket","file":"candidate.png","rect":[10,12,34,46],"side":"bottom","min_light":190,"max_chroma":30,"min_ratio":1.6},
  {"id":"history","kind":"han","file":"log.png","rect":[20,80,212,112],"text":"一同行至新的港口","advances":[24,24,24,24,24,24,24,24],"min_light":188,"max_chroma":34,"max_spread":1.8},
  {"id":"mark","kind":"title","file":"mark.png","rect":[0,0,500,400],"reference":"original.png","reference_rect":[0,0,500,400],"color":[160,90,45],"tolerance":22,"max_relative_delta":0.23},
  {"id":"button","kind":"padding","file":"button.png","rect":[0,0,180,46],"color":[40,40,40],"tolerance":22,"min_clearance":[3,3,3,3]}
]}
```

Calibrate with known good controls and genuine failures at the same rendering scale. Isolate the ink without background interference. A bracket check measures the arm relative to the stem. A Han check uses the ratio between high and low stroke-weight estimates across at least eight Han cells. Supply measured advances even for punctuation. A title check compares median local stroke radii relative to region height, with separate tests for fill and outline. A padding check measures four foreground clearances. Avoid decorative pixels inside masks. These are warning signals, never exact font identification or a verdict on intended emphasis.

Exit 1 requests review. Exit 2 means input or measurement is inconclusive. Exit 0 only clears these measured signals. Reopen each flagged region and its neighbors and compare with the reference. A confirmed crop, unintended typeface jump or title mismatch fails the surface. Repair the cause, rerun the same inputs from the actual packaged EXE and confirm the old frame still fails. Keep a previously unknown sample to catch overfitting. Record the decision and any exclusions before delivery.
