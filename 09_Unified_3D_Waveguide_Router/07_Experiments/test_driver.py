"""Non-protocol integration smoke tests, never pooled into formal results."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from wg import *
import engine,catalogue,traceback,concurrent.futures as cf
def main():
    trial,seed=sys.argv[1],int(sys.argv[2])
    root=ensure(RESULTS/'smoke'/trial)
    cfg=read(BASE/'07_Experiments/smoke.json')
    cache=RESULTS/'smoke/catalog1'
    lab,info=engine.labels_for(root/'labels',cfg,seed,'sa')
    reader=catalogue.Reader(cache,cfg)
    def test(kind):
        p=root/kind;allow=kind=='allowed'
        t=engine.run_kernel(p,cache,lab,seed,cfg,kind,3264 if allow else 1000,True,not allow,allow,None,int(allow) if len(sys.argv)<4 else (int(sys.argv[3]) if allow else int(sys.argv[3])+1))
        print(kind,'elapsed_s',t['elapsed_s'],'native',rows(p/'counts.csv')[0],flush=True)
        return p
    with cf.ThreadPoolExecutor(2)as pool:
        jobs=[pool.submit(test,k) for k in ('zero','allowed')]
        for job in cf.as_completed(jobs):
            try:
                p=job.result()
                for tag in ('initial','final'):
                    d=p/tag if tag=='initial'else p
                    v=engine.export_plan(reader,p/(tag+'.moves'),d,cfg,p.name=='allowed')
                    print(p.name,tag,{k:v.get(k)for k in ('passed','routed','crossings','transitions','violations','unresolved','unpriced_routes','mean_loss_db','through','inclined','short_s')},v['problem_examples'][:2],flush=True)
                    print(engine.retention(d,lab),flush=True)
                    if tag=='final':engine.reconcile(p,v)
            except Exception:traceback.print_exc()
if __name__=='__main__':main()
