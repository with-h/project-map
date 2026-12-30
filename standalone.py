#!/usr/bin/env python3
"""Local, read-only Project Map viewer. No Astra SDK required."""
import argparse
import json
import re
import secrets
import threading
import hmac
import zipfile
import tempfile
from map_compiler import _compile_and_write
from source_connector import SourceConnector, IDE_NAMES
from engineering import loads, validate
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit, parse_qs
from canvas_workspace import CanvasWorkspace, read_map
from project_tools import analyze, change_preview
from runtime_storage import ensure_workspace

ROOT = Path(__file__).resolve().parent
UI = ROOT / 'ui'
MAPS = UI / 'maps'
NAME = re.compile(r'[A-Za-z0-9_-]+\Z')
DATA_FILE = re.compile(r'(?:layers|overview|flow|drills-flow|fileindex|start|nodes-[A-Za-z0-9_-]+|files-[A-Za-z0-9_-]+)\.json\Z')
BRIDGE = '<script src="http://astra-plugin.localhost/bridge/astra-bridge.js"></script>'


def saved_maps():
    return sorted(p.name for p in MAPS.iterdir() if NAME.fullmatch(p.name) and p.is_dir() and (p / 'layers.json').is_file()) if MAPS.is_dir() else []


def active_name():
    path = MAPS / 'active.txt'
    return path.read_text(encoding='utf-8').strip() if path.is_file() else 'active'


def choose_map(name=None):
    if name is None:
        return active_name(), UI / 'data'
    if name not in saved_maps():
        raise ValueError(f'Unknown saved map: {name}')
    return name, MAPS / name


