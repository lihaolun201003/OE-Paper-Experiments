"""Nonprotocol switch tests. Deliberate infeasibility is retained, never pooled."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from wg import *
import catalogue,engine,model,subprocess,traceback,concurrent.futures as cf

def case(root,name):
    cfg=read(BASE/'07_Experiments/smoke.json')
    s=RESULTS/'smoke';dest=ensure(root/name)
    lab=s/'e2e2/labels/labels.in'
    common=dict(short_s=False,inclined=False,through=False)
    update={'raw':dict(common,calibrated=False),'fixed':common,'radius':dict(common,variable_radius=True),
            'advanced':dict(conventional=False,attempts=1),'vertical_off':dict(common,vertical=False,attempts=1),
            'base':common,'no_geom':dict(common,conventional=False,attempts=1)}[name]
    cfg.update(update)
    cache=dest/'cache'
    if name=='raw':
        def forbidden(*a,**k):raise RuntimeError('optical input during raw generation')
        actual=model.db,model.local;model.db=model.local=forbidden
    meta=catalogue.generate(cache,cfg)
    if name=='raw':model.db,model.local=actual
    allow=name in ('radius','fixed','vertical_off')
    dp=816*10 if name=='radius' else 0
    first=2 if name=='fixed' else 1 if name=='vertical_off' else 0 if name=='raw' else 4
    r=engine.run_kernel(dest,cache,lab,1907,cfg,name,dp,True,False,allow,None,first)
    reader=catalogue.Reader(cache,cfg)
    if dp:
        engine.export_plan(reader,dest/'initial.moves',dest/'initial',cfg,allow)
    v=engine.export_plan(reader,dest/'final.moves',dest,cfg,allow)
    engine.reconcile(dest,v)
    rec=dict(name=name,seed=1907,**meta['by_family'],**{k:v.get(k) for k in ['routed','passed','geometry_valid','unresolved','violations','unpriced_routes','transitions','crossings','non_r15','mean_loss_db']},runtime_s=r['elapsed_s'])
    rec.update({'final_'+k:v.get(k,v.get('subset_only',{}).get(k))for k in ['ordinary','short_s','through','inclined','non_r15']})
    write(dest/'test.json',rec);print(rec,flush=True)
    return rec
if __name__=='__main__':
    d=ensure(RESULTS/'smoke'/sys.argv[1])
    if len(sys.argv)>2:case(d,sys.argv[2])
    else:
        engine.build()
        def one(k):
            p=ensure(d/k)
            with (p/'test.log').open('wb')as f:
                res=subprocess.run([sys.executable,'-B','-u',__file__,d.name,k],stdout=f,stderr=subprocess.STDOUT,cwd=BASE)
            rec=read(p/'test.json') if res.returncode==0 else dict(name=k,error=(p/'test.log').read_text('utf8',errors='replace')[-500:])
            print(rec,flush=True);return rec
        with cf.ThreadPoolExecutor(4) as ex:
            ans=list(ex.map(one,['raw','vertical_off','advanced','radius','fixed','base','no_geom']))
        table(d/'summary.csv',ans)
        require(all('error' not in r for r in ans),'see individual logs')
