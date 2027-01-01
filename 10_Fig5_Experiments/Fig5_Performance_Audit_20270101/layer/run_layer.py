from study import *
import weighted,permitted,layers
import numpy as np
from concurrent.futures import ProcessPoolExecutor
import argparse
NAMES={'K':'sa','K0':'random','X':'sa','G':'greedy','BC':'sa','B0':'symmetric','B1':'random','B2':'greedy','B3':'sa'}
def solve(job):
    seed,arm,pilot,labels=job
    method=NAMES[arm]
    root=(RESULTS/'pilot') if pilot else RESULTS
    d=ensure(root/str(seed))
    out=d/arm
    if (out/'validation.json').exists():
        return (seed,arm,'existing',read(out/'validation.json')['crossings'])
    name='labels_'+arm
    cfg=CFG['kernel']
    rr=netlist.load()
    mp=RESULTS/'shared'/'projection.npy'
    require(sha(mp)==read(mp.with_suffix('.json'))['matrix_sha256'],'changed proxy')
    W=np.load(mp)
    A=W if arm in ('X','G') else None
    ld=ensure(d/name)
    if (ld/'labels.in').exists():
        s=read(ld/'assignment.json')
        z=np.asarray([int(x.split()[1])for x in (ld/'labels.in').read_text().splitlines()])
        require(s['labels_sha256']==key(z.tolist()) and s['projection_sha256']==sha(mp) and s['seed']==seed and s['method']==method,'stale labels')
    else:
        z,s=weighted.assign(rr,{},method,seed,ld,cfg['sa_steps'],cfg['sa_initial'],cfg['sa_final'],weights=A,structured=arm in ('K','K0'))
        def score(A):return int(A[z[:,None]==z].sum()//2)
        s.update(projection_contacts=score(W),chord_contacts=score(layers.graph(rr)),proxy='XY' if A is not None else 'chord',projection_sha256=sha(mp))
        write(ld/'assignment.json',s)
        atomic(ld/'labels.in',''.join('%d %d\n'%(i+1,int(j))for i,j in enumerate(z)).encode())
    if labels:return seed,arm,s['final_score']
    CFG['methods'][arm]=name
    CFG['banks'][arm]='T'
    v=permitted.allowed(root,seed,arm)
    print(seed,arm,s['projection_contacts'],s['chord_contacts'],v,flush=True)
    return seed,arm,v
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--labels-only',action='store_true')
    p.add_argument('--pilot',action='store_true')
    p.add_argument('--arms',nargs='+',choices=NAMES,default=['X'])
    p.add_argument('--workers',type=int,default=3,choices=(1,2,3,4))
    x=p.parse_args()
    seeds=[20270101] if x.pilot else CFG['seeds']
    src=RESULTS/'shared'/'T'
    if not (src.parent/'projection.npy').exists():
        import project_xy
        project_xy.build()
    if x.pilot and not (RESULTS/'pilot'/'shared'/'T').exists():shutil.copytree(src,RESULTS/'pilot'/'shared'/'T')
    if x.workers==1:
        for a in x.arms:
            for seed in seeds:print(solve((seed,a,x.pilot,x.labels_only)),flush=True)
        sys.exit()
    with ProcessPoolExecutor(max_workers=x.workers)as pool:
        for v in pool.map(solve,[(seed,a,x.pilot,x.labels_only)for a in x.arms for seed in seeds]):print(v,flush=True)