# AI: LOCAL_API — loopback only; authenticated connector operations.
def handler_for(name, data, connector=None, compact_path=None, workspace_manager=None):
    default_connector=connector
    token = secrets.token_urlsafe(32)
    lock = threading.RLock()
    compact = compact_path or (MAPS / (name + '.json') if NAME.fullmatch(name) else None)

    def location(name=name,data=data,compact_path=compact_path):
        saved = MAPS / name if NAME.fullmatch(name) else None
        compact = MAPS / (name + '.json') if saved else None
        return {'plugin_root': str(ROOT), 'ui_dir': str(UI), 'active_data': str(data),
                'maps_dir': str(workspace_manager.folder() if workspace_manager else MAPS), 'active_name': name,
                'active_saved_dir': str(saved) if saved and saved.is_dir() and (not compact_path or compact_path.parent==MAPS) else (str(compact_path.parent) if compact_path else None),
                'active_json': str(compact_path or compact) if (compact_path or compact) and (compact_path or compact).is_file() else None,
                'maps': [x['id'] for x in workspace_manager.list()] if workspace_manager else saved_maps()}

    def context(selected=None):
        if workspace_manager: return workspace_manager.context(selected)
        if selected and selected!=name: raise ValueError('Unknown canvas')
        return name,data,compact

    # AI: SHARED_WORKSPACE_DISPATCH — identical allowlisted operations for Astra and HTTP.
    def dispatch(route, payload, selected=None):
        if not isinstance(route,str) or not re.fullmatch(r'[a-z-]+(?:/[a-z-]+)*',route): raise ValueError('Invalid route')
        if not isinstance(payload,dict): raise ValueError('Expected object')
        if len(json.dumps(payload,ensure_ascii=False,allow_nan=False).encode())>24*1024*1024: raise ValueError('Payload too large')
        path='/api/'+route
        if path in ('/api/ai/send', '/api/ai/status'):
            return {'ok':False,'error':'Отправка в чат доступна только внутри Astra'}
        with lock:
            if workspace_manager and path=="/api/welcome/claim": return {"ok":True,"result":workspace_manager.claim_welcome(payload.get("seen") is True)}
            if workspace_manager and path=="/api/native/location":
                n,d,c=context(selected); return {"ok":True,"result":location(n,d,c)}
            if workspace_manager and path=="/api/native/data":
                n,d,c=context(selected); f=payload.get("file", "")
                if not isinstance(f,str) or not DATA_FILE.fullmatch(f): raise ValueError("Invalid map data file")
                file=d/f
                if not file.is_file() or file.resolve().parent!=d.resolve(): raise ValueError("Map data unavailable")
                return {"ok":True,"result":loads(file.read_text(encoding="utf-8"))}
            if workspace_manager and path=='/api/canvases/pick-directory': return ({'ok':True,'result':workspace_manager.pick_directory()})
            if workspace_manager and path=='/api/explorer/index': return ({'ok':True,'result':analyze(workspace_manager.catalog(),payload.get('query',''),payload.get('file',''))})
            if workspace_manager and path=='/api/canvases/list': return ({'ok':True,'result':workspace_manager.list()})
            if workspace_manager and path=='/api/canvases/create': return ({'ok':True,'result':workspace_manager.save(payload,create=True)})
            if workspace_manager and path=='/api/canvases/save': return ({'ok':True,'result':workspace_manager.save(payload)})
            if workspace_manager and path=='/api/canvases/archive': return ({'ok':True,'result':workspace_manager.archive(payload)})
            if workspace_manager and path=='/api/canvases/clear-all': return ({'ok':True,'result':workspace_manager.archive(payload,all_maps=True)})
            if workspace_manager and path=='/api/canvases/trash': return ({'ok':True,'result':workspace_manager.trash_list()})
            if workspace_manager and path=='/api/canvases/restore': return ({'ok':True,'result':workspace_manager.restore(payload)})
            if workspace_manager and path=='/api/canvases/read' and 'id' in payload:
                if not isinstance(payload['id'],str): raise ValueError('Invalid canvas ID')
                _,_,file=workspace_manager.context(payload['id'])
                if not file: raise ValueError('Compact map not available')
                obj,rev=read_map(file); return ({'ok':True,'result':{'map':obj,'revision':rev}})
            if workspace_manager and path=='/api/validate':
                errors=validate(payload.get('map'),strict=True)
                return ({'ok':True,'result':{'ok':not errors,'errors':errors[:100],'total':len(errors)}})
            name,data,compact=context(selected)
            if workspace_manager and path=='/api/canvases/settings': return ({'ok':True,'result':workspace_manager.settings(name)})
            if workspace_manager and path=='/api/canvases/settings/save': return ({'ok':True,'result':workspace_manager.update(name,payload)})
            if workspace_manager and path=='/api/canvases/read':
                if not compact: raise ValueError('Compact map not available')
                obj,rev=read_map(compact); return ({'ok':True,'result':{'map':obj,'revision':rev}})
            connector=workspace_manager.connector(name) if workspace_manager and path.startswith('/api/source/') else default_connector
            if path=='/api/explorer/changes':
                if not compact: raise ValueError('Compact map not available')
                c=workspace_manager.connector(name) if workspace_manager else default_connector
                if not c: raise ValueError('No attached source')
                c.scan(); result=change_preview(read_map(compact)[0],c.status())
            elif path=='/api/map':
                if not compact or not compact.is_file(): raise ValueError('Compact map not available')
                result=loads(compact.read_text(encoding='utf-8'))
            elif path=='/api/history':
                folder=workspace_manager.history_root(name) if workspace_manager else ROOT/'backups'/name if NAME.fullmatch(name) and compact_path is None else None
                result=sorted((p.name for p in folder.iterdir() if re.fullmatch(r'(?:\d{8}T\d{6}-[a-f0-9]{8}|workspace-[a-f0-9]{64})',p.name) and not p.is_symlink() and (p/'map.json').is_file() and not (p/'map.json').is_symlink()),reverse=True) if folder and folder.is_dir() and not folder.is_symlink() else []
            elif path=='/api/history/export':
                revision=payload.get('revision','')
                if (compact_path and not workspace_manager) or not NAME.fullmatch(name) or not re.fullmatch(r'(?:\d{8}T\d{6}-[a-f0-9]{8}|workspace-[a-f0-9]{64})',revision): raise ValueError('Invalid revision')
                folder=workspace_manager.history_root(name) if workspace_manager else ROOT/'backups'/name
                file=folder/revision/'map.json'
                if folder.is_symlink() or file.parent.is_symlink() or file.is_symlink() or not file.is_file() or file.resolve()!=file.absolute() or file.stat().st_size>24*1024*1024: raise ValueError('Revision unavailable')
                result=loads(file.read_text(encoding='utf-8'))
            elif path=='/api/validate':
                errors=validate(payload.get('map'),strict=True)
                result={'ok':not errors,'errors':errors[:100],'total':len(errors)}
            elif path=='/api/source/status': result=connector.status() if connector else {'sources':[],'files':0,'changes':[],'ide':None}
            elif not connector: raise ValueError('No attached source; select a project folder in settings')
            elif path=='/api/source/reconcile':
                paths=payload.get('paths')
                if not isinstance(paths,list) or len(paths)>30000: raise ValueError('Invalid paths')
                results=[]
                for ref in paths:
                    try: matches=connector.lookup(ref)
                    except ValueError: matches=[]
                    results.append({'path':ref,'status':'ambiguous' if len(matches)>1 else 'matched' if matches else 'missing_or_excluded','matches':matches})
                referenced={x['path'] for x in results if isinstance(x['path'],str)}
                result={'references':results,'unmapped':[dict(v) for k,v in connector.files.items() if k[1] not in referenced]}
            elif path=='/api/source/index': result=[dict(v,status=connector.state(k,v)) for k,v in connector.files.items()]
            elif path=='/api/source/lookup': result=connector.lookup(payload.get('path'))
            elif path=='/api/source/preview': result=connector.preview(payload.get('source'),payload.get('path'))
            elif path=='/api/source/open': result=connector.open_ide(payload.get('source'),payload.get('path'),payload.get('line',1))
            elif path=='/api/source/rescan': result=connector.scan()
            elif path=='/api/source/draft':
                result=connector.draft()
                errors=validate(result,strict=True)
                if errors: raise ValueError('Invalid scanner draft: '+errors[0])
            else: raise ValueError("Unknown workspace operation")
        return ({'ok':True,'result':result})

    class Handler(BaseHTTPRequestHandler):
        def trusted_host(self):
            return self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'

        def authorized(self):
            origin = self.headers.get('Origin')
            return self.trusted_host() and (origin is None or origin == f'http://127.0.0.1:{self.server.server_port}') and hmac.compare_digest(self.headers.get('X-PM-Token','').encode(),token.encode())

        def json_response(self, value):
            return self.respond(json.dumps(value,ensure_ascii=False,allow_nan=False).encode(), 'application/json; charset=utf-8')

        def canvas_context(self):
            selected=parse_qs(urlsplit(self.path).query).get('canvas',[None])[0]
            if workspace_manager: return workspace_manager.context(selected)
            if selected and selected!=name: raise ValueError('Unknown canvas')
            return name,data,compact

        def do_GET(self):
            if not self.trusted_host(): return self.send_error(403)
            path = unquote(urlsplit(self.path).path)
            if path in ('/', '/map.html'):
                body = (UI / 'map.html').read_text(encoding='utf-8').replace(BRIDGE, '')
                body = body.replace('</head>', '<script>window.PM_LOCAL_TOKEN='+json.dumps(token)+'</script></head>')
                return self.respond(body.encode(), 'text/html; charset=utf-8')
            if path in ('/workspace.js','/canvases.js','/explorer.js','/layout-ui.js'):
                return self.respond((UI/path[1:]).read_bytes(), 'text/javascript; charset=utf-8')
            if path in ('/canvases.css','/explorer.css','/themes.css','/dock.css'): return self.respond((UI/path[1:]).read_bytes(),'text/css; charset=utf-8')
            if path=='/plugin-location.json' or path.startswith('/data/'):
                try:
                    with lock:
                        selected, selected_data, selected_compact=self.canvas_context()
                        if path=='/plugin-location.json':
                            return self.respond(json.dumps(location(selected,selected_data,selected_compact),ensure_ascii=False).encode(),'application/json; charset=utf-8')
                        if DATA_FILE.fullmatch(path[6:]):
                            file=selected_data/path[6:]
                            if file.is_file() and file.resolve().parent==selected_data.resolve(): return self.respond(file.read_bytes(),'application/json; charset=utf-8')
                except (ValueError,OSError,RecursionError): return self.send_error(404)
            self.send_error(404)

        # AI: CONNECTOR_ROUTES / DRAFT_VALIDATION — no arbitrary path attachment or command API.
        def do_POST(self):
            if not self.authorized(): return self.send_error(403)
            if self.headers.get('Content-Type','').split(';')[0] != 'application/json': return self.send_error(415)
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=24*1024*1024: return self.send_error(413)
                payload=loads(self.rfile.read(size).decode('utf-8'))
                if not isinstance(payload,dict): raise ValueError('Expected object')
                path=urlsplit(self.path).path
                result=dispatch(path.removeprefix('/api/'),payload,parse_qs(urlsplit(self.path).query).get('canvas',[None])[0])
                return self.json_response(result)
            except (ValueError,OSError,TypeError,KeyError,RecursionError,RuntimeError) as exc:
                return self.json_response({'ok':False,'error':str(exc)})

        def respond(self, body, content_type):
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Frame-Options','DENY')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(body)

    Handler.dispatch = staticmethod(dispatch)
    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--list', action='store_true', help='list saved maps and exit')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--map', metavar='NAME', help='view a saved map without changing the active map')
    mode.add_argument('--map-file', metavar='JSON', help='strictly validate and view an external compact map without installing it')
    parser.add_argument('--port', type=int, default=8000, help='local HTTP port (default: 8000)')
    parser.add_argument('--validate', metavar='JSON', help='validate a compact JSON file and exit (strict by default)')
    parser.add_argument('--legacy', action='store_true', help='allow old schema when validating')
    parser.add_argument('--source', action='append', default=[], metavar='PATH', help='attach a local directory or ZIP (repeatable)')
    parser.add_argument('--ide', choices=IDE_NAMES, help='opt in to IDE launch on explicit click')
    parser.add_argument('--ide-executable', metavar='PATH', help='explicit trusted native launcher path; requires --ide')
    parser.add_argument('--compare-ref', help='compare current Git HEAD with merge base of a local ref; no fetch')
    args = parser.parse_args()
    if args.validate:
        try:
            data = loads(Path(args.validate).read_text(encoding='utf-8'))
            errors = validate(data, strict=not args.legacy)
        except (OSError, ValueError, RecursionError) as exc:
            parser.exit(1, str(exc)+'\n')
        if errors:
            print('\n'.join(errors[:100])); parser.exit(1, f'{len(errors)} validation errors\n')
        print('OK: map validation passed'); return
    try:
        ensure_workspace(ROOT)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    if args.list:
        print('Active:', active_name())
        for name in saved_maps():
            print(' -', name)
        return
    connector = None
    workspace = None
    manager = None
    compact_path = None
    try:
        if args.ide_executable:
            launcher=Path(args.ide_executable).expanduser().resolve(strict=True)
            if not args.ide or not launcher.is_file() or launcher.suffix.lower() in ('.cmd','.bat','.ps1'): raise ValueError('Use --ide with a trusted native launcher, not a command script')
        else: launcher=None
        if args.map_file:
            compact_path=Path(args.map_file).resolve(strict=True)
            if compact_path.stat().st_size>24*1024*1024: raise ValueError('Map exceeds 24 MiB')
            content=loads(compact_path.read_text(encoding='utf-8'))
            errors=validate(content,strict=True)
            if errors: raise ValueError('Invalid map: '+errors[0])
            workspace=tempfile.TemporaryDirectory(prefix='pm-map-')
            name='external-'+re.sub(r'[^A-Za-z0-9_-]','-',compact_path.stem)[:100]; data=Path(workspace.name)/'data'
            _compile_and_write(content,data)
            compact_path=Path(workspace.name)/'map.json'
            compact_path.write_text(json.dumps(content,ensure_ascii=False,allow_nan=False),encoding='utf-8')
        else: name, data = choose_map(args.map)
        if not (data / 'layers.json').is_file():
            raise ValueError(f'No native map in {data}')
        if not 1 <= args.port <= 65535:
            raise ValueError('Port must be 1–65535')
        connector = SourceConnector(args.source, args.ide, args.compare_ref, str(launcher) if launcher else None) if args.source else None
        manager=CanvasWorkspace(ROOT,MAPS,name,data,compact_path or (MAPS/(name+'.json') if (MAPS/(name+'.json')).is_file() else None),connector,args.ide,args.compare_ref,str(launcher) if launcher else None)
        server = ThreadingHTTPServer(('127.0.0.1', args.port), handler_for(name, data, connector, compact_path,manager))
    except (ValueError, OSError, zipfile.BadZipFile, RuntimeError, RecursionError) as exc:
        if manager: manager.close()
        if connector: connector.close()
        if workspace: workspace.cleanup()
        parser.error(str(exc))
    with server:
        print(f'Map: {name}\nOpen: http://127.0.0.1:{args.port}/map.html\nStop: Ctrl+C', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            if manager: manager.close()
            if connector: connector.close()
            if workspace: workspace.cleanup()


if __name__ == '__main__':
    main()
