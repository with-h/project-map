# Project Map

English · [Русский](README.md) · [Changelog](CHANGELOG.md)

**0.9.7 · MIT · Python 3.10+ · Astra / browser**

Project Map is a local visual workspace for any project: software, infrastructure, research, game design, learning and business workflows. Connect nodes, canvases, source files and explanations without adapting your project to someone else's data.

## Features

- Independent canvases, compact JSON import, node editing, nested graphs, typed links and cross-canvas portals.
- Local directory/ZIP source connector, exact file paths, static analysis and Git change previews.
- Selected context exports for AI agents; explicit chat handoff in Astra. No built-in AI provider or required API key.
- Themes, relationship filters, persistent node positions, map export and structural analysis.

## Quick start

### Standalone

Extract the universal release into a folder, install Python 3.10+ and run from its root (no additional packages required):

```powershell
# Windows
py -3 standalone.py
```

```bash
# Linux / macOS
python3 standalone.py
```

Open [http://127.0.0.1:8000/map.html](http://127.0.0.1:8000/map.html). Ctrl+C stops the server. A new installation initializes an empty `workspace` canvas, not the author's atlas.

### Astra

Install a verified `.astraplugin` release or use the source as a local plugin according to Astra's setup. Open the Project Map page. With the `astra.call` SDK bridge available, the plugin's native backend handles workspace operations without starting standalone separately. Manual Python plugin execution requires the SDK in `requirements.txt`.

### Use your own project

1. Open ☰ in the upper left and choose New canvas or Import JSON.
2. Under Project tools → Settings, select your visualization directory, optionally attach sources, choose your IDE and comparison ref.
3. Use Editor to create nodes and relationships, then explicitly save. Two neutral examples are available for optional manual import or temporary viewing:

```bash
python standalone.py --map-file examples/example.json
python standalone.py --map-file examples/creative-example.json
```

Distro Space Atlas is separate user content, not an engine dependency. The universal release excludes it. Import your own copy only if desired.

## Interface

The stationary ☰ dock groups navigation, canvases, project tools, view/zoom, legend and portals into a single scrollable area. Click ☰ again or press Escape to close it. The selected node/edge inspector remains separate from the menu. A new browser profile defaults to a neutral dark theme; existing theme preferences are retained. Light and winter themes remain available. Node dragging and saved positions, semantic colors and other graph preferences are preserved. Floating panel dragging is disabled. Ctrl+K / Cmd+K opens the command palette.

## Safe updates

Close Astra and standalone, back up your installation, then **overlay the Update files onto the same installation directory**. Do not delete the directory or use a sync mode that deletes files absent from the archive.

| Keep | Purpose |
|---|---|
| `ui/maps/` | Saved compact/native maps and `active.txt` |
| `ui/data/` | Active native map |
| `.pm-workspace.json` | Folder, sources, IDE, Git, trash |
| `.pm-welcome-seen`, `backups/` | Onboarding state and revisions |
| Browser/Astra profile | Themes, node positions and progress |
| External map folders | Your own JSON files |

Release staging excludes all of these paths and machine-specific `ui/plugin-location.json`, which is generated at launch. Existing active/native data is not overwritten by startup. The plugin ID, map schema v2, and user preference keys remain unchanged. An atlas already selected by its owner remains selected.

If upgrading from a Git checkout where maps were tracked, back them up **before** pulling: Git may remove formerly tracked files. If the Astra installer replaces the whole directory, back up and restore local state at its original paths. Real-client replacement behavior has not been verified. Absolute configuration paths are installation-specific; use the same browser profile and origin/port to retain browser preferences.

## Documentation and development

[Guide](docs/GUIDE.en.md) · [Map schema](map-v2.schema.json) · [Agent guide](AGENTS.md) · [VS Code](integrations/vscode/README.md) · [Changelog](CHANGELOG.md)

Checks from the complete source archive (the `tests/` directory):

```bash
python standalone.py --validate examples/example.json
python -m unittest discover -s tests -v
node --check ui/layout-ui.js
```

Build using an empty staging directory and Astra CLI 0.6.3, matching CI:

```bash
python scripts/stage_release.py build/release
cd build/release
astra-plugin build . --target noarch --reproducible --no-sign
astra-plugin verify project-map-0.9.7-noarch.astraplugin
```

The release workflow stages the same allowlisted engine files and checks the `v0.9.7` tag against the manifest. Project Map does not execute attached project code or automatically send sources to external services. Review exports for confidential content. MIT license; author with-h.
