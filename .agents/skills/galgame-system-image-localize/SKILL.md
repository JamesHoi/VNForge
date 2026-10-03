---
name: galgame-system-image-localize
description: Localize authorized Japanese text baked into visual-novel system/menu/settings images while preserving original dimensions, English labels, transparency, and button states. Use for actual image lettering edits after extraction; scene/background artwork is outside this skill's default scope.
---

# System image lettering

Use the project's image catalog and verified decoder/writer from `galgame-image-assets`. This skill supplements extraction and unchanged roundtrip work; it does not replace native window/menu localization. Actual image translation requires the user's scope or an existing authorization recorded in the project.

## Establish the edit set

Inspect contact sheets and full-size targets; filenames such as system/config are hints, not proof. Record Japanese source lettering, proposed target, dimensions, mode/alpha, archive member, and each normal/hover/pressed/disabled frame. Preserve English labels by default. Exclude incidental text on scene backgrounds and CG unless requested. Resolve character names against the project glossary rather than inventing kanji from kana.

Keep immutable extracted PNGs under `08_Asset/` and edits under the configured `06_Translation/` image directory. Title-specific coordinates, file names, and translations belong in the private project.

## Choose an editing method

For ordinary flat UI text, precise mask/region editing and deterministic text rendering are often effective when the user permits that method. Use image generation for requested edits or artwork reconstruction that benefits from it; follow the image tool's own instructions. Do not use generation to guess exact Chinese wording.

Preserve canvas size, atlas frame order, margins, alignment, weight, shadow, outline, color, and state-specific contrast. Match the original type style using an available font with the required Chinese glyphs. Do not redistribute a font without checking its license.

Reconstruct only the old lettering area, using a known solid background, intact neighboring material, or a carefully bounded generated repair. Keep decorative shapes and English pixels intact. Fit text by clear concise wording and appropriate font metrics before shrinking it excessively. Check every glyph and punctuation mark; font fallback or a successful draw call does not prove glyph coverage.

Transparency follows the new glyph shape inside the edit region. Preserve RGBA outside the declared regions, and preserve any separate mask or engine-specific alpha convention. Do not require the old glyph alpha itself to remain unchanged.

## Validate the deliverable

Save a project-local edit recipe or layered source with font identity, text, regions, frame/state mapping, and source/output hashes. Check exact dimensions, file mode constraints, and unchanged pixels outside the allowed regions. Inspect full-size output and transparent edges on contrasting backgrounds.

Encode changed images to native form with the verified writer, decode them again, and compare decoded pixels with the edited PNG. Prefer changed-resource loading using `galgame-resource-overlay` when requested and supported.

Verify the actual settings/menu screen and relevant button states in the sandbox. Check clipping, alignment, readability, transparency, and that English labels still look correct. Record separate counts for inventoried, edited, native-roundtrip-verified, and actually viewed images; do not imply that one screenshot verifies every image.
