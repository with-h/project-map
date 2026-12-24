# Project Map — visual context engineering

English | [Русский](README.md)

**0.9.4 · Multi-canvas Workspace · MIT · Python + HTML/CSS/JS**

> **Use Project Map for your own projects!** A universal visual context workspace for source code, infrastructure, networks, games, research, business processes, learning materials and personal knowledge. There is no dependency on Distro-space or DevOps. Create your own canvases, connect them with portals, attach source files and export selected context to AI agents.

Project Map began as **with-h's** personal visual map of **Distro-space**. It has grown into a general-purpose workspace for humans and AI agents. Distro Space Atlas is optional example content, not an engine dependency.

## 0.9.4 — CI fixes

Fixes UTF-8 reads, CRLF preview normalization, Windows canonical path comparisons, ZIP root resolution and IDE launcher tests. CI now runs on Linux and Windows with Python 3.10/3.12. macOS is not part of CI; local macOS use is unchanged. Remote CI for 0.9.4 has not been verified.

## Quick start — in Astra (native plugin)

1. Install the Universal or Atlas bundle in your Astra plugin directory and install `requirements.txt` in the plugin environment. Open **Project Map**. Do not start a second standalone writer at the same time.
2. The welcome screen opens once per installation; reopen it manually from the sidebar. Create a canvas or use Clear all to move demo maps to logical Trash.
3. In Settings choose the visualization folder, source folder or ZIP for the current canvas, IDE and optional Git comparison ref. The installation location is resolved from `__file__` at runtime, never hard-coded to a particular user. Location displays actual paths.
4. Switch canvases, follow portals, edit JSON, validate and explore source files on the same page. The native `workspace_request` handler (`@ui_call` / `astra.call`) uses the same restricted operations as the standalone HTTP API. No separate HTTP server or port is required by the Astra path.

**Compatibility:** Python dispatch and Chromium with a simulated Astra bridge were tested. Installation and execution inside a real Astra client are not verified. If the bridge lacks `astra.call`, the static viewer remains available; standalone is an independent option. Native folder selection requires Tk, with manual absolute-path entry as fallback. IDE launching requires an installed native launcher. No real AI provider is bundled.

## Themes and movable workspace (0.9.0)

- **Dark:** near-black neutral background and light text. **Light:** white/gray surfaces and black text. Both disable stars, nebulae, aurora, snow, X-rays and bloom entirely; monochrome is the default. Enable “Цвет связей” (semantic colors) to restore engineering color accents without enabling effects. Dash patterns remain distinct in monochrome.
- **Winter:** the only theme with animated galaxy, aurora, snow and bloom. Orbital layout is independent of theme. Reduced motion stops background animation.
- Drag graph cards to keep their position on the current plane. Positions are stored locally; Reset node positions restores the original arrangement. Use the layout editor and explicit save to publish coordinates in JSON.
- Drag the sidebar, toolbar, minimap, legend, portal, inspector and zoom controls using their handles; drag a details summary to move it, click to expand. Reset panels restores the default layout. Panel positions persist in the browser; manually placed panels can cover the graph.
- Actual font measurement, non-overlapping node placement and label decluttering improve legibility. Edge labels that cannot fit are hidden, while the link inspector remains available. Zoom or filter large overview maps to read details.
- `.pm-welcome-seen` is the installation-local first-run marker shared by both modes; it is excluded from release archives. Existing browser welcome state is migrated.

## Quick start — no Astra required

1. Extract the full Universal distribution (or Atlas to explore Distro Space) into a separate directory. Update is for an existing installation only.
2. Install Python 3.10+ and open a terminal in the folder containing `standalone.py`. Standalone requires no extra packages.
3. Start the server:

```powershell
# Windows
py -3 standalone.py
```

```bash
# Linux / macOS
python3 standalone.py
```

