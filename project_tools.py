"""AI: GLOBAL_INDEX / CONTEXT_HEALTH / BACKLINKS / GIT_CHANGE_PREVIEW.
Bounded read-only analysis of explicitly available compact maps. No source execution.
"""
from pathlib import Path
from canvas_workspace import read_map
from engineering import validate

MAX_MAPS=100
MAX_NODES=100_000

def walk(map_data):
    def visit(nodes, scope):
        for n in nodes:
            yield scope,n
            yield from visit(n.get('children',[]), scope+'/'+n['id'])
    yield from visit(map_data.get('nodes',[]),'nodes')
    yield from visit((map_data.get('flow') or {}).get('nodes',[]),'flow')

def analyze(catalog, query='', file='', limit=200):
    if not isinstance(query,str) or not isinstance(file,str) or len(query)>512 or len(file)>4096: raise ValueError('Invalid search')
    result={'canvases':[], 'matches':[], 'links':[], 'issues':[], 'truncated':False}
    count=0; query=query.casefold(); valid={}; pending=[]
    for i,(name,path) in enumerate(catalog.items()):
        if i>=MAX_MAPS: result['truncated']=True;break
        try:
            m,rev=read_map(Path(path)); errors=validate(m,strict=True)
            if errors: raise ValueError(errors[0])
        except (ValueError,OSError,RecursionError) as e:
            result['issues'].append({'canvas':name,'problem':str(e)});continue
        ids=set(); result['canvases'].append({'id':name,'title':m['title'],'revision':rev});valid[name]=ids
        def links(ls, source=None,scope=None):
            for l in ls:
                pending.append({'from':name,'node':source,'scope':scope,'to':l['canvas'],'target_node':l.get('node'),'target_scope':l.get('scope'),'label':l['label']})
        links(m.get('canvas_links',[]))
        for scope,n in walk(m):
            count+=1
            if count>MAX_NODES:result['truncated']=True;break
            ids.add((scope,n['id']))
            paths=[f['p'] for f in n.get('files',[])]
            if file and file not in paths: pass
            elif file or query:
                hay=' '.join([n['id'],n['t'],n.get('what',''),n.get('sub',''),n.get('kind',''),n.get('status',''),*n.get('how',[]),*paths,*[d['text'] for d in n.get('details',[])]]).casefold()
                if (not query or query in hay):
                    if len(result['matches'])<limit:result['matches'].append({'canvas':name,'scope':scope,'id':n['id'],'title':n['t'],'status':n.get('status',''),'files':paths[:20]})
                    else: result['truncated']=True
            links(n.get('canvas_links',[]),n['id'],scope)
        if count>MAX_NODES:break
    for l in pending[:10000]:
        result['links'].append(l)
        if l['to'] not in catalog:result['issues'].append({'canvas':l['from'],'node':l['node'],'problem':'Missing or archived canvas: '+l['to']})
        elif l['target_node'] and l['to'] in valid and not result['truncated']:
            matches=[x for x in valid[l['to']] if x[1]==l['target_node'] and (not l['target_scope'] or x[0]==l['target_scope'])]
            if len(matches)!=1:result['issues'].append({'canvas':l['from'],'node':l['node'],'problem':'Missing or ambiguous target node: '+l['target_node']})
    if len(pending)>10000: result['truncated']=True
    result['issues']=result['issues'][:500]
    result['nodes_scanned']=min(count,MAX_NODES)
    return result

def change_preview(map_data, status):
    """File-level Git changes mapped to nodes; no inferred runtime impact."""
    paths={c['path'] for c in status.get('changes',[])}
    for s in status.get('sources',[]): paths.update((s.get('git') or {}).get('branch_files',[]))
    affected=[]; mapped=set()
    for scope,n in walk(map_data):
        hit=paths.intersection(f['p'] for f in n.get('files',[]))
        if hit:
            mapped.update(hit);affected.append({'scope':scope,'id':n['id'],'title':n['t'],'paths':sorted(hit)})
    return {'affected':affected[:1000],'total':len(affected),'unmapped':sorted(paths-mapped),'sources':status.get('sources',[])}
