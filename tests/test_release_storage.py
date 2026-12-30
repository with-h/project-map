"""Clean install, upgrade overlay and release allowlist regression tests."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from runtime_storage import ensure_workspace
from map_compiler import _compile_and_write
from engineering import validate
from scripts.stage_release import stage, ROOT, FILES


def snapshot(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes()
            for p in folder.rglob('*') if p.is_file()}


class ReleaseStorage(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_blank_install(self):
        ensure_workspace(self.root)
        maps = self.root / 'ui/maps'
        self.assertEqual((maps/'active.txt').read_text(encoding='utf-8').strip(), 'workspace')
        self.assertEqual(sorted(p.name for p in maps.glob('*.json')), ['workspace.json'])
        obj = json.loads((maps/'workspace.json').read_text(encoding='utf-8'))
        self.assertEqual(validate(obj, strict=True), [])
        self.assertEqual(obj['nodes'], [])
        self.assertEqual(json.loads((self.root/'ui/data/overview.json').read_text(encoding='utf-8'))['nodes'], [])
        before = snapshot(self.root)
        ensure_workspace(self.root)
        self.assertEqual(before, snapshot(self.root))

    def test_overlay_retains_user_state(self):
        app = self.root/'installation'
        ensure_workspace(app)
        maps = app/'ui/maps'
        user = json.loads((ROOT/'examples/example.json').read_text(encoding='utf-8'))
        user['title'] = 'Private user map'
        (maps/'my-map.json').write_text(json.dumps(user), encoding='utf-8')
        _compile_and_write(user, maps/'my-map')
        _compile_and_write(user, app/'ui/data')
        (maps/'active.txt').write_text('my-map\n', encoding='utf-8')
        cfg = {'folder':str(maps), 'canvases':{str(maps/'my-map.json'):{'source':'private-source','ide':'code'}}, 'trash':{}}
        (app/'.pm-workspace.json').write_text(json.dumps(cfg), encoding='utf-8')
        (app/'.pm-welcome-seen').write_text('seen\n', encoding='utf-8')
        (app/'backups').mkdir(); (app/'backups/user.json').write_text('{}', encoding='utf-8')
        before = snapshot(app)
        dest = stage(self.root/'stage')
        shutil.copytree(dest, app, dirs_exist_ok=True)
        ensure_workspace(app)
        after = snapshot(app)
        self.assertEqual(before, {k:after[k] for k in before})

    def test_missing_native_recovery(self):
        ensure_workspace(self.root)
        maps=self.root/'ui/maps'
        before=snapshot(maps)
        shutil.rmtree(self.root/'ui/data')
        ensure_workspace(self.root)
        self.assertEqual(snapshot(maps),before)
        self.assertTrue((self.root/'ui/data/layers.json').is_file())

    def test_incomplete_runtime_not_overwritten(self):
        data=self.root/'ui/data';data.mkdir(parents=True)
        (data/'notes.txt').write_text('user data',encoding='utf-8')
        before=snapshot(self.root)
        with self.assertRaises(ValueError):ensure_workspace(self.root)
        self.assertEqual(snapshot(self.root),before)

    def test_release_excludes_runtime_data(self):
        dest=stage(self.root/'release'); files=snapshot(dest)
        self.assertEqual(set(files),set(FILES))
        for path in files:
            self.assertFalse(path.startswith(('ui/data/','ui/maps/','backups/')))
            self.assertNotIn('distro-space-atlas.json',path)
            self.assertNotIn('.pm-workspace.json',path)
        self.assertNotIn('ui/plugin-location.json',files)
        self.assertIn(b'version = "0.9.6"',files['plugin.toml'])
        self.assertIn('ui/dock.css',files)
        self.assertIn('runtime_storage.py',files)
        with self.assertRaises(ValueError):stage(dest)
