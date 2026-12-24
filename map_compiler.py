"""Map compiler shared by Astra and the local viewer.
# AI: MAP_COMPILER — compact schema to native view data.
"""
import json
from pathlib import Path

def _clean_dir(d):
    d.mkdir(parents=True,exist_ok=True)
    for f in d.iterdir():
        if f.is_file() and (f.name in ('layers.json','flow.json','drills-flow.json','fileindex.json','start.json','overview.json') or f.name.startswith(('nodes-','files-')) and f.suffix=='.json'):
            f.unlink()

def _write(p,obj):
    p.write_text(json.dumps(obj,ensure_ascii=False,indent=1,allow_nan=False),encoding='utf-8')

def _compile_and_write(data: dict, dest: Path):
    """Раскладывает компактную карту в нативные файлы map.html."""
    _clean_dir(dest)
    layers = data["layers"]
    nodes = data["nodes"]

    # Слои: если у слоя не задана позиция — сетка 3 в ряд.
    layer_list = []
    for i, l in enumerate(layers):
        col, row = i % 3, i // 3
        layer_list.append({
            "id": l["id"],
            "title": l.get("title") or l["id"],
            "color": l.get("color") or "#4da8ff",
            "x": l.get("x", 80 + col * 340),
            "y": l.get("y", 60 + row * 280),
            "desc": l.get("desc") or "",
            **{k: l[k] for k in ("details", "status", "source") if k in l},
            "file": "nodes-%s.json" % l["id"],
        })
    _write(dest / "layers.json", {
        "version": 2,
        "layers": layer_list,
        "links": data.get("layer_links") or [],
        "canvas_links": data.get("canvas_links") or [],
        "relation_types": data.get("relation_types") or {},
    })

    # Узлы по слоям.
    from collections import OrderedDict
    by_layer = OrderedDict((l["id"], []) for l in layers)
    for n in nodes:
        by_layer[n["layer"]].append(n)

    fileindex = []
    seen_files = set()
    def _collect_files(x):
        for f in (x.get("files") or []):
            fp = f.get("p") if isinstance(f, dict) else (f[0] if isinstance(f, list) and f else None)
            if fp and fp not in seen_files:
                seen_files.add(fp)
                fileindex.append(fp)
        for c in (x.get("children") or []):
            _collect_files(c)
    for l in layers:
        lid = l["id"]
        ns = by_layer[lid]
        out_nodes = []
        links = data.get("links") or []
        for i, n in enumerate(ns):
            col, row = i % 3, i // 3
            node = {
                "id": n["id"],
                "t": n["t"],
                "sub": n.get("sub") or "",
                "x": n.get("x", 60 + col * 340),
                "y": n.get("y", 40 + row * 170),
                "what": n.get("what") or "",
                "how": n.get("how") or [],
            }
            for k in ("breaks", "checks", "kind", "ns", "ports", "replicas", "allow_in", "allow_out", "details", "status", "source", "color", "group", "canvas_links"):
                if n.get(k) is not None:
                    node[k] = n[k]
            if n.get("files"):
                node["files"] = n["files"]
            if n.get("children"):
                node["children"] = n["children"]
                if n.get("child_links"):
                    node["child_links"] = n["child_links"]
            _collect_files(n)
            out_nodes.append(node)
        ids = {n["id"] for n in ns}
        layer_links = [ln for ln in links if ln[0] in ids and ln[1] in ids]
        _write(dest / ("nodes-%s.json" % lid), {
            "id": lid,
            "title": l.get("title") or lid,
            "color": l.get("color") or "#4da8ff",
            "nodes": out_nodes,
            "links": layer_links,
        })
    # Общая плоскость: сохраняем межслойные связи и исходный контекст.
    overview_nodes = []
    for j, l in enumerate(layers):
        for i, n in enumerate(by_layer[l["id"]]):
            overview_nodes.append(dict(n, x=j * 460 + 60, y=i * 190 + 80,
                                       color=l.get("color") or "#4da8ff"))
    _write(dest / "overview.json", {"title": data["title"], "nodes": overview_nodes,
                                    "links": data.get("links") or []})

    flow = data.get("flow")
    if isinstance(flow, dict) and flow.get("nodes"):
        flow.setdefault("id", "flow")
        flow.setdefault("title", "Поток")
        flow.setdefault("color", "#38bdf8")
        flow.setdefault("links", [])
        flow.setdefault("columns", [])
        _write(dest / "flow.json", flow)
        for n in flow["nodes"]: _collect_files(n)
    _write(dest / "fileindex.json", fileindex)

    start = data.get("start")
    if isinstance(start, dict) and start.get("title"):
        _write(dest / "start.json", start)
    else:
        _write(dest / "start.json", {
            "title": data["title"],
            "intro": data.get("intro") or "Карта проекта. Клик по блоку — подробности.",
            "sections": [],
        })


