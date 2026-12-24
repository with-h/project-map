# -*- coding: utf-8 -*-
"""Карта проекта — плагин для Astra.

Что внутри:
  * одна UI-страница «Карта проекта» (ui/map.html) — интерактивный холст;
  * тулы, через которые любая Астра сама создаёт и читает карты чужих проектов:
      list_maps, save_map, get_map, find_node, validate_map.

Карта хранится как один компактный JSON (см. README, раздел «Формат карты»).
save_map превращает его в нативные файлы ui/data/*.json, которые рисует map.html.
Активная карта — всегда в ui/data; исходники лежат в ui/maps/<имя>/.
"""
import json
import os
import shutil
from pathlib import Path

from astra_plugin_sdk import Plugin, tool, ui_page

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "ui" / "data"
MAPS = ROOT / "ui" / "maps"
ACTIVE = MAPS / "active.txt"

# Файлы нативной карты, кроме nodes-*.json и files-*.json.
BASE_FILES = ("layers.json", "flow.json", "drills-flow.json", "fileindex.json", "start.json")


def _read(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def _write(p: Path, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def _load_json_arg(arg):
    """Принимает JSON-строку или уже разобранный объект."""
    if isinstance(arg, (dict, list)):
        return arg
    if isinstance(arg, str):
        return json.loads(arg)
    raise ValueError("data_json должен быть JSON-строкой")


def _clean_dir(d: Path):
    """Удаляет сгенерированные файлы карты в папке."""
    d.mkdir(parents=True, exist_ok=True)
    for pat in ("nodes-*.json", "files-*.json"):
        for f in d.glob(pat):
            f.unlink()
    for name in BASE_FILES:
        f = d / name
        if f.exists():
            f.unlink()


def _validate(data: dict) -> list:
    """Проверяет компактную карту. Возвращает список ошибок (пустой = ок)."""
    errs = []
    if not isinstance(data, dict):
        return ["корень карты должен быть объектом"]
    if not (data.get("title") or "").strip():
        errs.append("нет title карты")
    layers = data.get("layers")
    if not isinstance(layers, list) or not layers:
        errs.append("нет непустого списка layers")
        layers = []
    layer_ids = []
    for l in layers:
        if not isinstance(l, dict) or not l.get("id"):
            errs.append("слой без id")
            continue
        if not (l.get("title") or "").strip():
            errs.append("слой %s без title" % l["id"])
        layer_ids.append(l["id"])
    nodes = data.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        errs.append("нет непустого списка nodes")
        nodes = []
    seen = set()
    for n in nodes:
        nid = n.get("id") if isinstance(n, dict) else None
        if not nid:
            errs.append("узел без id")
            continue
        if nid in seen:
            errs.append("дубль id узла: %s" % nid)
        seen.add(nid)
        if n.get("layer") not in layer_ids:
            errs.append("узел %s ссылается на неизвестный слой %r" % (nid, n.get("layer")))
        if not (n.get("t") or "").strip():
            errs.append("узел %s без t (заголовка)" % nid)
        if not (n.get("what") or "").strip():
            errs.append("узел %s без what (что это) — рассказ обязателен" % nid)
        how = n.get("how")
        if not isinstance(how, list) or not how:
            errs.append("узел %s без how (шаги как работает)" % nid)
    # вложенные уровни: children у любого узла — та же структура узла (до любой глубины)
    def _check_children(nid, ch, path):
        if ch is None:
            return
        if not isinstance(ch, list):
            errs.append("узел %s: children должен быть списком" % path)
            return
        for c in ch:
            if not isinstance(c, dict) or not c.get("id"):
                errs.append("узел %s: ребёнок без id" % path)
                continue
            cid = c["id"]
            if cid in seen:
                errs.append("дубль id узла: %s" % cid)
            seen.add(cid)
            if not (c.get("t") or "").strip():
                errs.append("узел %s без t (заголовка)" % cid)
            if not (c.get("what") or "").strip():
                errs.append("узел %s без what (что это) — рассказ обязателен" % cid)
            _check_children(cid, c.get("children"), cid)
    for n in nodes:
        if isinstance(n, dict) and n.get("id"):
            _check_children(n["id"], n.get("children"), n["id"])

    # связи внутри children (child_links) проверяем по всем id, включая вложенные
    def _child_links(n, path):
        cl0 = n.get("child_links")
        if cl0:
            for j, ln in enumerate(cl0):
                if not isinstance(ln, list) or len(ln) < 2:
                    errs.append("узел %s: child_links #%d должен быть [от, к, подпись]" % (path, j))
                    continue
                for end in ln[:2]:
                    if end not in seen:
                        errs.append("узел %s: child_links #%d ссылается на неизвестный узел %s" % (path, j, end))
        for c in (n.get("children") or []):
            cl = c.get("child_links")
            if cl:
                for j, ln in enumerate(cl):
                    if not isinstance(ln, list) or len(ln) < 2:
                        errs.append("узел %s: child_links #%d должен быть [от, к, подпись]" % (path, j))
                        continue
                    for end in ln[:2]:
                        if end not in seen:
                            errs.append("узел %s: child_links #%d ссылается на неизвестный узел %s" % (path, j, end))
            _child_links(c, path + "/" + str(c.get("id")))
    for n in nodes:
        if isinstance(n, dict) and n.get("id"):
            _child_links(n, n["id"])

    links = data.get("links") or []
    for i, ln in enumerate(links):
        if not isinstance(ln, list) or len(ln) < 2:
            errs.append("связь #%d должна быть [от, к, подпись]" % i)
            continue
        for end in ln[:2]:
            if end not in seen:
                errs.append("связь #%d ссылается на неизвестный узел %s" % (i, end))
    return errs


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
            "file": "nodes-%s.json" % l["id"],
        })
    _write(dest / "layers.json", {
        "version": 2,
        "layers": layer_list,
        "links": data.get("layer_links") or [],
    })

    # Узлы по слоям.
    from collections import OrderedDict
    by_layer = OrderedDict((l["id"], []) for l in layers)
    for n in nodes:
        by_layer[n["layer"]].append(n)

    fileindex = []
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
            for k in ("breaks", "checks", "kind", "ns", "ports", "replicas", "allow_in", "allow_out"):
                if n.get(k) is not None:
                    node[k] = n[k]
            if n.get("files"):
                node["files"] = n["files"]
            if n.get("children"):
                node["children"] = n["children"]
                if n.get("child_links"):
                    node["child_links"] = n["child_links"]
            def _collect_files(x):
                for f in (x.get("files") or []):
                    fp = f.get("p") if isinstance(f, dict) else (f[0] if isinstance(f, list) and f else None)
                    if fp and fp not in fileindex:
                        fileindex.append(fp)
                for c in (x.get("children") or []):
                    _collect_files(c)
            _collect_files(n)
            out_nodes.append(node)
        ids = {n["id"] for n in ns}
        layer_links = [[ln[0], ln[1], ln[2] if len(ln) > 2 else ""] for ln in links if ln[0] in ids and ln[1] in ids]
        _write(dest / ("nodes-%s.json" % lid), {
            "id": lid,
            "title": l.get("title") or lid,
            "color": l.get("color") or "#4da8ff",
            "nodes": out_nodes,
            "links": layer_links,
        })
    _write(dest / "fileindex.json", fileindex)

    flow = data.get("flow")
    if isinstance(flow, dict) and flow.get("nodes"):
        flow.setdefault("id", "flow")
        flow.setdefault("title", "Поток")
        flow.setdefault("color", "#38bdf8")
        flow.setdefault("links", [])
        flow.setdefault("columns", [])
        _write(dest / "flow.json", flow)

    start = data.get("start")
    if isinstance(start, dict) and start.get("title"):
        _write(dest / "start.json", start)
    else:
        _write(dest / "start.json", {
            "title": data["title"],
            "intro": data.get("intro") or "Карта проекта. Клик по блоку — подробности.",
            "sections": [],
        })


