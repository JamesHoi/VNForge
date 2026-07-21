# Reverse escalation matrix

| Blocker | First dynamic action | Required artifact |
|---|---|---|
| Runtime text decode/render mismatch | Trace decode buffer, text/control dispatcher, glyph entry, then final API/surface | JSONL raw bytes, selected byte lengths, caller RVAs, active classifier bytes, screenshot |
| Unknown archive crypto/compression | Hook read/decode boundary and dump input/output | input/output samples plus module-relative call site |
| Indirect dispatch | Trace call target and backtrace | resolved target RVA and triggering input |
| Packed or late-loaded module | Watch module load, then attach hooks | module hash/base and relative hook definitions |
| Anti-debug/Frida failure | Use IDA debugger or minimal patch in sandbox | failure evidence and alternate trace |
| Pure transform routine | Isolate with Unicorn | register/memory contract and regression vectors |

Stop broad tracing once the case question is answered. Keep logs under the project's analysis/workspace paths, not beside pristine game files.
