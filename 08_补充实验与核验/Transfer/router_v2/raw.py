"""Compile no routing data into the code. Generate candidates from endpoint labels and process rules only."""
from pathlib import Path
import json,csv,math,hashlib,sys,copy,gzip,shutil
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'code/direct_8204'))
import board as b
from paths import simple,length,line
from tangents import INWARD,tangent
CSV=HERE/'input/connectivity_real512_mapped.csv'
cfg=json.loads((HERE/'protocol.json').read_text(encoding='utf-8-sig'))
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):
    p.write_text(json.dumps(v,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf8')
def table(p,rows):
    if not rows:return
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        t=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        t.writeheader();t.writerows(rows)
def read_end(row,tag):
    side=row[tag+'_side'];c=row[tag+'_connector']
    i,j=int(row[tag+'_row']),int(row[tag+'_column'])
    assert c[0]==side and 1<=int(c[1:])<=16 and i in (1,2) and 1<=j<=16 and int(row[tag+'_channel'])==16*(i-1)+j
    v=(5625+9000*(int(c[1:])-1)+250*(j-1))/1000
    return f'{c}:{i}:{j}',side,i,{'N':[v,150.],'E':[150.,v],'W':[0.,v],'S':[v,0.]}[side]
def routes():
    assert sha(CSV)==cfg['sha256']
    data=[];used=set()
    with CSV.open(encoding='utf-8-sig',newline='') as f:
        for row in csv.DictReader(f):
            src,A,z,p=read_end(row,'source');dst,B,y,q=read_end(row,'target')
            assert src not in used and dst not in used and z==y and int(row['route_id'])==len(data)+1
            used.update((src,dst))
            rel='same' if A==B else 'opposite' if INWARD[A][0]+INWARD[B][0]==0 and INWARD[A][1]+INWARD[B][1]==0 else 'adjacent'
            assert rel==row['relation']
            v=(.025,.525)[z-1]
            r=dict(route_id=len(data)+1,plane='z'+str(z),source_endpoint=src,target_endpoint=dst,source_side=A,target_side=B,source_row=z,target_row=y,relation=rel,manual_group='',start_z_mm=v,end_z_mm=v,parts=[dict(kind='flat',z_mm=v,primitives=[line(p,q)])])
            # A fresh geometric option for slot 17 and collinear endpoints. Never load an earlier board.
            r['parts'][0]['primitives']=tangent(r,7.,7.) if rel=='same' else simple(r)
            data.append(r)
    assert len(used)==1024 and len(data)==512
    return data
def prepare(w):
    w.mkdir(exist_ok=False,parents=True)
    rs=routes();fixed=b.returns(rs)
    with (w/'locks.in').open('w') as f:
        print(len(fixed),file=f)
        for i,ps in sorted(fixed.items()):print(i,file=f);b.put(f,ps)
    records=[]
    with (w/'board.in').open('w') as f:
        print(len(rs),cfg['slots'],file=f)
        for r in rs:
            candidates=[b.shape(r,k,fixed) for k in range(cfg['slots'])]
            sizes=[sum(length(t) for t in ps) for ps in candidates if ps]
            rid=r['route_id']
            # src and max generated length are read, zero initial cost, zero previous spans.
            print(rid,b.index(r['start_z_mm']),0,0,max(sizes),0,file=f)
            for ps in candidates:b.put(f,ps)
            records.append(dict(route_id=rid,src=r['source_endpoint'],dst=r['target_endpoint'],relation=r['relation'],initial_spans=0,locked=int(rid in fixed),slots_nonempty=len(sizes),distinct_xy=len({json.dumps(q,sort_keys=True) for q in candidates if q}),min_mm=min(sizes),max_mm=max(sizes)))
    table(w/'generated.csv',records)
def render(folder,partial=False):
    rs=routes();fixed=b.returns(rs)
    seen=set();result=[]
    for s in (folder/('partial_moves.txt' if partial else 'moves.txt')).read_text().splitlines():
        i,k,*xs=s.split();i=int(i);k=int(k)
        assert i not in seen and len(xs)%3==0 and (k==-2 if i in fixed else 0<=k<cfg['slots'])
        seen.add(i);r=rs[i-1]
        changes=[(int(x),float(u),int(z)) for x,u,z in zip(xs[::3],xs[1::3],xs[2::3])]
        parts=b.split(b.shape(r,k,fixed),b.index(r['start_z_mm']),changes)
        for p in parts:
            if p['kind']=='transition':
                dx,dy=(v-u for u,v in zip(p['start'],p['end']))
                p['direction']=[dx/math.hypot(dx,dy),dy/math.hypot(dx,dy)]
        result.append(dict(r,parts=parts))
    if not partial:assert len(result)==512
    (folder/('partial.json' if partial else 'routes.json')).write_text(json.dumps(dict(schema='inclined_biarc_board_v1',units='mm',routes=result),allow_nan=False,separators=(',',':')),encoding='utf8')
def pack(w):
    for name in ('board.in','locks.in'):
        p=w/name
        with p.open('rb') as f,gzip.open(str(p)+'.gz','wb',compresslevel=6) as g:shutil.copyfileobj(f,g)
        # Keep the complete input in losslessly compressed form.
        assert hashlib.sha256(gzip.open(str(p)+'.gz','rb').read()).hexdigest()==sha(p)
        p.unlink()

