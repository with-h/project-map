"""AI: TEST_SOURCE_CONNECTOR — safety, provenance, API and branch metadata."""
import json
import re
import stat
import subprocess
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from unittest.mock import patch
from source_connector import SourceConnector, relative_path
from engineering import validate
import standalone

class SourceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name); self.src=self.root/'src'; self.src.mkdir()
        (self.src/'Dockerfile').write_text('FROM scratch\n')
        (self.src/'.env').write_text('FAKE_TEST_SECRET=example')
        (self.src/'folder').mkdir(); (self.src/'folder'/'Dockerfile').write_text('FROM scratch\n# nested')
    def connect(self,*sources,**kwargs):
        c=SourceConnector(sources or [self.src],**kwargs);self.addCleanup(c.close);return c
    def test_exact_lookup_and_preview(self):
        c=self.connect();self.assertEqual(len(c.files),2)
        self.assertEqual(len(c.lookup('Dockerfile')),1);self.assertEqual(c.lookup('missing/Dockerfile'),[])
        self.assertEqual(c.preview('0','Dockerfile')['text'],'FROM scratch\n')
        self.assertEqual(c.lookup('.env'),[])
        with self.assertRaises(ValueError):c.preview('0','.env')
        for path in ('../etc/passwd','/etc/passwd','C:/x','a\\b','a//b','a/../b','NUL','a:stream'):
            with self.assertRaises(ValueError):relative_path(path)
    def test_multiple_roots_and_scan(self):
        b=self.root/'other';b.mkdir();(b/'Dockerfile').write_text('other')
        c=self.connect(self.src,b);self.assertEqual(len(c.lookup('Dockerfile')),2)
        (self.src/'Dockerfile').write_text('new');(self.src/'folder'/'Dockerfile').unlink();(self.src/'new.py').write_text('pass')
        changes=c.scan()['changes'];self.assertEqual({x['status'] for x in changes},{'changed','new','missing'})
        self.assertEqual(validate(c.draft(),strict=True),[])
    def test_symlinks_excluded_and_rechecked(self):
        outside=self.root/'outside.txt';outside.write_text('private')
        try: (self.src/'link').symlink_to(outside)
        except OSError as exc: self.skipTest('Symlink privilege unavailable: '+str(exc))
        c=self.connect();self.assertEqual(c.lookup('link'),[])
        (self.src/'Dockerfile').unlink();(self.src/'Dockerfile').symlink_to(outside)
        with self.assertRaises(ValueError):c.preview('0','Dockerfile')
    def test_archive_root_and_cleanup(self):
        z=self.root/'src.zip'
        with zipfile.ZipFile(z,'w') as f:f.writestr('repo/Dockerfile','FROM scratch');f.writestr('repo/.env','secret')
        c=self.connect(z);self.assertEqual(len(c.lookup('Dockerfile')),1);self.assertEqual(c.lookup('.env'),[])
        p=c.roots[0]['root'];c.close();self.assertFalse(p.exists())
    def test_archive_traversal_and_link(self):
        for name in ('../escape','C:/evil','repo/../evil'):
            z=self.root/'bad.zip'
            with zipfile.ZipFile(z,'w') as f:f.writestr(name,'bad')
            with self.assertRaises(ValueError):SourceConnector([z])
        z=self.root/'bad.zip';info=zipfile.ZipInfo('link');info.create_system=3;info.external_attr=(stat.S_IFLNK|0o777)<<16
        with zipfile.ZipFile(z,'w') as f:f.writestr(info,'/etc/passwd')
        with self.assertRaises(ValueError):SourceConnector([z])
    def test_ide_requires_opt_in_and_no_shell(self):
        c=self.connect()
        with self.assertRaises(ValueError):c.open_ide('0','Dockerfile')
        c.ide='code'
        with patch('source_connector.shutil.which',return_value='/usr/bin/code'),patch('source_connector.subprocess.Popen') as pop:
            c.open_ide('0','Dockerfile',7)
            self.assertEqual(pop.call_args.args[0],['/usr/bin/code','--goto',str(self.src/'Dockerfile')+':7']);self.assertFalse(pop.call_args.kwargs['shell'])
    def test_git_branch_metadata(self):
        import shutil
        if not shutil.which('git'):self.skipTest('git unavailable')
        def git(*args):return subprocess.run(['git','-C',str(self.src),*args],check=True,capture_output=True)
        git('init','-b','main');git('config','user.email','test@example.invalid');git('config','user.name','Test');git('add','Dockerfile');git('commit','-m','base');git('checkout','-b','feature');(self.src/'Dockerfile').write_text('FROM scratch\n# change');git('add','Dockerfile');git('commit','-m','change')
        c=self.connect(compare_ref='main');info=c.status()['sources'][0]['git'];self.assertEqual(info['branch'],'feature');self.assertEqual(info['branch_files'],['Dockerfile']);self.assertEqual(c.lookup('.git/config'),[])
    def test_token_origin_and_api(self):
        c=self.connect();name,data=standalone.choose_map('creative-example')
        with ThreadingHTTPServer(('127.0.0.1',0),standalone.handler_for(name,data,c)) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();base=f'http://127.0.0.1:{server.server_port}'
            try:
                html=urlopen(base+'/map.html').read().decode();token=re.search(r'window.PM_LOCAL_TOKEN="([^"]+)"',html)[1]
                def post(route,body,headers=None):
                    h={'Content-Type':'application/json','X-PM-Token':token};h.update(headers or {});return json.load(urlopen(Request(base+'/api/'+route,data=json.dumps(body).encode(),headers=h)))
                self.assertEqual(post('source/lookup',{'path':'Dockerfile'})['result'][0]['path'],'Dockerfile')
                self.assertTrue(post('source/preview',{'source':'0','path':'Dockerfile'})['ok']);self.assertFalse(post('source/preview',{'source':'0','path':'../outside'})['ok'])
                self.assertTrue(post('source/draft',{})['ok']);self.assertTrue(post('validate',{'map':post('map',{})['result']})['result']['ok'])
                for headers in ({'X-PM-Token':'wrong'},{'Origin':'https://evil.invalid'},{'Host':'evil.invalid'}):
                    with self.assertRaises(HTTPError) as err:post('source/status',{},headers)
                    self.assertEqual(err.exception.code,403)
            finally:server.shutdown();thread.join()
