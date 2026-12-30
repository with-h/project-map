# Project Map guide

[README](../README.en.md) · [Русский](GUIDE.md)

## Workspace tools

| Tool | Purpose |
|---|---|
| Canvases / ⋯ | Switch maps, edit JSON, logical trash and restore |
| Small portals ↗ | Node-specific links with a hover label |
| Portals in the ☰ menu ◉ | Dropdown of linked and other available canvases |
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

AI Context Builder needs no API key and does not call a model. Source excerpts require explicit confirmation; review exports for confidential content. Developer entry points: `AGENTS.md`, English `AI: ...` markers, `PMWorkspace.registerExplanationProvider(fn)`, `PMExplorer.registerCommand(id,label,fn)` (trusted local extensions only). A development VS Code reverse-link extension is in [integrations/vscode](../integrations/vscode/README.md).

### Current limits

Evidence labels display authored `status` and `source`; they are not proof. Context Health checks structure and portal targets; Source Sync separately checks file changes. Canvas graph is currently a link list. Group offsets persist layer coordinates; overview uses independent automatic layout. Undo/redo covers layout drafts, not every action. Manual edge waypoints, full block templates, global undo and a marketplace IDE release are not implemented. MCP is a minimal local prototype, not a certified server. Real Astra and remote cross-platform CI still need testing. Do not publish local settings, maps or exports containing secrets.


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

Live example - `examples/example.json`. The format of the native files that `map.html` eats is in the table below.

### Arbitrary context

`details: [{"t":"Section title","text":"Concrete explanation"}]` is supported on layers, nodes, nested nodes and links. `status` and `source` are optional strings. The map author chooses the topics. Link format: `["a","b","label",{"type":"dependency","what":"why and what it connects","details":[{"t":"Conditions","text":"..."}],"status":"...","source":"..."}]`. Old two- or three-element links remain readable; new saves require a fourth context element with type and what by default. Top-level links connect root nodes; child_links connect immediate siblings.

**Important:** this is a visualization, not a secret manager. JSON is stored as ordinary files; the plugin does not encrypt or redact secret values. Never enter real keys, passwords or tokens. Structural validation does not establish factual completeness or accuracy.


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
python standalone.py --validate examples/creative-example.json
python standalone.py --validate examples/example.json
python standalone.py --validate old-map.json --legacy
python -m unittest discover -s tests -v
```

Use `py -3` on Windows or `python3` on Linux/macOS. Astra `validate_map` is strict by default. `save_map` validates before publication and defaults to `schema_version:2` if omitted. Explicit `schema_version:1` enables legacy compatibility. Existing saved maps remain readable; untyped links appear as unknown (gray), never guessed. Add explicit types and descriptions before migrating to v2.

### Persistence and limits

Writes are staged before publication. Old saved versions are copied to `backups/<name>/<timestamp>/` outside the UI. Ordinary publication errors trigger rollback; individual JSON files are written through a temporary file and `os.replace`. This is not a multi-file ACID transaction: abrupt process termination, power loss and concurrent writers are not guaranteed safe. Close other instances and the standalone viewer during writes. `ui/data` and `ui/maps/<name>` are generated-data directories. To restore manually, stop the application, preserve current data and use the backup `map.json` and `native/`, or re-save the compact JSON with Astra. Backup retention is not automated.

Standalone viewing, browser editing and CLI validation require no SDK. Automatic application-version rollback is not implemented. Runtime fact verification and large-plane performance testing remain separate tasks.
