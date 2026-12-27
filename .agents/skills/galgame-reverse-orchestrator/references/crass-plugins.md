# Crass archive plugin triage

Use this reference when a local crass build has a possible format handler. Resolve the tool root by capability. Check the local layout before using these candidate paths.

- `crage/Release/cui/*.cui` contains candidate format plugins.
- `crage/Release/language/*.loc` contains candidate language resources.
- `crage/crage.cpp`, `common/SDK/include/`, `package_core/`, `resource_core/` and `io_request/` help establish the reader and writer contract.

1. Match the format, file signature, engine and local plugin inventory. Inspect the header. A module may have an MZ header despite a non-DLL extension. Verify its PE header and architecture before classifying it.
2. Search the matching plugin and SDK source before examining native modules. Record exports, accepted archive versions, index structure, filename encoding, data ranges, decompression and whether a writer exists. Keep title-specific observations in the project.
3. On a disposable input, compare the official reader's listing, extracted file count, names and bytes with a known sample. For protected resources use an authorized reader and supplied credentials. When native analysis is still needed, follow the parent workflow including PE preflight on a copy.
4. If the plugin is read-only, keep that limitation explicit. Prefer the smallest existing writer or a supported resource overlay. Verify an unchanged rebuild and a bounded edit with the actual game. Avoid updating the full tool tree to investigate one format.

Leave the module hash, source provenance, supported operations, comparison results and unresolved version conflicts in the private analysis report.
