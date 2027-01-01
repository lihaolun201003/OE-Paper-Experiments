"""Reproducible Fig. 5 runner. The result directory is immutable across input changes."""
from study import *
import argparse,traceback
from concurrent.futures import ProcessPoolExecutor,as_completed

def job(args):
    base,seed,arm,pilot=args
    dest=base/str(seed)/arm
    if (dest/'done.json').exists():
        x=read(dest/'done.json')
        for f,h in x['files'].items():require(sha(dest/f)==h,('modified',dest,f))
        return str(dest)+' verified'
    if seed=='shared':
        res=catalogue.generate(dest,flags(arm))['by_family']
    elif arm in CFG['methods'].values():
        res=engine.labels_for(dest,CFG['kernel'],seed,arm)[1]['final_score']
    elif arm.startswith('D'):
        if arm!='D0' and not read(dest.parent/'D0'/'validation.json')['passed']:return (seed,arm,'blocked by invalid D0')
        res=task(base,seed,arm,pilot)
    else:
        from permitted import allowed
        res=allowed(base,seed,arm)
    write(dest/'done.json',dict(result=res,files={p.name:sha(p) for p in dest.glob('*') if p.is_file() and p.name!='done.json'}))
    return (seed,arm,res)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('campaign');p.add_argument('group',choices=['all','prep','zero','permit','windows'])
    p.add_argument('--pilot',action='store_true');p.add_argument('--workers',default=5,type=int)
    p.add_argument('--arms',nargs='+')
    a=p.parse_args()
    require(a.campaign.isidentifier(),'choose a new alphanumeric campaign')
    base=ensure(RESULTS/a.campaign)
    seeds=[1909] if a.pilot else CFG['seeds']
    engine.build()
    for seed in ['shared']+seeds:ensure(base/str(seed))
    def lock(group):
        p=base/(group+'_lock.json')
        files={f:h for f,h in code_hashes().items() if '/' in f or f in ('wg.py','study.py','run.py')}
        if group=='core':files.pop('02_Router/permitted.py',None)
        record=dict(config=CFG,seeds=seeds,files=files,exe=sha(engine.EXE),inputs={rel(p):sha(p) for d in (INP,MODEL) for p in d.glob('*') if p.is_file()})
        if p.exists():require(read(p)==record,'changed configuration or code, use a new name')
        else:write(p,record)
    lock('core')
    def batch(tasks):
        fs=[pool.submit(job,(base,s,arm,a.pilot)) for s,arm in tasks];errors=[]
        for f in as_completed(fs):
            try: print(timestamp(),f.result(),flush=True)
            except Exception as e:traceback.print_exc();errors.append(str(e))
        require(not errors,errors)
    with ProcessPoolExecutor(a.workers) as pool:
        if a.group in ('prep','all'):
            batch([('shared',b) for b in CFG['catalogues']]+[(s,m)for s in seeds for m in CFG['methods'].values()])
        if a.group in ('zero','all'):
            batch([(s,'D0')for s in seeds])
            batch([(s,k)for s in seeds for k in ('D1','D2','D3','D4')])
        if a.group in ('permit','windows','all'):
            lock('permitted')
            if a.group!='windows':
                batch([(s,k) for k in (a.arms or ('B0','B1','B2','B3','C1','C2','C3','C5','C4off','A2')) for s in seeds])
            if a.group!='permit':batch([(s,'W') for s in seeds])
if __name__=='__main__':main()
