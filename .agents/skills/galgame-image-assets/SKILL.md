---
name: galgame-image-assets
description: Inventory, extract, convert, rebuild, repack, deploy, and verify galgame image assets without editing originals. Use when a title contains image-backed buttons, menus, title logos, system graphics, CG overlays, packed bitmap formats, or proprietary image/archive formats; when human-edited images must be handed off or returned; or when the technical localization pipeline must prove that images can survive an extract-to-rebuild roundtrip. This skill covers engineering and validation, not automatic artwork generation.
---

# Galgame Image Assets

Prove the entire image path, not merely extraction. Finish with either a verified sandbox deployment route or an explicit `not_applicable` result backed by an inventory.

## Workflow

1. Read the nearest `AGENTS.md`, `project.json`, and `pipeline_state.json`. Validate the project before changing it.
2. Inspect `images` and `paths` in `project.json`. Keep `images.originals` immutable, export source PNGs to the configured immutable `images.handoff` directory (`08_Asset`), accept returned/in-progress artwork only in configured `images.editable` (`06_Translation`), and put generated runtime files only in `images.rebuilt`. If an active v2 project still declares legacy `09_Asset` or `07_Translation` paths and no title-specific instruction explicitly requires preserving them, normalize to the standard layout before extraction instead of continuing the legacy layout.
3. Determine whether image localization is required:
   - inventory title, menu, system, button, option, map, and text-overlay images;
   - distinguish image-backed text from native UI handled by `galgame-ui-text`;
   - set `images.required=false`, `deployment=none`, and both image stages `not_applicable` only after recording evidence that no translatable image exists.
4. Resolve extraction and rebuild tools separately with `galgame-tool-resolver`. Search the whole `tools` inventory, including unregistered Asmodean utilities, before adding software. Match engine, archive format, image format, architecture, and whether the tool can write as well as read.
5. Extract into `images.originals` without modifying the source archive. Run `scripts/image_catalog.py <PROJECT_ROOT>` and review every `needs-converter` item. Read `references/catalog-format.md` when consuming or extending the catalog.
6. Export every human-facing source PNG into `images.handoff` for delivery to an artist, preserving transparency, dimensions, palette/index requirements, pivots, and filenames through the catalog mapping. Seed a missing `images.editable` file from that handoff PNG, but never overwrite an artist's existing file. Do not invent translations or artwork.
7. Prove an unchanged roundtrip before accepting human art:
   - decode or extract original images;
   - convert unchanged content through the planned editable and rebuild route;
   - rebuild the native image or archive, or verify a supported loose-file override;
   - decode the rebuilt result again;
   - compare decoded dimensions and RGBA pixels with `scripts/verify_image_roundtrip.py`;
   - deploy only to `02_SandBox/` and verify that the game loads the image.
8. Prefer a verified loose-file override when the engine supports it. Otherwise rebuild the containing archive with the resolved packer. A successful PNG conversion alone is not a successful roundtrip.
9. If extraction works but no writer exists, invoke `galgame-reverse-orchestrator` to trace the runtime decoder/archive lookup and implement only the missing encoder, packer, or loose override. Save reproducible commands and evidence.
10. Record commands, logical tool IDs, formats, deployment mode, and the roundtrip report in `project.json`. Update `image_inventory` and `image_roundtrip` in `pipeline_state.json` with `tools/automation/pipeline_state.py`.

## Acceptance

Mark `image_inventory=complete` only when all candidate image containers and loose assets have been classified. Mark `image_roundtrip=complete` only when unchanged content is rebuilt or overridden, decoded equivalently, deployed to the sandbox, and loaded by the game. If images need human editing, stop at the repository terminal target `waiting-for-human-translation-and-art` after the technical route is proven.

Never edit raw/game originals, infer redistribution rights from local possession, or treat lossy recompression as pixel-equivalent. Keep copyrighted extracted assets in the private game project and out of the public pipeline repository.
