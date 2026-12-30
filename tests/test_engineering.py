import copy,json,tempfile,unittest,os
from pathlib import Path
from unittest.mock import patch
from test_map import main
from engineering import validate,loads
class Engineering(unittest.TestCase):
    def sample(self): return main._read(main.ROOT/'examples'/'example.json')
    def test_all_bundled_strict(self):
        for p in (main.ROOT/'examples').glob('*.json'):
            self.assertEqual(validate(main._read(p),True),[],p.name)
    def test_reject_invalid(self):
        mutations=[lambda d:d['nodes'][0].update(x=True),lambda d:d['nodes'][0].update(color='red'),lambda d:d['nodes'][0].update(typo='x'),lambda d:d['links'][0][3].update(type='wrong'),lambda d:d['links'][0][3].update(direction='reverse'),lambda d:d['links'][0][3].update(payload=[]),lambda d:d['nodes'].append(copy.deepcopy(d['nodes'][0])),lambda d:d['links'].append(copy.deepcopy(d['links'][0])),lambda d:d['start']['sections'][0].update(scenario_id='missing'),lambda d:d['nodes'][0].update(files=[{}]),lambda d:d['nodes'][0].update(children='invalid')]
        for change in mutations:
            d=self.sample();change(d);self.assertTrue(validate(d,True))
    def test_strict_requires_type(self):
        d=self.sample();d['links'][0][3].pop('type');self.assertTrue(validate(d,True));d.pop('schema_version');self.assertEqual(validate(d),[])
    def test_invalid_json(self):
        for s in ('{"a":1,"a":2}','{"a":NaN}','{"a":Infinity}'):
            with self.assertRaises(ValueError):loads(s)
    def test_stage_save_and_backup(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);maps=root/'ui/maps';data=root/'ui/data';maps.mkdir(parents=True);data.mkdir()
            with patch.multiple(main, ROOT=root,MAPS=maps,DATA=data,ACTIVE=maps/'active.txt'):
                sample=copy.deepcopy(self.sample_from_original);main._commit_map('test',sample);sample['title']='changed';main._commit_map('test',sample)
                self.assertEqual(main._read(maps/'test.json')['title'],'changed');self.assertEqual(main._read(data/'overview.json')['title'],'changed')
                b=list((root/'backups/test').glob('*/map.json'));self.assertEqual(len(b),1);self.assertNotEqual(main._read(b[0])['title'],'changed')
    def setUp(self):self.sample_from_original=self.sample()
    def test_publish_rollback(self):
        with tempfile.TemporaryDirectory() as t:
            t=Path(t);a=t/'a';b=t/'b';x=t/'x';y=t/'y'
            for p,v in [(a,'old-a'),(b,'old-b'),(x,'new-a'),(y,'new-b')]:p.write_text(v)
            real=os.replace
            def fail(src,dst):
                if Path(src)==y:raise OSError('injected')
                return real(src,dst)
            with patch('main.os.replace',side_effect=fail):
                with self.assertRaises(OSError):main._replace_set([(x,a),(y,b)])
            self.assertEqual(a.read_text(encoding='utf-8'),'old-a');self.assertEqual(b.read_text(encoding='utf-8'),'old-b')
