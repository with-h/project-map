"""AI: TEST_NATIVE_TRANSPORT — no real Astra client required."""
import asyncio
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from canvas_workspace import CanvasWorkspace
from standalone import handler_for, ROOT

class NativeWorkspace(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.root=Path(self.temp.name)
        from map_compiler import _compile_and_write
        from runtime_storage import ensure_workspace
        ensure_workspace(self.root)
        maps=self.root/'ui/maps'
        for p in (ROOT/'examples').glob('*.json'):
            shutil.copy2(p,maps/p.name)
            _compile_and_write(json.loads(p.read_text(encoding='utf-8')),maps/p.stem)
        (maps/'active.txt').write_text('example',encoding='utf-8')
        _compile_and_write(json.loads((maps/'example.json').read_text(encoding='utf-8')),self.root/'ui/data')
        self.maps=self.root/'ui'/'maps'; self.data=self.root/'ui'/'data'
        self.manager=CanvasWorkspace(self.root,self.maps,'example',self.data,self.maps/'example.json')
        self.dispatch=handler_for('example',self.data,workspace_manager=self.manager).dispatch
    def tearDown(self): self.manager.close(); self.temp.cleanup()
    def call(self,route,payload=None,canvas=None):
        result=self.dispatch(route,payload or {},canvas); self.assertTrue(result['ok']); return result['result']
    def test_native_data_and_catalog(self):
        self.assertIn('layers',self.call('native/data',{'file':'layers.json'}))
        self.assertEqual(self.call('native/location')['active_json'],str(self.maps/'example.json'))
        self.call('canvases/create',{'id':'newmap','title':'New'})
        self.assertEqual(self.call('native/location',canvas='newmap')['active_name'],'newmap')
        self.assertEqual(self.call('native/data',{'file':'overview.json'},'newmap')['nodes'],[])
        with self.assertRaises(ValueError): self.call('native/data',{'file':'../../main.py'})
        with self.assertRaises(ValueError): self.call('shell/execute',{'command':'whoami'})
    def test_welcome_persists(self):
        self.assertTrue(self.call('welcome/claim'))
        self.assertFalse(self.call('welcome/claim'))
        other=CanvasWorkspace(self.root,self.maps,'example',self.data,self.maps/'example.json')
        try: self.assertFalse(other.claim_welcome())
        finally: other.close()
    def test_welcome_migration(self):
        self.assertFalse(self.call('welcome/claim',{'seen':True})); self.assertFalse(self.call('welcome/claim'))
    def test_source_settings(self):
        src=self.root/'source';src.mkdir();(src/'app.py').write_text('print(1)')
        self.call('canvases/settings/save',{'folder':str(self.maps),'source':str(src),'ide':'code','compare_ref':'main'})
        settings=self.call('canvases/settings');self.assertEqual(settings['ide'],'code'); self.assertEqual(settings['compare_ref'],'main')
        self.assertEqual(self.call('source/lookup',{'path':'app.py'})[0]['path'],'app.py')
        with self.assertRaises(ValueError):self.call('canvases/settings/save',{'folder':str(self.maps),'source':str(src),'ide':'sh'})
    def test_native_plugin_method(self):
        import main
        with patch.multiple(main, ROOT=self.root, MAPS=self.maps, DATA=self.data, ACTIVE=self.maps/'active.txt',_workspace_manager=None,_workspace_dispatch=None,_workspace_active=None):
            try:
                res=asyncio.run(main.ProjectMap().workspace_request('canvases/list',{}))
                self.assertTrue(res['ok']);self.assertIn('example',[x['id'] for x in res['result']])
                res=asyncio.run(main.ProjectMap().workspace_request('native/data',{'file':'../main.py'}));self.assertFalse(res['ok'])
            finally: main._close_workspace()

    def test_chat_without_host(self):
        import main
        async def run():
            plugin=main.ProjectMap()
            result=await plugin.workspace_request('ai/send',{'text':'Explain a block'})
            self.assertFalse(result['ok']); self.assertIn('Astra',result['error'])
            self.assertFalse((await plugin.workspace_request('ai/status',{'id':'missing'}))['ok'])
        asyncio.run(run())
        result=self.dispatch('ai/send',{'text':'Explain a block'})
        self.assertFalse(result['ok']); self.assertIn('только внутри Astra',result['error'])
        self.assertFalse(self.dispatch('ai/status',{'id':'missing'})['ok'])

    def test_chat_host_background_stream(self):
        import main
        async def run():
            entered=asyncio.Event(); release=asyncio.Event(); messages=[]; chunks=[]
            class Host:
                # SDK contract: returns an async iterable, not a coroutine.
                def send_chat_message(self,text,conversation_id='',voice_enabled=False):
                    messages.append((text,conversation_id,voice_enabled))
                    async def stream():
                        entered.set(); await release.wait()
                        for chunk in ('one','two'):
                            chunks.append(chunk); yield chunk
                    return stream()
            plugin=main.ProjectMap(); plugin.host=Host()
            for text in ('','  ',None,123,'я'*(128*1024+1),'\ud800'):
                self.assertFalse((await plugin.workspace_request('ai/send',{'text':text}))['ok'])
            self.assertFalse(messages)
            result=await plugin.workspace_request('ai/send',{'text':'/explain selected node'})
            self.assertTrue(result['ok']); self.assertEqual(result['result']['state'],'queued')
            request_id=result['result']['id']
            await asyncio.wait_for(entered.wait(),1)
            status=await plugin.workspace_request('ai/status',{'id':request_id})
            self.assertEqual(status['result']['state'],'sending')
            self.assertEqual(len(messages),1); self.assertTrue(messages[0][0].startswith('Запрос от плагина Project Map (Карта проекта).'))
            self.assertTrue(messages[0][0].endswith('/explain selected node')); self.assertEqual(messages[0][1:],('',False))
            release.set(); await asyncio.wait_for(plugin._pm_chat_jobs[request_id]['task'],1)
            self.assertEqual(chunks,['one','two'])
            self.assertEqual((await plugin.workspace_request('ai/status',{'id':request_id}))['result']['state'],'finished')
        asyncio.run(run())

    def test_chat_permission_failure(self):
        import main
        async def run():
            class Host:
                def send_chat_message(self,text):
                    async def stream():
                        raise PermissionError('permission_denied')
                        yield None
                    return stream()
            plugin=main.ProjectMap();plugin.host=Host()
            r=await plugin.send_to_chat('Explain node'); self.assertTrue(r['ok'])
            request_id=r['result']['id']; await plugin._pm_chat_jobs[request_id]['task']
            status=(await plugin.workspace_request('ai/status',{'id':request_id}))['result']
            self.assertEqual(status['state'],'error'); self.assertIn('send_chat_message',status['error'])
            class ChunkHost:
                def send_chat_message(self,text):
                    async def stream():
                        yield {'code':'permission_denied'}
                    return stream()
            plugin.host=ChunkHost();r=await plugin.workspace_request('ai/send',{'text':'Explain node'})
            request_id=r['result']['id']; await plugin._pm_chat_jobs[request_id]['task']
            self.assertEqual((await plugin.workspace_request('ai/status',{'id':request_id}))['result']['state'],'error')
        asyncio.run(run())
