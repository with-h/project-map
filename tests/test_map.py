import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
try:
    import astra_plugin_sdk
except ImportError:
    sdk = types.ModuleType('astra_plugin_sdk')
    sdk.Plugin = object
    sdk.tool = sdk.ui_page = lambda *a, **k: lambda f: f
    sys.modules[sdk.__name__] = sdk
import main

class Maps(unittest.TestCase):
    def example(self, name='example'):
        return json.loads((main.ROOT / 'examples' / (name+'.json')).read_text(encoding='utf-8'))
    def test_examples(self):
        for name in ('example','creative-example'):
            data = self.example(name)
            self.assertEqual(main._validate(data), [])
            with tempfile.TemporaryDirectory() as d:
                path = Path(d)
                main._compile_and_write(data,path)
                self.assertEqual(main._read(path/'overview.json')['links'],data['links'])
                self.assertEqual(main._build_compact(path)['links'],data['links'])
                self.assertEqual(main._build_compact(path)['nodes'][0]['details'],data['nodes'][0]['details'])
    def test_invalid_children(self):
        data=self.example(); data['nodes'][0]['children'][0]['how']=[]
        self.assertTrue(main._validate(data))
    def test_bad_link(self):
        data=self.example(); data['links'][0][1]='ui-form'
        self.assertTrue(main._validate(data))
    def test_invalid_details(self):
        data=self.example(); data['nodes'][0]['details']=[{'t':'empty','text':''}]
        self.assertTrue(main._validate(data))
    def test_legacy_link(self):
        data=self.example(); data.pop('schema_version',None); data['links']=[['ui','api','request']]
        self.assertEqual(main._validate(data),[])
    def test_wrong_types(self):
        for data in (None, [], {'title': 12, 'nodes': None, 'layers': 'invalid'}):
            self.assertTrue(main._validate(data))
    def test_location(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); maps=root/'ui'/'maps'; data=root/'ui'/'data'
            maps.mkdir(parents=True); data.mkdir()
            active=maps/'active.txt'; active.write_text('sample')
            (maps/'sample').mkdir(); (maps/'sample'/'layers.json').write_text('{}')
            (maps/'sample.json').write_text('{}')
            with patch.multiple(main, ROOT=root, MAPS=maps, DATA=data, ACTIVE=active):
                main._publish_location()
                info=main._read(root/'ui'/'plugin-location.json')
                self.assertEqual(info['plugin_root'],str(root))
                self.assertEqual(info['active_name'],'sample')
                self.assertEqual(info['active_json'],str(maps/'sample.json'))
                self.assertEqual(info['maps'],['sample'])
if __name__=='__main__': unittest.main()