def _build_compact(d: Path) -> dict:
    """Собирает компактную карту обратно из нативных файлов папки."""
    layers = _read(d / "layers.json").get("layers", [])
    title = ""
    intro = ""
    sp = d / "start.json"
    if sp.exists():
        st = _read(sp)
        title = st.get("title") or ""
        intro = st.get("intro") or ""
    out_layers = []
    all_nodes = []
    all_links = []
    for l in layers:
        nf = d / l.get("file", "nodes-%s.json" % l["id"])
        if not nf.exists():
            continue
        ld = _read(nf)
        out_layers.append({
            "id": l["id"], "title": l.get("title") or l["id"],
            "color": l.get("color") or "#4da8ff", "desc": l.get("desc") or "",
        })
        for n in ld.get("nodes", []):
            node = {k: n[k] for k in ("id", "layer") if k in n}
            node["layer"] = l["id"]
            for k in ("t", "sub", "what", "how", "breaks", "checks", "files",
                      "kind", "ns", "ports", "replicas", "allow_in", "allow_out",
                      "children", "child_links"):
                if k in n:
                    node[k] = n[k]
            all_nodes.append(node)
        for ln in ld.get("links", []):
            all_links.append(ln)
    out = {"title": title, "intro": intro, "layers": out_layers, "nodes": all_nodes, "links": all_links}
    if (d / "flow.json").exists():
        out["flow"] = _read(d / "flow.json")
    return out


