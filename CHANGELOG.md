# Changelog

[README (RU)](README.md) · [README (EN)](README.en.md)

## 0.9.8

- Palette PNG icon at 128x128 under the registry's 8 KiB icon cap, so the catalogue card can show it.

## 0.9.7

- Real PNG icon (256x256) instead of JPEG data under the .png name; vector tab icon via icon_svg on the map page.

## 0.9.6

- Fixed, collapsible ☰ workspace menu: navigation, canvases, tools, view, legend, zoom and portals in one scrollable dock. Floating panel coordinates are no longer applied; graph node layouts and other preferences retain their existing keys.
- New installations start with an empty workspace and a neutral dark default theme. The author's Distro Space Atlas and machine-specific location file are excluded; examples are explicit imports only.
- Runtime workspace initialization creates missing files without replacing existing active maps or settings. Missing native data can be recovered from an explicitly selected saved map.
- Allowlisted release staging prevents local maps, backups, settings, and generated location metadata from entering the Astra bundle or overlay archive.
- Plugin, MCP server and VS Code integration versions are aligned to 0.9.6; plugin ID, SDK range, Astra CLI version and map schema stay unchanged.
- Russian/English quick-start READMEs separated from this changelog and detailed guides; release/upgrade instructions explain data preservation.

## 0.9.5

- Input project manifest version was 0.9.5. No separate verified 0.9.5 release notes were provided; the previous README described 0.9.4.

## 0.9.4 — CI fixes

- UTF-8 reads, CRLF preview normalization, Windows canonical path comparisons, ZIP root resolution and IDE launcher tests.
- CI matrix: Linux and Windows, Python 3.10/3.12; macOS no longer in CI.

## 0.9.0 — Multi-canvas Workspace Edition

- Independent canvases, per-canvas source settings, links/portals, visual and JSON editors, logical trash/restore and revision history.
- Native Astra workspace transport and standalone backend, onboarding, language settings, search, Context Health, AI Context Builder, export, MCP prototype and VS Code integration.
- Dark/light monochrome themes, optional semantic colors, winter effects, movable panels and persisted node positions.

## 0.8.0 — Source & AI Engineering Edition

- Explicit local directories/ZIP sources, source lookup, IDE launch, Git metadata, source scanning and AI handoff exports.
- Flow Explorer, impact analysis, architecture diff, draft tools and learning progress.

## 0.7.0 — Engineering Edition

- Schema v2, typed semantic edges, evidence/source fields, strict validation, backup and staged map publication.

## 0.6.2

- Winter, dark and light themes, visit markers, semantic legend and responsive graph navigation.

## 0.6.1

- Local installation path information and reversible clear-canvas action.
