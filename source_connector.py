"""Source Connector: explicitly attached local snapshots, no project execution.

# AI: SOURCE_INDEX / ARCHIVE_SAFETY / GIT_METADATA / IDE_LAUNCH / SCANNER
"""
import ast
import hashlib
import os
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

MAX_FILES = 30000
MAX_BYTES = 512 * 1024 * 1024
MAX_PREVIEW = 256 * 1024
SKIP = {'.git', 'node_modules', '.venv', 'venv', '__pycache__', 'vendor', '.ssh', '.aws', '.gnupg', '.kube', '.terraform'}
IDE_NAMES = {'code': 'code', 'cursor': 'cursor', 'idea': 'idea', 'pycharm': 'pycharm', 'webstorm': 'webstorm', 'phpstorm': 'phpstorm'}

# AI: PATH_VALIDATION — do not weaken the containment and secret-name checks.
def relative_path(value):
    if not isinstance(value, str) or not value or len(value) > 1024 or any(ord(c)<32 for c in value) or any(c in value for c in '\\:<>|?*"'):
        raise ValueError('Invalid relative path')
    parts = value.split('/')
    if any(p in ('', '.', '..') for p in parts) or any(p.endswith((' ', '.')) or re.fullmatch(r'(?i:con|prn|aux|nul|com[1-9]|lpt[1-9])',p.split('.')[0]) for p in parts):
        raise ValueError('Invalid relative path')
    return PurePosixPath(value)


def excluded(path):
    for part in path.parts:
        n = part.lower()
        if n in SKIP or n.startswith('.env') or n in {'id_rsa','id_ed25519','id_ecdsa','id_dsa','credentials','credentials.json','.npmrc','.netrc','secrets','secret','kubeconfig'} or n.endswith(('.pem','.key','.pfx','.p12','.jks','.kdbx')) or re.search(r'(^|[._-])(secret|secrets|credentials|private[_-]?key)([._-]|$)',n):
            return True
    return False


def digest(file):
    h=hashlib.sha256()
    total=0
    with file.open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            total+=len(chunk)
            if total>MAX_BYTES: raise ValueError('File exceeds size limit')
            h.update(chunk)
    return h.hexdigest()


# AI: ARCHIVE_SAFETY — temporary extraction, no traversal, no links, bounded expansion.
def extract_zip(source, target):
    with zipfile.ZipFile(source) as z:
        infos=z.infolist()
        if len(infos)>MAX_FILES or sum(i.file_size for i in infos)>MAX_BYTES:
            raise ValueError('Archive exceeds limits')
        seen=set()
        for i in infos:
            p=relative_path(i.filename.rstrip('/'))
            mode=(i.external_attr >> 16) & 0xffff
            if stat.S_IFMT(mode) not in (0,stat.S_IFREG,stat.S_IFDIR): raise ValueError('Archive contains links or special files')
            key=str(p).casefold()
            if key in seen: raise ValueError('Duplicate archive entry')
            seen.add(key)
            if excluded(p): continue
            out=target.joinpath(*p.parts)
            if i.is_dir(): out.mkdir(parents=True,exist_ok=True); continue
            out.parent.mkdir(parents=True,exist_ok=True)
            with z.open(i) as f, out.open('xb') as dst: shutil.copyfileobj(f,dst)
    entries=list(target.iterdir())
    # Windows temporary directories can use short (8.3) paths; match safe_file's resolved paths.
    return (entries[0] if len(entries)==1 and entries[0].is_dir() else target).resolve(strict=True)


