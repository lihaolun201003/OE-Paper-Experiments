"""Controlled rescheduling from the archived zero-crossing board. Write only in a new target."""
import concurrent.futures,sys,os,copy,csv,math,gzip,json,hashlib,argparse,traceback
from pathlib import Path
here=Path(__file__).resolve().parent
base=here.parent/'P0'
sys.path.insert(0,str(base))
from run import now,system,sha,write,table,pack
from raw import b
spec=json.loads((here/'protocol.json').read_bytes())
def inputs(w):
    w.mkdir()
    orig=gzip.open(here/'original.json.gz').read()
    assert hashlib.sha256(orig).hexdigest()==spec['sha256']
    (w/'original.json').write_bytes(orig)
    rs=b.native(w/'original.json')
    assert all(bool(r['manual_group'])==(r['relation']=='same') for r in rs)
    (w/'returns.in').write_text(' '.join(str(int(r['relation']=='same')) for r in rs)+'\n')
    rows,info=b.audit(rs,rs);assert info['lifts']==8204
    write(w/'audit.json',info)
    with (w/'board.in').open('w') as f:
        print(len(rs),2,file=f)
        for t,r in zip(rows,rs):
            spans=list(b.expand(r))
            print(r['route_id'],b.index(r['start_z_mm']),t['lifts'],round(t['total_abs_dz_mm']*20),t['length_mm'],len(spans),file=f)
            for x in spans:
                p=x.arc
                print(*p.p,*p.q,*(p.center or [0,0,0]),p.angle,file=f)
            for k in (17,0):b.put(f,b.shape(r,k,{}))
    return rs
def refresh(row,d,starts):
    rs=copy.deepcopy(starts)
    stats=[]
    for i,text in enumerate((d/'choices.txt').read_text().splitlines()):
        rid,k,n,*t=text.split()
        rid=int(rid);k=int(k)
        assert rid==i+1 and k in [-1,0,1]
        r=rs[i]
        frozen=r['relation']=='same' and not row['unlock']
        if k!=-1:
            assert not frozen and (k==0 or row['xy'])
            js=[(int(seg),float(u),int(h)) for seg,u,h in zip(t[::3],t[1::3],t[2::3])]
            r['parts']=b.split(b.shape(starts[i],(17,0)[k],{}),b.index(r['start_z_mm']),js)
            for p in r['parts']:
                if p['kind']=='transition':
                    dx,dy=(v-u for u,v in zip(p['start'],p['end']))
                    p['direction']=[dx/math.hypot(dx,dy),dy/math.hypot(dx,dy)]
        assert not frozen or r==starts[i]
        assert sum(p['kind']=='transition' for p in r['parts'])==int(n)
        original=b.existing(starts[i]);new=b.existing(r)
        def diff(x,y):
            if len(x)!=len(y):return True
            for a,bp in zip(x,y):
                if a['kind']!=bp['kind']:return True
                for label in ('p0','p1','center'):
                    if math.dist(a.get(label,(0,0)),bp.get(label,(0,0)))>1e-7:return True
                if abs(a.get('sweep',0)-bp.get('sweep',0))>1e-7:return True
            return False
        changed=diff(original,new)
        assert not changed or k==1
        stats.append(dict(id=rid,option=k,changed=int(k!=-1),return_changed=int(k!=-1 and r['relation']=='same'),projection_changed=int(changed),lifts=int(n)))
    assert len(stats)==1024
    target=d/'routes.json'
    target.write_text(json.dumps(dict(schema='inclined_biarc_board_v1',units='mm',routes=rs),allow_nan=False,separators=(',',':')),encoding='utf8')
    table(d/'changes.csv',stats)
    m=system(d,[sys.executable,'-B',base/'check.py',target,'20'],d,d/'check.log')
    assert m['returncode']==0
    v=json.loads((d/'validation.json').read_bytes())
    assert v['passed'] and sum(x['lifts'] for x in stats)==v['lifts']
    ev=list(csv.DictReader((d/'calls.csv').open()))
    assert len(ev)==2048
    row.update(calls=len(ev),eligible=sum(int(x['eligible']) for x in ev),**{k:sum(t[k] for t in stats) for k in ['changed','return_changed','projection_changed']},**{k:v[k] for k in ['passed','routed','missing','crossings','violations','unresolved','lifts','length_mm','total_abs_dz_mm','max_height_change_um','min_3d_radius_mm','flat_routes','max_lifts','geometry_sha256']},gain=8204-v['lifts'])
def main():
    par=argparse.ArgumentParser()
    par.add_argument('--zig',required=True);par.add_argument('--out',type=Path,required=True)
    ar=par.parse_args();out=ar.out.resolve();out.mkdir(exist_ok=False)
    wd=out/'work';starts=inputs(wd)
    exe=out/'sweep.exe'
    write(out/'run.json',dict(command=sys.argv,cwd=str(Path.cwd()),start=now(),codes={p.name:sha(p) for p in [here/'protocol.json',here/'sweep.cpp',here/'sweep.py',base/'code/optimize_1024/search.cpp']},inputs={p.name:sha(p) for p in wd.glob('*')}))
    m=system(out,[ar.zig,'c++','-std=c++17','-O3','-DNDEBUG',here/'sweep.cpp','-o',exe],out,out/'compile.log')
    assert not m['returncode']
    def job(t):
        s,k=t;x,y=spec['arms'][k];tag=f'{s}_{k}';d=out/tag;d.mkdir()
        row=dict(run=tag,seed=s,arm=k,xy=x,unlock=y)
        try:
            m=system(d,[exe,tag,str(s),str(x),str(y)],out,d/'search.log',wd/'board.in')
            row.update(search_s=m['elapsed_s'],returncode=m['returncode'])
            assert not m['returncode']
            refresh(row,d,starts)
        except Exception:
            (d/'failure.log').write_text(traceback.format_exc(),encoding='utf8');row['passed']=False
        write(d/'summary.json',row);print(tag,row.get('lifts'),row.get('projection_changed'),row['passed'],flush=True)
        return row
    with concurrent.futures.ThreadPoolExecutor(2) as ex:
        rows=list(ex.map(job,[(s,k) for s in spec['seeds'] for k in spec['arms']]))
    table(out/'runs.csv',rows)
    for s in spec['seeds']:
        def order(k):return [(x['id'],x['key']) for x in csv.DictReader((out/(str(s)+'_'+k)/'calls.csv').open())]
        assert all(order(k)==order('ZF') for k in spec['arms'])
    write(out/'disposition.json',dict(end=now(),failed=[v['run'] for v in rows if not v['passed']]))
if __name__=='__main__':main()
