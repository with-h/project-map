"""Dependency-free compact map validation. v1 compatibility; v2 semantic contract."""
import json
import math
import re

KINDS = ('network','data','configuration','secret','storage','deployment','monitoring','security','dependency','sequence','feedback','unknown')
ID = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.:-]{0,255}\Z')
LAYER_ID = re.compile(r'[A-Za-z0-9_-]{1,128}\Z')
COLOR = re.compile(r'#[0-9a-fA-F]{6}\Z')


# AI: JSON_PARSER — reject duplicate keys and non-finite numeric values.
def loads(raw):
    def pairs(items):
        out = {}
        for k,v in items:
            if k in out: raise ValueError('duplicate JSON key: '+k)
            out[k] = v
        return out
    def bad(v): raise ValueError('non-finite JSON value: '+v)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


# AI: SCHEMA_VALIDATION — nested graph and referential integrity.
def validate(data, strict=False):
    errors=[]
    def err(p,m): errors.append(f'{p}: {m}')
    def text(v): return isinstance(v,str) and bool(v.strip())
    def string(v): return isinstance(v,str)
    def number(v): return type(v) in (int,float) and abs(v)<=1e7 and math.isfinite(v)
    def array(v,p):
        if not isinstance(v,list): err(p,'ожидается массив'); return []
        return v
    def obj(v,p,allowed):
        if not isinstance(v,dict): err(p,'ожидается объект'); return False
        if strict:
            for k in v.keys()-set(allowed.split()): err(p+'.'+str(k),'неизвестное поле')
        return True
    def required(v,k,p,check=text):
        if not check(v.get(k)): err(p+'.'+k,'недопустимое или отсутствующее значение')
    def optional(v,keys,p,check=string):
        for k in keys.split():
            if k in v and not check(v[k]): err(p+'.'+k,'недопустимое значение')
    def strings(v,p,nonempty=False):
        if not isinstance(v,list) or (nonempty and not v) or not all(text(x) for x in v): err(p,'ожидается список непустых строк')
    def common(v,p):
        optional(v,'status source',p)
        optional(v,'x y',p,number)
        optional(v,'color',p,lambda x: string(x) and bool(COLOR.fullmatch(x)))
        if 'details' in v:
            for i,d in enumerate(array(v['details'],p+'.details')):
                q=f'{p}.details[{i}]'
                if obj(d,q,'t text'):
                    required(d,'t',q); required(d,'text',q)
    if not isinstance(data,dict): return ['$: ожидается объект']
    strict = strict or data.get('schema_version') == 2
    obj(data,'$','schema_version title intro layers nodes links layer_links flow start canvas_links relation_types')
    kinds=set(KINDS)
    custom=data.get('relation_types',{})
    if not isinstance(custom,dict): err('$.relation_types','ожидается объект')
    else:
        for k,v in custom.items():
            q='$.relation_types.'+str(k)
            if not isinstance(k,str) or not re.fullmatch(r'custom_[a-z0-9_]{1,48}',k): err(q,'недопустимый тип'); continue
            if obj(v,q,'label dark light dash'):
                required(v,'label',q); required(v,'dark',q,lambda x: string(x) and bool(COLOR.fullmatch(x))); required(v,'light',q,lambda x: string(x) and bool(COLOR.fullmatch(x)))
                optional(v,'dash',q,lambda x:string(x) and (x=='none' or bool(re.fullmatch(r'[1-9][0-9]?( [1-9][0-9]?){0,7}',x))))
                kinds.add(k)
    def canvas_links(v,p):
        for i,item in enumerate(array(v,p)):
            q=f'{p}[{i}]'
            if obj(item,q,'canvas label node scope'):
                required(item,'canvas',q,lambda x:string(x) and bool(LAYER_ID.fullmatch(x))); required(item,'label',q)
                optional(item,'node',q,lambda x:string(x) and not x.startswith('__') and bool(ID.fullmatch(x)))
                optional(item,'scope',q,lambda x:string(x) and len(x)<=4096 and bool(re.fullmatch(r'(?:nodes|flow)(?:/[A-Za-z0-9_][A-Za-z0-9_.:-]{0,255})*',x)))
                if 'scope' in item and 'node' not in item: err(q+'.scope','scope requires node')
    canvas_links(data.get('canvas_links',[]),'$.canvas_links')
    if 'schema_version' in data and (type(data['schema_version']) is not int or data['schema_version'] not in (1,2)): err('$.schema_version','поддерживаются 1 и 2')
    required(data,'title','$'); optional(data,'intro','$')
    lids=set()
    for i,l in enumerate(array(data.get('layers'),'$.layers')):
        p=f'$.layers[{i}]'
        if not obj(l,p,'id title color desc x y details status source'): continue
        required(l,'title',p); optional(l,'desc',p); common(l,p)
        x=l.get('id')
        if not string(x) or not LAYER_ID.fullmatch(x) or x=='__start__': err(p+'.id','небезопасный id слоя'); continue
        if x in lids: err(p+'.id','повтор id слоя')
        lids.add(x)
    if not lids: err('$.layers','нет слоёв')
    def links(values,ids,p):
        seen=set()
        for i,l in enumerate(array(values,p)):
            q=f'{p}[{i}]'
            if not isinstance(l,list) or not 2<=len(l)<=4 or not all(text(x) for x in l[:2]): err(q,'ожидается [from,to,label?,context?]'); continue
            if any(x not in ids for x in l[:2]): err(q,'концы связи должны существовать на этом уровне')
            if len(l)>2 and not string(l[2]): err(q+'[2]','ожидается строка')
            if len(l)<4:
                if strict: err(q,'для v2 нужен контекст и type')
                continue
            c=l[3]
            if not obj(c,q+'[3]','type what details status source protocol payload protection direction'): continue
            common(c,q+'[3]'); optional(c,'what protocol payload protection',q+'[3]',text)
            if 'type' in c and (not string(c['type']) or c['type'] not in kinds): err(q+'[3].type','неизвестный тип связи')
            if 'direction' in c and c['direction'] not in ('forward','both'): err(q+'[3].direction','forward или both')
            if strict:
                required(c,'type',q+'[3]',lambda x:string(x) and x in kinds); required(c,'what',q+'[3]')
            key=(l[0],l[1],str(l[2]),str(c.get('type')))
            if strict and key in seen: err(q,'дублирующая связь')
            seen.add(key)
    def level(values,p,seen,root=False,depth=0):
        ids=set()
        if depth>64: err(p,'максимальная глубина 64'); return ids
        for i,n in enumerate(array(values,p)):
            q=f'{p}[{i}]'
            if not obj(n,q,'id layer t sub x y color what how details status source breaks checks files children child_links kind ns ports replicas allow_in allow_out group canvas_links'): continue
            x=n.get('id')
            if not text(x) or x.startswith('__') or (strict and not ID.fullmatch(x)): err(q+'.id','недопустимый id узла'); continue
            if x in seen: err(q+'.id','повтор id узла')
            seen.add(x); ids.add(x)
            if root or 'layer' in n:
                if not string(n.get('layer')) or n['layer'] not in lids: err(q+'.layer','неизвестный слой')
            canvas_links(n.get('canvas_links',[]),q+'.canvas_links'); required(n,'t',q); required(n,'what',q); strings(n.get('how'),q+'.how',True); common(n,q)
            optional(n,'sub breaks kind ns allow_in allow_out group',q)
            optional(n,'replicas',q,lambda v:type(v) is int and v>=0)
            optional(n,'ports',q,lambda v:string(v) or (isinstance(v,list) and all(type(x) is int and 1<=x<=65535 for x in v)))
            if 'checks' in n and not string(n['checks']): strings(n['checks'],q+'.checks')
            for j,f in enumerate(array(n.get('files',[]),q+'.files')):
                fp=f'{q}.files[{j}]'
                if isinstance(f,list) and not strict:
                    if not 1<=len(f)<=2 or not all(string(s) for s in f) or not text(f[0]): err(fp,'неверная ссылка на файл')
                elif obj(f,fp,'p d'):
                    required(f,'p',fp); optional(f,'d',fp)
            kids=level(n.get('children',[]),q+'.children',seen,depth=depth+1)
            links(n.get('child_links',[]),kids,q+'.child_links')
        return ids
    roots=level(data.get('nodes'),'$.nodes',set(),True)
    links(data.get('links',[]),roots,'$.links'); links(data.get('layer_links',[]),lids,'$.layer_links')
    fids=set()
    if data.get('flow') is not None:
        f=data['flow']
        if obj(f,'$.flow','id title color nodes links columns'):
            optional(f,'id title','$.flow',text); common(f,'$.flow')
            fids=level(f.get('nodes',[]),'$.flow.nodes',set())
            links(f.get('links',[]),fids,'$.flow.links')
            for i,c in enumerate(array(f.get('columns',[]),'$.flow.columns')):
                p=f'$.flow.columns[{i}]'
                if obj(c,p,'title x y color'):
                    required(c,'title',p); required(c,'x',p,number); common(c,p)
    if 'start' in data:
        s=data['start']
        if obj(s,'$.start','title intro sections'):
            required(s,'title','$.start'); optional(s,'intro','$.start')
            for i,a in enumerate(array(s.get('sections',[]),'$.start.sections')):
                p=f'$.start.sections[{i}]'
                if not obj(a,p,'t what example steps terms scenario_id'): continue
                required(a,'t',p); optional(a,'what example',p)
                if 'scenario_id' in a and (not string(a['scenario_id']) or a['scenario_id'] not in fids): err(p+'.scenario_id','неизвестный сценарий')
                if 'steps' in a: strings(a['steps'],p+'.steps')
                for j,t in enumerate(array(a.get('terms',[]),p+'.terms')):
                    if not isinstance(t,list) or len(t)!=2 or not all(text(x) for x in t): err(f'{p}.terms[{j}]','ожидается [термин, объяснение]')
    return errors
