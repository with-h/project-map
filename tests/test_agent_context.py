"""AI: TEST_AGENT_CONTEXT — scoped graph evidence and static scan."""
import json
import tempfile
import unittest
from pathlib import Path
from agent_context import node_context
from source_connector import SourceConnector
from engineering import validate

class AgentContextTests(unittest.TestCase):
    def test_scoped_context(self):
        data=json.loads((Path(__file__).resolve().parents[1]/'examples/example.json').read_text(encoding='utf-8'))
        result=node_context(data,'ui','nodes')
        self.assertEqual(result['node']['id'],'ui')
        self.assertEqual(result['contract'],'project-map.explain.v1')
        self.assertTrue(result['relations'])
        self.assertTrue(result['neighbors'])
        self.assertNotIn('children',result['node'])
        with self.assertRaises(ValueError):node_context(data,'ui','flow')
    def test_static_draft(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'script.py').write_text('import os\nclass Example:\n    def run(self):\n        return 1\n')
            c=SourceConnector([d]);self.addCleanup(c.close)
            draft=c.draft();self.assertEqual(validate(draft,strict=True),[])
            details=draft['nodes'][0]['children'][0]['details']
            self.assertTrue(any(x['t']=='ClassDef Example' for x in details))
            self.assertTrue(any(x['t']=='FunctionDef run' for x in details))
            self.assertEqual(draft['links'],[])
            c.close()
