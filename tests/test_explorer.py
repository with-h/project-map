import json
import tempfile
import unittest
from pathlib import Path
from project_tools import analyze, change_preview
from mcp_server import dispatch
from engineering import validate


def sample(title='Demo'):
    return {'schema_version':2,'title':title,'layers':[{'id':'main','title':'Main','color':'#4da8ff'}], 'nodes':[{'id':'root','layer':'main','t':'Root','what':'Root file','how':['Read it'],'files':[{'p':'src/main.py'}],'children':[{'id':'child','t':'Child','what':'Nested','how':['Study']}]}],'links':[]}

class ExplorerTests(unittest.TestCase):
    def test_scoped_portals_search_health(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); a=sample(); b=sample('Second');a['canvas_links']=[{'canvas':'second','label':'Jump','node':'child','scope':'nodes/root'},{'canvas':'gone','label':'Missing'}]
            self.assertEqual(validate(a,strict=True),[])
            paths={k:p/(k+'.json') for k in ('first','second')}
            for k,m in [('first',a),('second',b)]:paths[k].write_text(json.dumps(m))
            r=analyze(paths,file='src/main.py');self.assertEqual(len(r['matches']),2);self.assertEqual(r['nodes_scanned'],4);self.assertEqual(len(r['issues']),1);self.assertIn('gone',r['issues'][0]['problem'])
            a['canvas_links'][0]['scope']='flow';paths['first'].write_text(json.dumps(a));self.assertEqual(len(analyze(paths)['issues']),2)
    def test_git_preview(self):
        r=change_preview(sample(),{'changes':[{'path':'src/main.py'}],'sources':[{'git':{'branch_files':['new.txt']}}]});self.assertEqual(r['total'],1);self.assertEqual(r['unmapped'],['new.txt'])
    def test_mcp_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);f=p/'example.json';f.write_text(json.dumps(sample()))
            def call(method,params):return dispatch({'jsonrpc':'2.0','id':1,'method':method,'params':params},[p])['result']
            self.assertEqual(call('initialize',{'protocolVersion':'2025-06-18'})['serverInfo']['version'],'0.9.3')
            self.assertEqual(len(call('tools/list',{})['tools']),6)
            def tool(name,arguments):return call('tools/call',{'name':name,'arguments':arguments})
            r=tool('get_node_context',{'canvas':'example','node':'child','scope':'nodes/root'});self.assertFalse(r['isError']);self.assertEqual(json.loads(r['content'][0]['text'])['node']['id'],'child')
            self.assertTrue(tool('get_node_context',{'canvas':'../secret','node':'root'})['isError']);self.assertTrue(tool('create_draft',{'title':'New','path':'x'})['isError']);self.assertFalse(tool('create_draft',{'title':'New'})['isError']);self.assertEqual(len(list(p.iterdir())),1)
    def test_invalid_portal_scope(self):
        m=sample();m['canvas_links']=[{'canvas':'example','label':'Invalid','scope':'nodes/root'}];self.assertTrue(validate(m,strict=True))
