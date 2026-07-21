# Image catalog format

`image_catalog.json` is deterministic and safe to regenerate. It contains no timestamps.

Top-level fields:

- `schema_version`: catalog format version, currently `1`.
- `project_id`: `project.id` from `project.json`.
- `originals_root`, `handoff_root`, `editable_root`, `rebuilt_root`: project-relative roots copied from `project.json`.
- `items`: entries sorted by normalized source-relative path.

Each item contains:

- `id`: stable `img-...` key derived from the normalized source-relative path, not file contents.
- `source_path`: path under `images.originals`.
- `handoff_path`: collision-safe immutable source PNG under `images.handoff`; the original suffix is retained before `.png`.
- `editable_path`: corresponding returned/in-progress artist PNG under `images.editable`.
- `rebuilt_path`: corresponding runtime-format path under `images.rebuilt`.
- `source_format`, `byte_size`, `sha256`: original file facts.
- `decode_status`: `readable` when Pillow decoded it, otherwise `needs-converter` or `uninspected`.
- `width`, `height`, `mode`, `has_alpha`: decoded facts when available.

Invariants:

- Never use the content hash as the stable ID; artwork changes content.
- Never write generated files into `originals_root` or overwrite a mismatching existing handoff PNG.
- Preserve relative runtime filenames independently from editable PNG filenames.
- Proprietary formats remain cataloged even when the generic decoder cannot open them; resolve a converter or reverse the decoder.
- A catalog entry does not prove rebuild support. The roundtrip report and sandbox evidence do.
