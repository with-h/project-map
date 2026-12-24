# Project Map

English | [Русский](README.md)

An Astra plugin: an interactive project canvas - pretty, compact, cheap on tokens. Anyone gives their Astra a repo link or an archive, she describes the project as compact JSON - and the canvas draws it. The canvas is universal: it fits any project at any depth - from a config or a script to a game or a thesis, not just DevOps.

Three things inside:

- `ui/map.html` - the canvas renderer (layers, nodes, links, flow, drill inside);
- `ui/data/*.json` - native files of the current (active) map that `map.html` reads;
- `ui/maps/<name>/` - saved project maps; `ui/maps/active.txt` - which one is open.

> [!NOTE]
> The plugin does **not** go to repositories and does **not** parse code itself. It stores maps and draws them. The data source is the model: it reads the repo on its side and calls the `save_map` tool.

## What Astra can do with this plugin

| Tool | What it does |
|---|---|
| `list_maps` | which maps exist and which one is active |
| `validate_map(data_json)` | check a map before saving: where `what`/`how` are empty |
| `save_map(name, data_json)` | unpack the map into files and open it on the canvas |
| `get_map(name?)` | return the whole map in compact format |
| `find_node(query, name?)` | find nodes by a word in id, layer, title or story |

The map named `distro-space` is the map of Distro Space itself. It is not required in the repository: on the first `save_map` the current `ui/data` is saved locally as `distro-space`.

> [!IMPORTANT]
> Don't publish your own map unless you want to share your architecture. The workshop listing ships `ui/maps/example.json` - a three-node stub.

## Prompt for Astra (someone else's project)

Quote this together with the repo link or archive path:

```text
Analyse the project and build a project-map plugin map for it.
1) Take the structure: top-level folders = layers, key modules = nodes, explicit links = links.
2) Budget: 8-15 nodes, 2-5 layers, one line per field.
3) Every node MUST have: t (title), what (what it is, 1-2 sentences), how (list of steps how it works).
4) Optional fields: sub (short caption), breaks (what breaks), checks (how to verify), files ([{p, d}]), children (nested levels - any depth if the project is too big).
5) validate_map first, then save_map(name="<short name>", data_json=...).
6) Answer with a single JSON, no comments around it.
```

## Map format

```json
{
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
    "child_links": [["ui-form", "ui-js", "submit"]]
  }],
  "links": [["ui", "api", "POST /api/login"]],
  "flow": null,
  "start": {"title": "...", "intro": "...", "sections": []}
}
```

`what` and `how` are required on every node - they are what turns the map into a real story about the project, not just three words. `validate_map` and `audit.py` enforce this.

> [!IMPORTANT]
> **Nesting (`children`).** Any node can have a `children` array - the same kind of nodes (with their own `children`, as many levels as you like) and `child_links` for links inside. On the canvas such a block can be drilled into with a click - so the map works at any level of a project: folder  module  function  logic branch. Server fields like `src/` and `k3s/` are irrelevant here - group layout is determined by the first folder of the path, so it fits any project.

Live example - `ui/maps/example.json`. The format of the native files that `map.html` eats is in the table below.

## How to run

**As an Astra plugin:** drop the folder into `plugin-projects`, Astra starts it from `plugin.toml`/`main.py`. A <Project Map> page and five tools appear.

**As static files (just to look at a map):**

```bash
cd ui
python -m http.server 8000
# open http://localhost:8000/map.html
```

> [!CAUTION]
> Don't open `map.html` by double-clicking (`file://`) - the map fetches json via `fetch`, and the browser will block it. Any local HTTP server is needed.

## Dependencies

- Python 3.12+, `pip install -r requirements.txt` (only `astra-plugin-sdk` there, needed just to run as a plugin).
- For static viewing there are no dependencies - everything is already in the repository.

> [!TIP]
> Fully reproducible environment: `python -m venv .venv && .venv\Scripts\pip install -r requirements.txt`.

## Native map files (`ui/data/`)

| File | What's inside |
|---|---|
| `layers.json` | map layers (id, title, colour, coordinates, `file`) |
| `nodes-<layer>.json` | nodes of a layer: `id`, `t`, `sub`, `what`, `how`, `breaks`, `checks`, `files`, `links` |
| `files-<group>.json` | files split into groups: path  node schema |
| `flow.json` | overall link flow (if any) |
| `drills-flow.json` | nested drill-in schemas (if any) |
| `fileindex.json` | all project file paths |
| `start.json` | title, intro and sections of the start panel |
| `audit.py` | check: every node has `what` and `how`, non-zero exit code on gaps |

Check:

```bash
python ui/data/audit.py
```

> [!WARNING]
> If you edit json by hand - run `audit.py` afterwards, otherwise nodes without descriptions will show up on the map.

## .gitignore

At the root: `.venv/`, `.astra-venv.json` - local environment; plugin data and scripts are tracked.