4. Visit [http://127.0.0.1:8000/map.html](http://127.0.0.1:8000/map.html). Keep the terminal open; Ctrl+C stops the server.
5. From Welcome choose New canvas or Clear all. In Settings choose a visualization directory and project source folder. Clear all places the current workspace's maps in a logical trash without destroying files; Clear canvas in the top bar only hides the open map.
6. Use Editor to add nodes and edges, or import compact JSON. Attach sources and use Project Scanner to build a file inventory; semantic explanations and relationships are authored by a person or AI.

To open source files in VS Code, run `py -3 standalone.py --ide code` (Windows) or `python3 standalone.py --ide code` (Linux/macOS). Choose sources in Settings. Install the IDE separately; use `--ide-executable` to specify its trusted launcher when needed.

## Workspace tools

| Tool | Purpose |
|---|---|
| Canvases / ⋯ | Switch maps, edit JSON, logical trash and restore |
| Small portals ↗ | Node-specific links with a hover label |
| Bottom portal ◉ | Dropdown of linked and other available canvases |
| Global search / Context Health | Search maps and exact paths, check structure and broken links |
| Canvas graph / Backlinks | Cross-canvas link and backlink list |
| AI Context Builder | Select nodes, neighbors, files, children and Git metadata; local JSON/MD/TXT export |
| AI Change Preview | Map changed files to nodes; does not prove runtime impact |
| Layout / types | Shift-click selection, group offsets, 20px snap, layout undo/redo, local draft, custom block types |
| View / minimap | Click-to-pan minimap, overview layer zones, presentation, reduced motion |
| Export | Current plane SVG/PNG, Markdown and Mermaid |
| File Watcher | Opt-in rescan of attached sources every 30 seconds while the tab is visible |
| Ctrl+K (Cmd+K) | Command palette |

### Compact portals

Add a link in the editor. Optional `node` and `scope` target a specific nested node. Example link object:

```json
{"canvas":"network","label":"Network topology","node":"ingress","scope":"nodes"}
```

Place it in `canvas_links` on the map or node. Use `nodes/backend` for a child of backend, `flow` for a flow node. The link opens `?canvas=network&node=ingress&scope=nodes`. If the target is missing, check Context Health. Browser history provides back navigation; reverse portals are separate links. Graph thumbnails on hover are not implemented yet.

### MCP and AI integration

A compatible agent can run `mcp_server.py` over stdio with explicitly allowed compact-map directories. Example configuration for a client supporting `mcpServers` (replace paths):

```json
{
  "mcpServers": {
    "project-map": {
      "command": "python",
      "args": ["/absolute/path/project-map-main/mcp_server.py", "--maps", "/absolute/path/project-map-main/ui/maps"]
    }
  }
}
```

Tools: `list_canvases`, `search_nodes`, `get_node_context`, `context_health`, `validate_draft`, `create_draft`. MCP is read-only; draft creation returns JSON in memory. It does not send source contents, execute Git commands or store maps. Explicitly supplied directories are read independently of browser trash. Client configuration varies; interoperability with actual external clients is not yet verified.

AI Context Builder needs no API key and does not call a model. Source excerpts require explicit confirmation; review exports for confidential content. Developer entry points: `AGENTS.md`, English `AI: ...` markers, `PMWorkspace.registerExplanationProvider(fn)`, `PMExplorer.registerCommand(id,label,fn)` (trusted local extensions only). A development VS Code reverse-link extension is in [integrations/vscode](integrations/vscode/README.md).

### Current limits

Evidence labels display authored `status` and `source`; they are not proof. Context Health checks structure and portal targets; Source Sync separately checks file changes. Canvas graph is currently a link list. Group offsets persist layer coordinates; overview uses independent automatic layout. Undo/redo covers layout drafts, not every action. Manual edge waypoints, full block templates, global undo and a marketplace IDE release are not implemented. MCP is a minimal local prototype, not a certified server. Real Astra and remote cross-platform CI still need testing. Do not publish local settings, maps or exports containing secrets.

## Detailed documentation and map format

## 0.9.0 — Multi-canvas Workspace Edition

Project Map began as **with-h's** personal visual map of **Distro-space**. It now supports a workspace with independent canvases.

Start with `py -3 standalone.py` on Windows or `python3 standalone.py` on Linux/macOS, then open http://127.0.0.1:8000/map.html. Add `--ide code` if desired.

- First-run welcome: open the current canvas, clear the whole workspace, create a separate blank canvas, or configure the workspace. Reopen welcome from the sidebar.
- Collapsible sidebar: general tools, saved canvases, new canvas, JSON import, linked canvases, and copy a direct link. The legend remains separate.
- Settings: winter, dark or light theme; RU/EN for new workspace controls (older controls and map text are not fully translated); visualization folder; per-canvas source directory or ZIP; export-only or trusted registered AI adapter. Native folder selection requires Tk; an existing absolute path can be entered manually instead.
- Visualization storage and project source are distinct. Built-in maps remain visible and take priority on ID conflicts. Source attachments are scoped to the canonical map path. Local paths are stored in `.pm-workspace.json` (do not publish it); browser-local theme/language preferences remain separate.
- Top-right Clear canvas temporarily hides only the open canvas. Clear all in Welcome and the general sidebar removes all canvases in the current catalog (including bundled maps) from the standalone workspace into Trash after confirmation. The workspace becomes empty; JSON, native snapshots, source files and bindings remain on disk. Trash restores one or all maps, and its state is persisted in `.pm-workspace.json`. New canvas creates a separate empty JSON. Import and edits are validated before publication, and updates use SHA-256 revision checks and backups.

### Canvas actions (⋯)

The `⋯` menu beside each canvas offers Edit (code), which opens the selected canvas compact JSON even when a different map is active, and Delete canvas, which removes only that canvas from the workspace after confirmation. The JSON editor supports validation, download and revision-checked save with backup. Trash is logical: original files remain on disk, IDs stay reserved and links to trashed maps are unavailable until restored. Removing the active canvas opens another or an empty workspace. Trash operations are scoped to the current catalog, not other directories.

Without an active backend (static viewer or old Astra bridge), editing and Trash are unavailable. Clear all hides maps in that browser; Restore all maps clears those flags. The native bridge and standalone use the same logical Trash; the legacy CLI `--list` may still list trashed files. Temporary `--map-file` snapshots and maps without compact JSON cannot be trashed. No project files are deleted.

### Cross-canvas links and editor

Direct URLs look like `http://127.0.0.1:8000/map.html?canvas=example`. Add links from a map or root node using the editor; nested nodes also support the JSON field. A missing target is marked unavailable. Example fragment:

```json
{"canvas_links":[{"canvas":"creative-example","label":"Exhibition map"}]}
```

The form editor supports root-node creation, editing and deletion, new layers, positions, relationships, and custom relation types (`custom_…`, separate light/dark colors and optional dash). Existing nested structures are preserved; full drag-and-drop and arbitrary nested visual editing are not implemented. Strict validation precedes save.

Folder selection, writes and the source connector use the shared backend in Astra and standalone. The real Astra client is untested; a simulated bridge was checked. Built-in-catalog saves compile native snapshots; external catalogs are compiled on demand in both modes. Links are installation/catalog-local. Do not run multiple writing processes concurrently. No AI provider or API key is bundled; the adapter setting only gates a trusted registered integration.

CI runs on Windows and Linux (Python 3.10/3.12) with JS syntax checks. macOS was removed from the CI matrix in 0.9.4; local macOS usage is unchanged but not covered by CI. The tagged-release workflow is unchanged. Remote CI for 0.9.4 has not been verified.

## 0.8.0 — Source & AI Engineering Edition

The 0.7.0 semantic legend and all three themes remain. New toolbar actions: **Sources**, **AI / Git**, **Flow Explorer**, **Draft**, **History / Diff**, **Security View**, **Learning** (UI labels are Russian). Node and edge inspectors offer an AI explanation stub; nodes also offer impact analysis, draft editing and linked source actions when applicable.

### Attach a directory or ZIP without Astra

**Windows (PowerShell):**

```powershell
py -3 standalone.py --map distro-space-atlas --source "D:\Projects\Distro-space" --ide code --compare-ref main
py -3 standalone.py --map distro-space-atlas --source "D:\Downloads\Distro-space.zip" --ide code
```

**Linux / macOS:**

```bash
python3 standalone.py --map distro-space-atlas --source "$HOME/projects/Distro-space" --ide code --compare-ref main
```

Open **http://127.0.0.1:8000/map.html**. Choose other saved maps via `--list`. Repeat `--source` for multiple roots. A ZIP with a single top-level directory is unwrapped once; attach an extracted directory at the appropriate level if paths do not match. ZIP extraction is temporary and normally removed when the server stops; IDE edits do not update the archive. Use a real working directory for development.

In a card with `files[].p`, choose **Source / IDE**. Matching is exact and relative (e.g. `Docker/Dockerfile.nginx`); ambiguous matches require selecting a source. The code preview shows UTF-8 text up to 256 KiB with line numbers. Opening an IDE requires `--ide` and a deliberate click; set a line number in the file dialog. Supported launcher presets: `code`, `cursor`, `idea`, `pycharm`, `webstorm`, `phpstorm`. Install the editor separately. On Windows, native `.exe` launchers are preferred; `.cmd/.bat` are not run through a shell. You can explicitly pass `--ide code --ide-executable "C:\Program Files\Microsoft VS Code\Code.exe"` if needed (verify your installation path). Without `--ide`, IDE launch is disabled.

### Git and AI workflow

Create/select a branch in Git or your IDE first. For example, from a repository root, `git worktree add -b feature/my-change ../project-feature main` creates a separate checkout (choose the correct branch and path). Attach that checkout with `--source`; `--compare-ref main` compares HEAD to the merge base of the local main ref. Branch, commit and changed tracked paths are exposed; Project Map never fetches, switches branches, commits, merges or pushes. In **AI / Git**, specify the task and export `agent-branch-context.json` for your IDE/CLI agent. The agent edits in its own environment; run tests, review diffs, and update a separate map draft before publishing. The connector does not automatically integrate a Git branch into source or map.

**Explain with AI** in each ordinary node/edge inspector exports its explanations, neighbors, directed relationships, source references and statuses. With a local attachment, the request also includes path matches and Git metadata. The file dialog adds a `target_file`. Copy/download the request; no actual model is wired in. The future provider hook is `PMWorkspace.registerExplanationProvider(fn)` in `ui/workspace.js` (`AI: EXPLANATION_PROVIDER_HOOK`). See `AGENTS.md` for the contract and adapter design. CLI: `python agent_context.py ui/maps/example.json --node ui --task "Explain the node"`. Astra tool: `get_node_context(node_id, name, scope)`. Raw source contents are not automatically included, but map text may still be confidential.

### Additional tools and limits

- **Scanner:** export an inventory map grouped by directory, exact paths, Python AST names for classes/functions/imports and Dockerfile directive names. This is static syntax evidence, not execution or a proven dependency/call graph. View the export with `python standalone.py --map-file source-inventory.json --source /path/to/project`.
- **Synchronization:** SHA-256 baseline at attachment time. Rescan detects new/changed/missing files and possible renames by identical hash; this is session-relative, not proof of freshness since map creation. Reconcile checks missing/excluded, ambiguous and unmapped paths; descriptions are not automatically rewritten.
- **Flow Explorer:** steps through a single unambiguous `sequence` chain on the current plane. Branches/cycles are not invented as a linear sequence. Not live traffic.
- **Impact / Security / Learning:** graph reachability in either direction, security/secret edge filter, unvisited cards and introduction. Not a failure prediction, security audit or knowledge test.
- **Draft:** import a compact JSON, edit selected node title/purpose/steps, strictly validate and export. View with `--map-file`. Full drag-and-drop graph editing and automatic publishing are not implemented.
- **History / Diff:** export earlier `backups/<name>/<timestamp>/map.json` if present; compare scoped node and edge IDs/content across map snapshots. Restore by explicit export and `--map-file` or `save_map`; no automatic rollback. This does not replace Git diff.

### Local connector safety

Explicitly attached roots only; up to 30,000 entries and 512 MiB of source/archive data; path validation, no traversal or symlinks, common `.env`, keys, credentials and secret-name exclusion, loopback-only server, Host/Origin and per-session token checks, bounded JSON requests and narrow routes. Project code is not executed and no arbitrary shell-command API or remote connection is supplied. Filename exclusion is only a heuristic; source previews and maps may contain inline credentials. Review all exports. Other processes under your user account and concurrent filesystem changes are not isolated. Do not expose the server publicly. Astra uses the native UI call handler for these operations; real client integration is not yet verified. See `AGENTS.md`.

## What Astra can do with this plugin

| Tool | What it does |
|---|---|
| `get_plugin_location` | local installation and map paths |
| `activate_map(name)` | open a saved map |
| `list_maps` | which maps exist and which one is active |
| `validate_map(data_json)` | check a map before saving: strict structure, references and semantic types |
| `save_map(name, data_json)` | unpack the map into files and open it on the canvas |
| `get_map(name?)` | return the whole map in compact format |
| `get_node_context(node_id, name?, scope?)` | selected AI context without raw source code |
| `find_node(query, name?)` | find nodes by a word in id, layer, title or story |

Two fictional maps are included: `example` (application sign-in) and `creative-example` (an exhibition). Switch with `activate_map(name)` and refresh the tab. Project data is independent of the engine.

## Interface 0.7

- **Classic / Orbits** — original layout and an orbital layout with adjustable bloom. Switching does not alter map JSON.
- **Overview** — all top-level nodes and cross-layer links. Click an edge or label for its context.
- **Layers and nesting** — separate levels of context. Search includes nested descriptions, details and sources.

## Prompt for Astra

```text
Study the supplied materials and build a universal project-map.
Choose meaningful layers for the domain: goals, people, steps, components, ideas, arguments or other groups. Do not force projects into DevOps or folders.
For each node and nested node provide what (purpose) and how (concrete steps or principles). Add details: [{t,text}] with arbitrary relevant headings. Explain terms, decisions, inputs/outputs, limits, criteria, unknowns and evidence as applicable.
For each link include direction, label and an optional fourth object {type,what,details,status,source,protocol,payload,protection,direction} explaining why it exists and what passes through or depends on it. For technical maps explain each credential by name, origin, destination, purpose and confirmed safeguards. Never include secret values. Configuration is not proof of deployed security.
Do not invent facts; use status and source. Nest details instead of truncating explanations. Run validate_map, then save_map.
```


## Map format

```json
{
  "schema_version": 2,
  "title": "Project name",
  "intro": "One sentence about the project",
  "layers": [{"id": "front", "title": "Interface", "color": "#4da8ff", "desc": "What the user sees"}],
  "nodes": [{
    "id": "ui", "layer": "front", "t": "Login page", "sub": "login.html",
    "what": "A form where the login and password are typed.",
    "how": ["The user fills the fields", "Clicks <Sign in>"],
    "breaks": "If the API is down - the form hangs with no answer",
    "checks": ["Open it with empty fields"],
    "files": [{"p": "public/login.html", "d": "form markup"}],
    "children": [
      {"id": "ui-form", "t": "Fields and button", "what": "Two inputs and a submit button.", "how": ["login and password fields"]}
    ],
    "child_links": []
  }],
  "links": [],
  "flow": null,
  "start": {"title": "...", "intro": "...", "sections": []}
}
```

`what` and `how` are required on every node - they are what turns the map into a real story about the project, not just three words. `validate_map` enforce this.

> [!IMPORTANT]
> **Nesting (`children`).** Any node can have a `children` array - the same kind of nodes (with their own `children`, up to 64 nested levels) and `child_links` for links inside. On the canvas such a block can be drilled into with a click - so the map works at any level of a project: folder  module  function  logic branch. Server fields like `src/` and `k3s/` are irrelevant here - group layout is determined by the first folder of the path, so it fits any project.

Live example - `ui/maps/example.json`. The format of the native files that `map.html` eats is in the table below.

### Arbitrary context

`details: [{"t":"Section title","text":"Concrete explanation"}]` is supported on layers, nodes, nested nodes and links. `status` and `source` are optional strings. The map author chooses the topics. Link format: `["a","b","label",{"type":"dependency","what":"why and what it connects","details":[{"t":"Conditions","text":"..."}],"status":"...","source":"..."}]`. Old two- or three-element links remain readable; new saves require a fourth context element with type and what by default. Top-level links connect root nodes; child_links connect immediate siblings.

**Important:** this is a visualization, not a secret manager. JSON is stored as ordinary files; the plugin does not encrypt or redact secret values. Never enter real keys, passwords or tokens. Structural validation does not establish factual completeness or accuracy.

## How to run — with or without the Astra client

### Option 1. Standalone browser viewer (recommended without Astra)

1. Extract the full archive into a folder, e.g. `project-map-main`. The update-only archive is for existing installations and contains no maps.
2. Install Python 3.12+ if needed. Open a terminal **in the plugin root**, next to `standalone.py`, `README.md` and `ui/`.
3. Run the command for your OS:

**Windows (PowerShell):**

```powershell
py -3 standalone.py
```

**Linux / macOS:**

```bash
python3 standalone.py
```

Use `python standalone.py` if your Python command is named `python`.

4. Keep the terminal open and navigate to **http://127.0.0.1:8000/map.html** in a browser. No Astra client, SDK, account, Node.js or `pip install` is required for viewing.
5. Press `Ctrl+C` in the terminal to stop the server.

#### Select a project without Astra

```bash
python standalone.py --list
python standalone.py --map creative-example
python standalone.py --map distro-space-atlas --port 8001
```

Replace `python` with `py -3` on Windows or `python3` on Linux/macOS as needed. Run commands separately; stop the previous server if the same port is in use. For `--port 8001`, open `http://127.0.0.1:8001/map.html`. Distro Space is included in the Atlas bundle; in a generic distribution use the names returned by `--list`.

Without `--map`, the server opens the active map. With `--map`, it selects a starting canvas; compact JSON is compiled into a temporary cache. The sidebar can open other saved maps without changing the global active marker. Location shows actual absolute paths. All viewing features — layers, scenarios, orbits, themes, legend, search, nesting, explanations, clear/restore canvas — are available without Astra. View progress and theme are stored in the browser. Standalone also supports local source attachment, draft editing, context exports, history and comparison. Use `--map-file path.json` to strictly validate and compile an external compact map into a separate temporary snapshot. The active map is never overwritten. Publishing an arbitrary external canvas to Astra storage uses `save_map`. The standalone editor saves the selected canvas only after an explicit action.

The server binds only to `127.0.0.1`, serves the UI and selected native map data, never loads the Astra bridge, does not publish maps or edit source files, and can launch an explicitly selected IDE on demand; the IDE itself may modify the attached working directory. Do not publish private maps online or include actual secrets.

### Option 2. Basic static HTTP server (no connector API)

From the plugin root:

```bash
python -m http.server 8000 --bind 127.0.0.1 --directory ui
```

Open the same URL. This displays the current `ui/data/` but does not select saved projects or compute absolute paths. The Astra bridge may fail to load, which is not fatal for basic viewing. Prefer `standalone.py`. Do not open `map.html` by double-clicking (`file://`): browser security may block JSON requests made through `fetch`.

### Option 3. As an Astra plugin

Put the plugin folder in `plugin-projects`; Astra starts it from `plugin.toml`/`main.py`. A Project Map page and eight tools appear. Plugin mode requires the `astra-plugin-sdk` in `requirements.txt`; for a manually prepared environment, run `python -m pip install -r requirements.txt` inside a virtual environment.

## Native map files (`ui/data/`)

| File | What's inside |
|---|---|
| `layers.json` | map layers (id, title, colour, coordinates, `file`) |
| `nodes-<layer>.json` | nodes of a layer: `id`, `t`, `sub`, `what`, `how`, `breaks`, `checks`, `files`, `links` |
| `files-<group>.json` | files split into groups: path  node schema |
| `overview.json` | All root nodes and cross-layer links |
| `flow.json` | overall link flow (if any) |
| `drills-flow.json` | nested drill-in schemas (if any) |
| `fileindex.json` | all project file paths |
| `start.json` | title, intro and sections of the start panel |

Check:

```bash
python -m unittest discover -s tests
```

> [!WARNING]
> If you edit json by hand - run `validate_map` afterwards, otherwise nodes without descriptions will show up on the map.

## .gitignore

At the root: `.venv/`, `.astra-venv.json` - local environment; plugin data and scripts are tracked.

## Location and clear canvas (0.6.1)

Location shows copyable local installation and map paths; use `get_plugin_location` in Astra if runtime metadata is unavailable, or start `standalone.py` for actual absolute paths without Astra. Clear canvas temporarily hides the map without deleting files. Restore map or reload to return; use `save_map` with a new name to create another project.

## 0.6.2 — visual themes and navigation

Winter (aurora and snow on unseen cards), dark and light (monochrome, effects disabled as of 0.9.0) themes are independent of orbital/classic layout. Hover, keyboard focus or opening marks a card as seen; touch users can open it. Browser-local storage remembers the theme and per-map progress when available; the legend can reset the active map's progress. The legend describes the current groups, semantic arrow colors and dash patterns and viewed count. Arrowheads are separate SVG polygons at card boundaries, recalculated during zoom and drag. When layer links are absent, real overview links can be summarized between layers. No project data is rewritten by theme or progress changes. The update archive excludes `ui/data/` and `ui/maps/`.

## 0.7.0 — Engineering Edition

Node outlines identify groups; edge colors and dash patterns identify interaction semantics independently of group and theme. Use the legend presets for all links, network topology (network plus data/monitoring/security with explicit protocol), data/storage/secrets, or control/security. Check individual types for a custom view. “Только узлы выбранных связей” (only connected nodes) hides unrelated cards on the current plane without changing the map. All links restores them. Fit zooms to the displayed graph.

| Type | Meaning | Dark palette |
|---|---|---|
| `network` | Network route / transport | Cyan-blue |
| `data` | Payload / data exchange | Green |
| `configuration` | Configuration or reference | Purple |
| `secret` | Credential provisioning (names only) | Gold |
| `storage` | Storage / volume / files | Teal |
| `deployment` | Build and deployment | Orange |
| `monitoring` | Metrics, alerts, observability | Pink |
| `security` | Access control and restrictions | Red |
| `dependency` | Logical dependency | Slate blue |
| `sequence` | Ordered steps | Light gray |
| `feedback` | Feedback | Yellow-green |
| `unknown` | Semantics not established | Dotted gray |

```json
["api", "db", "SQL query", {
  "type": "data",
  "what": "API initiates a parameterized database query.",
  "protocol": "PostgreSQL / TCP 5432",
  "payload": "SQL and parameters; results return to API",
  "protection": "Application role authentication; TLS not verified",
  "direction": "forward",
  "source": "path/to/config.yaml:12",
  "status": "Example, runtime not verified"
}]
```

`type` and `what` are required for new v2 links. `direction` is `forward` by default or `both`; different request/response payloads can use two edges. Add `protocol` only for actual network transport on data/monitoring/security edges; omit it for in-process logical flows. Ingress and ConfigMap are configuration objects, not intermediate network processes. Nontechnical projects can use dependency, sequence and feedback. Do not infer edge type from a label or include real credential values.

### Strict validation

`map-v2.schema.json` is the structural Draft 2020-12 JSON Schema; the dependency-free `engineering.py` validator also checks unique IDs, link endpoints, scenario references, duplicate links, bounded nesting, coordinates and colors. Parsing rejects duplicate JSON keys and non-finite constants. Structural validation does not establish factual truth or runtime security.

```bash
python standalone.py --validate ui/maps/distro-space-atlas.json
python standalone.py --validate ui/maps/example.json
python standalone.py --validate old-map.json --legacy
python -m unittest discover -s tests -v
```

Use `py -3` on Windows or `python3` on Linux/macOS. Astra `validate_map` is strict by default. `save_map` validates before publication and defaults to `schema_version:2` if omitted. Explicit `schema_version:1` enables legacy compatibility. Existing saved maps remain readable; untyped links appear as unknown (gray), never guessed. Add explicit types and descriptions before migrating to v2.

### Persistence and limits

Writes are staged before publication. Old saved versions are copied to `backups/<name>/<timestamp>/` outside the UI. Ordinary publication errors trigger rollback; individual JSON files are written through a temporary file and `os.replace`. This is not a multi-file ACID transaction: abrupt process termination, power loss and concurrent writers are not guaranteed safe. Close other instances and the standalone viewer during writes. `ui/data` and `ui/maps/<name>` are generated-data directories. To restore manually, stop the application, preserve current data and use the backup `map.json` and `native/`, or re-save the compact JSON with Astra. Backup retention is not automated.

Standalone viewing and CLI validation require no SDK. A browser editor and automatic version rollback are not implemented. Runtime fact verification and large-plane performance testing remain separate tasks.
