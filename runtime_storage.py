"""Initialize an installation without publishing user maps in release archives."""
import json
import re
import shutil
import tempfile
from pathlib import Path
from map_compiler import _compile_and_write
from engineering import loads, validate


def ensure_workspace(root):
    """Only create missing runtime files; never replace an existing map/config.

    Existing installations retain their original paths (including browser identity).
    A missing native cache can be recovered from an explicitly selected saved map.
    """
    root = Path(root)
    ui = root / 'ui'
    maps, data = ui / 'maps', ui / 'data'
    marker = maps / 'active.txt'
    if (data / 'layers.json').is_file():
        return
    if data.exists() and any(data.iterdir()):
        raise ValueError('Existing ui/data is incomplete; back it up and restore it before starting.')
    maps.mkdir(parents=True, exist_ok=True)
    if marker.is_file():
        name = marker.read_text(encoding='utf-8').strip()
        if not re.fullmatch(r'[A-Za-z0-9_-]+', name):
            raise ValueError('Invalid active map name; restore ui/maps/active.txt.')
        compact = maps / (name + '.json')
        native = maps / name
        if (native / 'layers.json').is_file():
            # Recover old native-only maps without changing saved files.
            with tempfile.TemporaryDirectory(prefix='.pm-init-', dir=ui) as tmp:
                staged = Path(tmp) / 'data'
                staged.mkdir()
                for f in native.iterdir():
                    if f.is_file() and re.fullmatch(r'(?:layers|overview|flow|drills-flow|fileindex|start|nodes-[A-Za-z0-9_-]+|files-[A-Za-z0-9_-]+)\.json', f.name):
                        shutil.copy2(f, staged / f.name)
                if data.exists():
                    data.rmdir()
                staged.rename(data)
            return
        if not compact.is_file():
            raise ValueError('Active map is missing; restore it from backup.')
        obj = loads(compact.read_text(encoding='utf-8'))
        errors = validate(obj, strict=True)
        if errors:
            raise ValueError('Cannot recover active map: ' + errors[0])
    else:
        if any(maps.iterdir()):
            raise ValueError('Saved maps exist but active.txt is missing. Restore the active marker from backup.')
        name = 'workspace'
        obj = {'schema_version': 2, 'title': 'New workspace',
               'layers': [{'id': 'main', 'title': 'Main', 'color': '#4da8ff'}],
               'nodes': [], 'links': []}
        compact = maps / (name + '.json')
        with compact.open('x', encoding='utf-8') as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
        with marker.open('x', encoding='utf-8') as f:
            f.write(name + '\n')
    # Compile into a sibling temporary directory, then publish only missing data.
    with tempfile.TemporaryDirectory(prefix='.pm-init-', dir=ui) as tmp:
        staged = Path(tmp) / 'data'
        _compile_and_write(obj, staged)
        if data.exists():
            data.rmdir()  # succeeds only when still empty
        staged.rename(data)
    native = maps / name
    if not native.exists():
        shutil.copytree(data, native)