def _copy_map_files(src: Path, dest: Path):
    _clean_dir(dest)
    for f in src.iterdir():
        if f.is_file() and (f.name in BASE_FILES or f.name.startswith("nodes-") or f.name.startswith("files-")):
            shutil.copy2(f, dest / f.name)


def _active_name() -> str:
    if ACTIVE.exists():
        return ACTIVE.read_text(encoding="utf-8").strip()
    return "distro-space"


def _ensure_distro_backup():
    """Первый раз: сохраняет текущую карту ui/data как maps/distro-space."""
    if (MAPS / "distro-space").exists():
        return
    if (DATA / "layers.json").exists():
        _copy_map_files(DATA, MAPS / "distro-space")


@ui_page("map", "Карта проекта", "map.html")
class ProjectMap(Plugin):

    @tool("Список карт проектов: какие уже созданы и какая открыта сейчас.")
    async def list_maps(self):
        _ensure_distro_backup()
        names = []
        if MAPS.exists():
            names = sorted(p.name for p in MAPS.iterdir() if p.is_dir())
        return {"active": _active_name(), "maps": names}

    @tool("Сохранить карту проекта и открыть её в холсте. data_json — JSON-строка в формате карты: {title, intro, layers:[{id,title,color,desc}], nodes:[{id,layer,t,sub,what,how:[...],breaks,checks,files:[{p,d}], children?:[...], child_links?:[[от,к,подпись]]}], links:[[от,к,подпись]], flow?, start?}. У каждого узла обязательны what и how — полный рассказ о блоке. children — вложенные уровни (клик по блоку проваливает внутрь), любой глубины и для любого проекта, не только DevOps.")
    async def save_map(self, name: str, data_json: str):
        name = (name or "").strip()
        if not name or any(c in name for c in "/\\.."):
            return {"ok": False, "error": "недопустимое имя карты"}
        try:
            data = _load_json_arg(data_json)
        except Exception as e:
            return {"ok": False, "error": "JSON не разобрался: %s" % e}
        errs = _validate(data)
        if errs:
            return {"ok": False, "errors": errs[:30], "total_errors": len(errs)}
        _ensure_distro_backup()
        _compile_and_write(data, MAPS / name)
        # делаем карту активной — копируем нативные файлы в ui/data, которую рисует map.html
        _copy_map_files(MAPS / name, DATA)
        ACTIVE.write_text(name, encoding="utf-8")
        return {"ok": True, "name": name, "nodes": len(data["nodes"]),
                "layers": len(data["layers"]), "note": "Карта сохранена и открыта. Обнови вкладку «Карта проекта»."}

    @tool("Вернуть карту проекта целиком в компактном формате (по имени; без имени — активная).")
    async def get_map(self, name: str = ""):
        _ensure_distro_backup()
        name = (name or _active_name()).strip()
        d = MAPS / name
        if not d.exists():
            return {"ok": False, "error": "нет такой карты: %s" % name}
        return _build_compact(d)

    @tool("Найти узлы карты по слову в заголовке, подписи или описании. Вернёт id, слой, заголовок и суть.")
    async def find_node(self, query: str, name: str = ""):
        _ensure_distro_backup()
        name = (name or _active_name()).strip()
        d = MAPS / name
        if not d.exists():
            return {"ok": False, "error": "нет такой карты: %s" % name}
        q = (query or "").strip().lower()
        if not q:
            return {"error": "пустой запрос"}
        res = []
        data = _build_compact(d)
        for n in data["nodes"]:
            hay = " ".join(str(n.get(k, "")) for k in ("t", "sub", "what")).lower()
            if q in hay:
                res.append({"id": n["id"], "layer": n["layer"], "t": n.get("t"),
                            "sub": n.get("sub"), "what": n.get("what"), "how": n.get("how")})
        return {"query": query, "count": len(res), "nodes": res[:20]}

    @tool("Проверить карту перед сохранением: data_json — JSON-строка. Скажет, каких полей не хватает.")
    async def validate_map(self, data_json: str):
        try:
            data = _load_json_arg(data_json)
        except Exception as e:
            return {"ok": False, "error": "JSON не разобрался: %s" % e}
        errs = _validate(data)
        ok = not errs
        return {"ok": ok, "errors": errs[:30], "total_errors": len(errs),
                "nodes": len(data.get("nodes", [])) if isinstance(data, dict) else 0}


if __name__ == "__main__":
    ProjectMap().run()
