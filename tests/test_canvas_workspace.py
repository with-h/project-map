"""AI: TEST_MULTI_CANVAS — isolation, settings, strict links, safe publication."""
import copy
import json
import tempfile
import threading
import unittest
import re
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from canvas_workspace import CanvasWorkspace, read_map
from engineering import validate
from map_compiler import _compile_and_write
import standalone


class CanvasTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.maps=self.root/'ui/maps';self.maps.mkdir(parents=True)
        self.data=self.root/'ui/data';self.data.mkdir()
        self.sample=json.loads((standalone.ROOT/'examples'/'example.json').read_text(encoding='utf-8'))
        self.path=self.maps/'example.json';self.path.write_text(json.dumps(self.sample),encoding='utf-8')
        _compile_and_write(copy.deepcopy(self.sample),self.data)
        (self.maps/'active.txt').write_text('example',encoding='utf-8')
        self.w=CanvasWorkspace(self.root,self.maps,'example',self.data,self.path);self.addCleanup(self.w.close)

    def test_create_and_switch(self):
        self.w.save({'id':'empty','title':'Empty canvas'},True)
        self.assertEqual(self.w.context('empty')[0],'empty')
        self.assertEqual(json.loads((self.w.context('empty')[1]/'overview.json').read_text(encoding='utf-8'))['nodes'],[])
        self.assertEqual(self.w.context()[0],'example')
        self.assertTrue((self.maps/'empty/layers.json').is_file())
        for invalid in ('../escape','example','empty'):
            with self.assertRaises(ValueError):self.w.save({'id':invalid},True)

    def test_links_and_custom_types(self):
        obj=copy.deepcopy(self.sample);obj['canvas_links']=[{'canvas':'second','label':'Another canvas'}]
        obj['nodes'][0]['canvas_links']=obj['canvas_links'];obj['relation_types']={'custom_review':{'label':'Review','dark':'#f0aaff','light':'#703090','dash':'6 3'}};obj['links'][0][3]['type']='custom_review'
        self.assertEqual(validate(obj,True),[])
        self.w.save({'id':'linked','map':obj},True)
        native=self.w.context('linked')[1]
        self.assertEqual(json.loads((native/'layers.json').read_text(encoding='utf-8'))['relation_types'],obj['relation_types'])
        self.assertEqual(json.loads((native/'overview.json').read_text(encoding='utf-8'))['nodes'][0]['canvas_links'],obj['canvas_links'])
        obj['canvas_links'][0]['canvas']='https://evil.invalid';self.assertTrue(validate(obj,True))
        obj=copy.deepcopy(self.sample);obj['links'][0][3]['type']='custom_missing';self.assertTrue(validate(obj,True))

    def test_revision_and_backup(self):
        old,rev=read_map(self.path);obj=copy.deepcopy(old);obj['title']='Edited';self.w.save({'id':'example','map':obj,'revision':rev})
        self.assertEqual(read_map(self.path)[0]['title'],'Edited')
        self.assertEqual(json.loads((self.data/'overview.json').read_text(encoding='utf-8'))['title'],'Edited')
        self.assertEqual(read_map(self.root/'backups/example'/('workspace-'+rev)/'map.json')[0],old)
        with self.assertRaises(ValueError):self.w.save({'id':'example','map':old,'revision':rev})
        bad=copy.deepcopy(obj);bad['nodes'][0]['what']=''
        with self.assertRaises(ValueError):self.w.save({'id':'example','map':bad,'revision':read_map(self.path)[1]})
        self.assertEqual(read_map(self.path)[0]['title'],'Edited')

    def test_settings_isolation(self):
        folder=self.root/'other-maps';folder.mkdir();src=self.root/'src';src.mkdir();(src/'a.txt').write_text('text');(src/'.env').write_text('secret')
        self.w.update('example',{'folder':str(folder),'source':str(src)})
        self.w.save({'id':'other','title':'Another'},True)
        self.assertTrue((folder/'other.json').exists())
        self.assertEqual(len(self.w.connector('example').files),1);self.assertIsNone(self.w.connector('other'))
        self.assertTrue((self.root/'.pm-workspace.json').is_file())
        with self.assertRaises(ValueError):self.w.update('example',{'folder':'../bad','source':''})
        w2=CanvasWorkspace(self.root,self.maps,'example',self.data,self.path);self.addCleanup(w2.close)
        self.assertEqual(Path(w2.settings('example')['source']).resolve(),src.resolve());self.assertEqual(w2.context('other')[0],'other')

    def test_same_id_different_folders(self):
        a=self.root/'folder-a'; b=self.root/'folder-b'; a.mkdir(); b.mkdir(); src=self.root/'src'; src.mkdir(); (src/'x').write_text('x')
        self.w.update('example',{'folder':str(a),'source':''});self.w.save({'id':'work','title':'A'},True)
        self.w.update('work',{'folder':str(a),'source':str(src)});self.assertIsNotNone(self.w.connector('work'))
        self.w.update('work',{'folder':str(b),'source':str(src)});self.w.save({'id':'work','title':'B'},True)
        self.assertIsNone(self.w.connector('work'));self.assertNotEqual(self.w.history_root('work'),self.root/'backups/work')

    def test_archive_one_and_restore(self):
        self.w.save({'id':'second','title':'Second'},True)
        before=self.path.read_bytes(); rev=read_map(self.path)[1]
        with self.assertRaises(ValueError): self.w.archive({'id':'example','revision':'wrong'})
        self.w.archive({'id':'example','revision':rev})
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual([x['id'] for x in self.w.list()],['second'])
        self.assertEqual(self.w.context()[0],'second')
        with self.assertRaises(ValueError): self.w.context('example')
        with self.assertRaises(ValueError): self.w.save({'id':'example'},True)
        with self.assertRaises(ValueError): self.w.save({'id':'example','map':self.sample,'revision':rev})
        w2=CanvasWorkspace(self.root,self.maps,'example',self.data,self.path);self.addCleanup(w2.close)
        self.assertEqual([x['id'] for x in w2.trash_list()],['example'])
        w2.restore({'id':'example'});self.assertEqual(w2.context()[0],'example')
        self.assertEqual(self.path.read_bytes(),before)

    def test_clear_all_empty_and_restore(self):
        self.w.save({'id':'second','title':'Second'},True)
        before={p:p.read_bytes() for p in self.maps.glob('*.json')}
        with self.assertRaises(ValueError):self.w.archive({'ids':['example']},True)
        self.assertEqual(self.w.archive({'ids':['example','second']},True)['archived'],2)
        self.assertEqual(self.w.list(),[])
        name,data,compact=self.w.context();self.assertEqual(name,'__workspace_empty__');self.assertIsNone(compact)
        self.assertEqual(json.loads((data/'overview.json').read_text(encoding='utf-8'))['nodes'],[])
        self.assertEqual(Path(self.w.settings(name)['folder']).resolve(),self.maps.resolve())
        self.w.save({'id':'fresh'},True);self.assertEqual(self.w.context()[0],'fresh')
        self.assertEqual(self.w.restore({'all':True})['restored'],2)
        self.assertEqual(set(x['id'] for x in self.w.list()),{'example','second','fresh'})
        self.assertEqual({p:p.read_bytes() for p in before},before)

    def test_archive_scoped_to_catalog(self):
        a=self.root/'a';b=self.root/'b';a.mkdir();b.mkdir()
        self.w.update('example',{'folder':str(a),'source':''});self.w.save({'id':'same'},True)
        self.w.archive({'id':'same','revision':read_map(a/'same.json')[1]})
        self.w.update('example',{'folder':str(b),'source':''});self.w.save({'id':'same'},True)
        self.assertEqual(self.w.context('same')[2].resolve(),(b/'same.json').resolve());self.assertEqual(self.w.trash_list(),[])
        self.w.update('example',{'folder':str(a),'source':''});self.assertEqual([x['id'] for x in self.w.trash_list()],['same'])

    def test_http_routing_and_auth(self):
        self.w.save({'id':'second','title':'Second canvas'},True)
        with ThreadingHTTPServer(('127.0.0.1',0),standalone.handler_for('example',self.data,workspace_manager=self.w)) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();base=f'http://127.0.0.1:{server.server_port}'
            try:
                html=urlopen(base+'/map.html?canvas=second').read().decode();token=re.search(r'window.PM_LOCAL_TOKEN="([^"]+)"',html)[1]
                self.assertIn('canvases.js',html)
                self.assertEqual(json.load(urlopen(base+'/data/overview.json?canvas=second'))['title'],'Second canvas')
                self.assertEqual(json.load(urlopen(base+'/data/overview.json'))['title'],self.sample['title'])
                self.assertEqual(json.load(urlopen(base+'/plugin-location.json?canvas=second'))['active_name'],'second')
                def post(route,body,auth=True):
                    return json.load(urlopen(Request(base+'/api/'+route,data=json.dumps(body).encode(),headers={'Content-Type':'application/json','X-PM-Token':token if auth else 'invalid'})))
                self.assertTrue(post('canvases/create',{'id':'third','title':'Third'})['ok']);self.assertEqual(post('canvases/read?canvas=third',{})['result']['map']['title'],'Third')
                with self.assertRaises(HTTPError):post('canvases/create',{'id':'evil'},False)
                with self.assertRaises(HTTPError):urlopen(base+'/data/layers.json?canvas=../escape')
                self.assertFalse(post('canvases/create',{'id':'third'})['ok'])
                selected=post('canvases/read?canvas=example',{'id':'third'})['result'];self.assertEqual(selected['map']['title'],'Third')
                selected['map']['title']='Third edited';self.assertTrue(post('canvases/save',{'id':'third','map':selected['map'],'revision':selected['revision']})['ok'])
                self.assertFalse(post('canvases/archive',{'id':'third','revision':selected['revision']})['ok'])
                rev=post('canvases/read',{'id':'third'})['result']['revision']
                self.assertTrue(post('canvases/archive',{'id':'third','revision':rev})['ok'])
                with self.assertRaises(HTTPError):urlopen(base+'/data/overview.json?canvas=third')
                self.assertFalse(post('canvases/read',{'id':'third'})['ok'])
                self.assertTrue(post('canvases/clear-all',{'ids':['example','second']})['ok'])
                self.assertEqual(json.load(urlopen(base+'/data/overview.json'))['nodes'],[])
                self.assertEqual(len(post('canvases/trash',{})['result']),3)
                self.assertTrue(post('canvases/restore',{'all':True})['ok'])
                self.assertEqual(json.load(urlopen(base+'/data/overview.json?canvas=third'))['title'],'Third edited')
            finally:server.shutdown();thread.join()
