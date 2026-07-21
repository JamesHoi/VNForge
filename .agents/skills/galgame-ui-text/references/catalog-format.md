# UI catalog format

Each entry contains:

- `key`: stable source identity, such as `pe:string/1041/123` or `scan:cp932/0004D2CC`.
- `source_type`: `pe-resource`, `static-string`, or `runtime-api`.
- `resource_type`, `resource_id`, `language`, `control_id`: nullable PE identity fields.
- `file_offset`: source file offset when statically known.
- `encoding`: `utf-16le`, `cp932`, or an API-specific encoding.
- `source`: decoded original text.
- `translation`: manually maintained target text; extraction never populates it.
- `caller_rva`: module-relative runtime/static call site when known.

The companion UTF-8 `ui.txt` uses `★★key★★ source` and `☆☆key☆☆ translation`. Re-extraction merges translations by key.
