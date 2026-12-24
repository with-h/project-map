"""AI: CANVAS_WORKSPACE / SETTINGS / ATOMIC_SAVE — local, explicit user actions only."""
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from engineering import loads, validate
from map_compiler import _compile_and_write
from source_connector import SourceConnector, IDE_NAMES

NAME = re.compile(r'[A-Za-z0-9_-]{1,128}\Z')
LIMIT = 24 * 1024 * 1024
EMPTY = "__workspace_empty__"


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(value, ensure_ascii=False, allow_nan=False, indent=1).encode('utf-8')
    if len(raw) > LIMIT: raise ValueError('JSON exceeds 24 MiB')
    fd, temp = tempfile.mkstemp(prefix='.pm-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp): os.unlink(temp)


def read_map(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > LIMIT: raise ValueError('Map unavailable or too large')
    raw = path.read_bytes()
    return loads(raw.decode('utf-8')), hashlib.sha256(raw).hexdigest()


class CanvasWorkspace:
    def __init__(self, root, maps, default, data, compact, connector=None, ide=None, compare_ref=None, launcher=None):
        self.root, self.builtin = Path(root), Path(maps)
        self.default, self.default_data, self.default_compact = default, data, compact
        self.default_connector = connector
        self.ide, self.compare_ref, self.launcher = ide, compare_ref, launcher
        self.config_path = self.root / '.pm-workspace.json'
        self.config = {'folder':str(self.builtin), 'canvases':{}}
        if self.config_path.is_file():
            value = loads(self.config_path.read_text(encoding='utf-8'))
            if isinstance(value, dict) and isinstance(value.get('folder'), str) and isinstance(value.get('canvases'), dict): self.config = value
        self.temp = tempfile.TemporaryDirectory(prefix='pm-canvases-')
        self.cache, self.connectors = {}, {}
        self.config.setdefault("canvases",{})
        if not isinstance(self.config.get("trash"),dict): self.config["trash"]={}

    def close(self):
        for c in self.connectors.values(): c.close()
        self.temp.cleanup()

    # AI: WELCOME_ONCE — installation-local marker, shared across UI transports.
    def claim_welcome(self, already_seen=False):
        marker=self.root / '.pm-welcome-seen'
        if marker.is_symlink(): raise ValueError('Invalid welcome marker')
        try:
            with marker.open('x',encoding='utf-8') as f: f.write('seen\n')
        except FileExistsError:
            return False
        return not already_seen

    def folder(self):
        return Path(self.config['folder'])

    def raw_catalog(self):
        # Built-ins remain visible. Explicit external directory has no implicit recursive access.
        out = {}
        for folder in dict.fromkeys((self.builtin, self.folder())):
            if not folder.is_dir(): continue
            for p in sorted(folder.glob('*.json')):
                if NAME.fullmatch(p.stem) and p.is_file() and not p.is_symlink():
                    if p.stem in out and out[p.stem] != p: continue  # built-in ID wins; reject collision on create
                    out[p.stem] = p
        return out

    # AI: CANVAS_TRASH — reversible catalog removal, never deletes project files.
    def catalog(self):
        return {k:p for k,p in self.raw_catalog().items() if str(p.resolve()) not in self.config['trash']}

    def default_available(self):
        return not self.default_compact or str(Path(self.default_compact).resolve()) not in self.config['trash']

    def trash_list(self):
        return [{'id':k,'path':str(p)} for k,p in self.raw_catalog().items() if str(p.resolve()) in self.config['trash']]

    def archive(self, payload, all_maps=False):
        available=self.catalog()
        if all_maps:
            # Require the exact visible catalog confirmed by the user; no hidden paths.
            if payload.get('ids') != sorted(available): raise ValueError('Catalog changed; reopen confirmation')
            if self.default_available() and self.default not in available: raise ValueError('External or native-only snapshot is read-only')
            selected=available
        else:
            name=payload.get('id')
            if not isinstance(name,str) or name not in available: raise ValueError('Canvas not found')
            path=available[name]
            if payload.get('revision') != read_map(path)[1]: raise ValueError('Canvas changed; reopen confirmation')
            selected={name:path}
        new=copy.deepcopy(self.config)
        for name,path in selected.items():
            new['trash'][str(path.resolve())]=name
        atomic_json(self.config_path,new)
        self.config=new
        return {'archived':len(selected),'canvases':self.list()}

    def restore(self,payload):
        name=payload.get('id')
        trashed={x['id']:x['path'] for x in self.trash_list()}
        if payload.get('all') is True: selected=list(trashed.values())
        elif isinstance(name,str) and name in trashed: selected=[trashed[name]]
        else: raise ValueError('Canvas not in trash')
        new=copy.deepcopy(self.config)
        for path in selected: new['trash'].pop(str(Path(path).resolve()),None)
        atomic_json(self.config_path,new); self.config=new
        return {'restored':len(selected),'canvases':self.list()}

    def list(self):
        result = [{'id':k,'path':str(v)} for k,v in self.catalog().items()]
        if self.default_available() and self.default not in {x['id'] for x in result}: result.append({'id':self.default,'path':str(self.default_compact or '')})
        return result

    def context(self, name=None):
        if not name:
            name=self.default if self.default_available() else next(iter(self.catalog()),EMPTY)
        if name==EMPTY and not self.list():
            dest=Path(self.temp.name)/EMPTY
            if not dest.exists(): _compile_and_write({'schema_version':2,'title':'Empty workspace','layers':[{'id':'main','title':'Main','color':'#4da8ff'}],'nodes':[],'links':[]},dest)
            return EMPTY,dest,None
        if name==self.default and not self.default_available(): raise ValueError('Canvas is in trash')
        if name == self.default and not self.default_compact: return name, self.default_data, None
        if not NAME.fullmatch(name): raise ValueError('Invalid canvas ID')
        compact = self.catalog().get(name)
        if name == self.default and self.default_compact and not compact: compact = self.default_compact
        if compact is None: raise ValueError('Unknown canvas: '+name)
        # Never compile unvalidated input; cache by file hash, not timestamp alone.
        if compact.is_symlink(): raise ValueError("Symlink maps are not supported")
        stat=compact.stat()
        signature=(stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_ino)
        old=self.cache.get(str(compact))
        if old and old[0]==signature: return name,old[1],compact
        obj, rev = read_map(compact)
        errors = validate(obj, strict=True)
        if errors: raise ValueError('Invalid canvas: '+errors[0])
        dest = Path(self.temp.name) / hashlib.sha256((str(compact)+rev).encode()).hexdigest()
        _compile_and_write(copy.deepcopy(obj),dest)
        self.cache[str(compact)]=(signature,dest)
        if old and old[1]!=dest: shutil.rmtree(old[1],ignore_errors=True)
        return name, dest, compact

    def identity(self,name):
        path=self.catalog().get(name)
        if name==EMPTY and not self.list(): return str(self.root / EMPTY)
        if path is None and name==self.default and self.default_available(): path=self.default_compact or self.default_data
        if path is None: raise ValueError('Unknown canvas')
        return str(Path(path).resolve())

    def history_root(self,name):
        path=Path(self.identity(name))
        key=name if path.parent==self.builtin.resolve() else name+'-'+hashlib.sha256(str(path).encode()).hexdigest()[:16]
        return self.root/'backups'/key

    def settings(self, name):
        key=self.identity(name)
        entry=self.config['canvases'].get(key,{})
        return {'folder':str(self.folder()),'source':entry.get('source',''),'ide':entry.get('ide',self.ide or ''),'compare_ref':entry.get('compare_ref',self.compare_ref or ''), 'canvases':self.list(),'cli_sources':bool(name==self.default and self.default_connector and key not in self.config['canvases'])}

    def update(self, name, payload):
        folder = payload.get('folder',str(self.folder())); source = payload.get('source','')
        if not isinstance(folder,str) or not isinstance(source,str): raise ValueError('Expected paths')
        p = Path(folder).expanduser()
        if not p.is_absolute() or not p.is_dir(): raise ValueError('Visualization folder must be an existing absolute directory')
        p=p.resolve(strict=True)
        if p in (self.root,self.root/'ui',self.root/'ui'/'data') or (self.root/'ui'/'data') in p.parents: raise ValueError('Choose a dedicated map directory')
        key=self.identity(name)
        entry=self.config['canvases'].get(key,{})
        ide=payload.get('ide',entry.get('ide',self.ide or '')); compare=payload.get('compare_ref',entry.get('compare_ref',self.compare_ref or ''))
        if not isinstance(ide,str) or (ide and ide not in IDE_NAMES): raise ValueError('Unsupported IDE')
        if not isinstance(compare,str) or len(compare)>200 or compare.startswith('-') or any(ord(c)<32 for c in compare): raise ValueError('Invalid Git reference')
        candidate=None
        if source:
            s=Path(source).expanduser()
            if not s.is_absolute(): raise ValueError('Source must be an absolute path')
            s=s.resolve(strict=True)
            candidate=SourceConnector([str(s)],ide or None,compare or None,self.launcher if ide==self.ide else None)
            source=str(s)
        key=self.identity(name)
        new=copy.deepcopy(self.config); new['folder']=str(p); new['canvases'][key]={'source':source,'ide':ide,'compare_ref':compare}
        try: atomic_json(self.config_path,new)
        except BaseException:
            if candidate: candidate.close()
            raise
        old=self.connectors.pop(key,None)
        if old: old.close()
        if candidate: self.connectors[key]=candidate
        self.config=new
        return {'folder':str(self.folder()),'source':source,'canvases':self.list(),'ide':ide,'compare_ref':compare}

    def connector(self,name):
        key=self.identity(name)
        if key in self.connectors: return self.connectors[key]
        entry=self.config['canvases'].get(key)
        if entry is not None:
            if not entry.get('source'): return None
            ide=entry.get('ide',self.ide); compare=entry.get('compare_ref',self.compare_ref); c=SourceConnector([entry['source']],ide or None,compare or None,self.launcher if ide==self.ide else None); self.connectors[key]=c; return c
        return self.default_connector if name == self.default else None

    def save(self, payload, create=False):
        name=payload.get('id'); obj=payload.get('map')
        if not isinstance(name,str) or not NAME.fullmatch(name) or name in ('active',EMPTY): raise ValueError('Use canvas ID: letters, digits, _ or -')
        if create and obj is None:
            title=payload.get('title',name)
            obj={'schema_version':2,'title':title,'layers':[{'id':'main','title':'Main','color':'#4da8ff'}],'nodes':[],'links':[]}
        errors=validate(obj,strict=True)
        if errors: raise ValueError('Invalid map: '+'; '.join(errors[:8]))
        catalog=self.catalog()
        if create:
            if name in self.raw_catalog() or name==self.default: raise ValueError('Canvas ID already exists')
            path=self.folder()/(name+'.json')
            if path.exists() or path.is_symlink(): raise ValueError('Target already exists')
        else:
            path=catalog.get(name)
            if not path: raise ValueError('Canvas not found; import it first')
            old, rev=read_map(path)
            if payload.get('revision') != rev: raise ValueError('Canvas changed; reload before saving')
            # Keep compact backups out of the web root, never overwrite a revision.
            backup=self.history_root(name)/('workspace-'+rev)/'map.json'
            if not backup.exists(): atomic_json(backup,old)
        # Compile before publication; failure cannot replace an existing map.
        with tempfile.TemporaryDirectory(prefix='pm-validate-') as tmp: _compile_and_write(copy.deepcopy(obj),Path(tmp))
        if path.parent==self.builtin:
            self.publish_builtin(path,obj,create)
        elif create:
            # Exclusive publication: another process cannot be silently overwritten.
            raw=json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=1).encode('utf-8')
            if len(raw)>LIMIT: raise ValueError('Map exceeds 24 MiB')
            fd,temp=tempfile.mkstemp(prefix='.pm-',dir=path.parent)
            try:
                with os.fdopen(fd,'wb') as f: f.write(raw); f.flush(); os.fsync(f.fileno())
                os.link(temp,path)
            finally: os.unlink(temp)
        else: atomic_json(path,obj)
        return {'id':name,'revision':read_map(path)[1]}

    # AI: NATIVE_PUBLICATION — keep Astra's bundled native snapshots in sync.
    def publish_builtin(self,path,obj,create):
        name=path.stem
        native=self.builtin/name
        marker=self.builtin/'active.txt'
        active=self.root/'ui'/'data'
        update_active=marker.is_file() and not marker.is_symlink() and marker.read_text(encoding='utf-8').strip()==name
        if create and native.exists(): raise ValueError('Native canvas already exists')
        targets=[path,native]+([active] if update_active else [])
        if any(p.is_symlink() for p in targets): raise ValueError('Symlink target refused')
        with tempfile.TemporaryDirectory(prefix='.pm-publish-',dir=self.builtin) as temp:
            tmp=Path(temp)
            staged=tmp/'native'; _compile_and_write(copy.deepcopy(obj),staged)
            compact=tmp/'compact.json'; atomic_json(compact,obj)
            pairs=[(compact,path),(staged,native)]
            if update_active:
                fresh=tmp/'active'; shutil.copytree(staged,fresh); pairs.append((fresh,active))
            done=[]
            try:
                for i,(src,dst) in enumerate(pairs):
                    old=tmp/('old-'+str(i)); present=dst.exists()
                    if create and present: raise ValueError('Target already exists')
                    if present: os.replace(dst,old)
                    done.append((dst,old,present,False))
                    os.replace(src,dst)
                    done[-1]=(dst,old,present,True)
            except BaseException:
                for dst,old,present,published in reversed(done):
                    if published:
                        if dst.is_dir(): shutil.rmtree(dst)
                        else: dst.unlink()
                    if present: os.replace(old,dst)
                raise

    @staticmethod
    def pick_directory():
        # Fixed native picker. No untrusted arguments, no shell, no directory browsing API.
        code="import tkinter as tk; from tkinter import filedialog; r=tk.Tk(); r.withdraw(); r.attributes('-topmost',True); p=filedialog.askdirectory(mustexist=True,parent=r); print(p,flush=True); r.destroy()"
        try:
            proc=subprocess.run([sys.executable,'-c',code],capture_output=True,text=True,timeout=120,check=True)
        except (OSError,subprocess.SubprocessError) as exc:
            raise ValueError('Native folder picker unavailable. Enter the absolute path manually.') from exc
        return proc.stdout.strip()