# AI: SOURCE_INDEX — only exact relative-path matching; duplicate names never guessed.
class SourceConnector:
    def __init__(self, sources=(), ide=None, compare_ref=None, ide_executable=None):
        self.temp=tempfile.TemporaryDirectory(prefix='project-map-source-')
        self.roots=[]; self.files={}; self.baseline={}; self.ide=ide; self.compare_ref=compare_ref; self.ide_executable=ide_executable
        try:
            for i,source in enumerate(sources):
                p=Path(source).expanduser().resolve(strict=True)
                archive=p.is_file() and p.suffix.lower()=='.zip'
                if archive:
                    dest=Path(self.temp.name)/str(i); dest.mkdir(); root=extract_zip(p,dest)
                elif p.is_dir(): root=p
                else: raise ValueError('Attach a directory or ZIP')
                self.roots.append({'id':str(i),'name':p.name,'root':root,'archive':archive})
            self.scan(); self.baseline={k:v['sha256'] for k,v in self.files.items()}
        except BaseException:
            self.close(); raise

    def close(self): self.temp.cleanup()

    def safe_file(self, root, path):
        p=relative_path(path)
        if excluded(p): raise ValueError('Path excluded by source policy')
        candidate=root
        for segment in p.parts:
            candidate=candidate/segment
            if candidate.is_symlink() or (hasattr(candidate,'is_junction') and candidate.is_junction()): raise ValueError('Links are not followed')
        resolved=candidate.resolve(strict=True)
        if not resolved.is_relative_to(root) or not resolved.is_file(): raise ValueError('File outside source root or not a regular file')
        return resolved

    def scan(self):
        found={}; total=0
        for r in self.roots:
            root=r['root']
            for base,dirs,files in os.walk(root,followlinks=False):
                dirs[:]=sorted(d for d in dirs if not excluded(Path(base,d).relative_to(root)) and not Path(base,d).is_symlink() and not (hasattr(Path(base,d),'is_junction') and Path(base,d).is_junction()))
                for name in sorted(files):
                    rel=Path(base,name).relative_to(root).as_posix()
                    try: f=self.safe_file(root,rel); size=f.stat().st_size
                    except (ValueError,OSError): continue
                    total+=size
                    if len(found)>=MAX_FILES or total>MAX_BYTES: raise ValueError('Source exceeds index limits; attach a smaller root')
                    found[(r['id'],rel)]={'source':r['id'],'path':rel,'size':size,'sha256':digest(f)}
        self.files=found
        self.by_path={}
        for k,v in found.items(): self.by_path.setdefault(k[1],[]).append((k,v))
        return self.status()

    def lookup(self,path):
        relative_path(path)
        return [dict(v,status=self.state(k,v)) for k,v in self.by_path.get(path,[])]

    def state(self,key,v):
        old=self.baseline.get(key)
        return 'new' if old is None else 'changed' if old!=v['sha256'] else 'unchanged'

    # AI: GIT_METADATA — read only; no checkout, merge, hooks or remote fetch.
    def git(self,r):
        if r['archive'] or not shutil.which('git'): return None
        def run(*args):
            result=subprocess.run(['git','-C',str(r['root']),*args],capture_output=True,timeout=10,check=True,env={**{k:v for k,v in os.environ.items() if not k.startswith('GIT_')},'GIT_OPTIONAL_LOCKS':'0','GIT_TERMINAL_PROMPT':'0'})
            return result.stdout.decode('utf-8','replace').strip()
        try:
            if Path(run('rev-parse','--show-toplevel')).resolve()!=r['root']: return None
            out={'branch':run('rev-parse','--abbrev-ref','HEAD'),'commit':run('rev-parse','HEAD')}
            if self.compare_ref:
                try:
                    base=run('rev-parse','--verify','--end-of-options',self.compare_ref+'^{commit}')
                    out['compare_ref']=self.compare_ref; out['compare_commit']=base; out['merge_base']=run('merge-base',base,'HEAD')
                    raw=run('diff','--no-ext-diff','--no-textconv','--name-only','-z',base+'...HEAD','--')
                    out['branch_files']=[p for p in raw.split('\0') if p and not excluded(PurePosixPath(p))][:MAX_FILES]
                except subprocess.SubprocessError: out['compare_error']='Ref unavailable or no merge base; no comparison performed'
            return out
        except (OSError,ValueError,subprocess.SubprocessError): return None

    def status(self):
        missing=self.baseline.keys()-self.files.keys(); by_digest={}
        for k in missing: by_digest.setdefault((k[0],self.baseline[k]),[]).append(k[1])
        changes=[]
        for k,v in self.files.items():
            state=self.state(k,v)
            if state!='unchanged':
                change=dict(v,status=state)
                candidates=by_digest.get((k[0],v['sha256']),[]) if state=='new' else []
                if candidates: change['possible_previous_paths']=sorted(candidates)
                changes.append(change)
        changes.extend({'source':k[0],'path':k[1],'status':'missing'} for k in sorted(missing))
        return {'sources':[{'id':r['id'],'name':r['name'],'archive':r['archive'],'git':self.git(r)} for r in self.roots], 'files':len(self.files),'ide':self.ide,'changes':changes}

    def resolve(self,source,path):
        if (source,path) not in self.files: raise ValueError('File not in source index; rescan first')
        return self.safe_file(next(r['root'] for r in self.roots if r['id']==source),path)

    def preview(self,source,path):
        f=self.resolve(source,path)
        with f.open('rb') as stream: raw=stream.read(MAX_PREVIEW+1)
        if b'\x00' in raw: raise ValueError('Binary file; preview unavailable')
        try: content=raw[:MAX_PREVIEW].decode('utf-8')
        except UnicodeDecodeError: raise ValueError('Only UTF-8 text preview supported')
        return {'path':path,'text':content.replace('\r\n','\n'),'truncated':len(raw)>MAX_PREVIEW,'absolute_path':str(f)}

    # AI: IDE_LAUNCH — explicit CLI opt-in and explicit button click; argv only, no shell.
    def open_ide(self,source,path,line=1):
        if self.ide not in IDE_NAMES: raise ValueError('IDE launch is disabled; choose an IDE in project settings or use --ide')
        executable=self.ide_executable or shutil.which(IDE_NAMES[self.ide])
        if os.name=='nt' and not self.ide_executable:
            native={'code':'Code.exe','cursor':'Cursor.exe','idea':'idea64.exe','pycharm':'pycharm64.exe','webstorm':'webstorm64.exe','phpstorm':'phpstorm64.exe'}[self.ide]
            candidates=[shutil.which(native)]
            if executable:
                base=Path(executable).parent
                candidates.extend([str(base/native),str(base.parent/native)])
            executable=next((x for x in candidates if x and Path(x).is_file() and Path(x).suffix.lower()=='.exe'),None)
        if not executable or Path(executable).suffix.lower() in ('.cmd','.bat','.ps1'): raise ValueError('Native IDE launcher not found on PATH; install or configure the IDE launcher (optional CLI --ide-executable)')
        if type(line) is not int or not 1<=line<=10000000: raise ValueError('Invalid line')
        f=self.resolve(source,path)
        args=[executable,'--goto',f'{f}:{line}'] if self.ide in ('code','cursor') else [executable,'--line',str(line),str(f)]
        subprocess.Popen(args,shell=False,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        return {'requested':True}

    # AI: STATIC_SYMBOL_SCAN — Python AST and Docker directives are lexical evidence, not execution.
    def symbols(self,source,path):
        if not (path.endswith('.py') or PurePosixPath(path).name.startswith('Dockerfile')): return []
        try:
            preview=self.preview(source,path)
            if preview['truncated']: return []
            text=preview['text']
            if path.endswith('.py'):
                tree=ast.parse(text); result=[]
                for n in ast.walk(tree):
                    if isinstance(n,(ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)):
                        result.append({'t':f'{type(n).__name__} {n.name}', 'text':f'Python syntax declaration at line {n.lineno}; runtime behavior not inferred.'})
                    elif isinstance(n,(ast.Import,ast.ImportFrom)):
                        result.append({'t':f'Import at line {n.lineno}', 'text':'Syntax references '+', '.join(x.name for x in n.names)+'; module resolution not verified.'})
                    if len(result)>=80: break
                return result
            return [{'t':m.group(1).upper(),'text':f'Dockerfile directive at line {i}; arguments and runtime effects not inferred.'} for i,line in enumerate(text.splitlines(),1) if (m:=re.match(r'^\s*(FROM|RUN|COPY|ADD|ENV|ARG|WORKDIR|USER|EXPOSE|ENTRYPOINT|CMD|LABEL|HEALTHCHECK|SHELL|VOLUME|STOPSIGNAL|ONBUILD)\s',line,re.I))][:80]
        except (ValueError,OSError,SyntaxError,RecursionError): return []

    # AI: SCANNER — structural draft only; never invent code dependencies.
    def draft(self):
        layers=[]; nodes=[]
        for r in self.roots:
            lid='source-'+r['id']; layers.append({'id':lid,'title':r['name']})
            groups={}
            for (sid,path),v in self.files.items():
                if sid!=r['id']: continue
                folder=path.split('/')[0] if '/' in path else '(root)'
                groups.setdefault(folder,[]).append({'id':'file-'+hashlib.sha256(path.encode()).hexdigest()[:24]+'-'+sid,'t':path,'what':'Indexed source file. Its behavior has not been analyzed.','how':['Inspect the file and verify its relationships before describing behavior.'],'files':[{'p':path,'d':'Exact relative source path'}],'status':'Unanalyzed',**({'details':symbols} if (symbols:=self.symbols(sid,path)) else {})})
            for i,(folder,children) in enumerate(sorted(groups.items())):
                nodes.append({'id':lid+'-group-'+str(i),'layer':lid,'t':folder,'what':'Structural file group, not a runtime component.','how':['Contains indexed files grouped by first path segment.'],'children':children})
        if not nodes: raise ValueError('No indexed files')
        return {'schema_version':2,'title':'Source inventory draft','layers':layers,'nodes':nodes,'links':[]}
