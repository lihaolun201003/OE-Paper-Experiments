"""One portable, input-only entry point. Does not use archived geometry, solutions, or labels."""
from experiment import *
import experiment as ex,family_v2 as family_u,weighted,priority,opriority,permitted,project_xy
import numpy as np
# (projection catalogue, assignment, prefer one adjacent quarter-turn)
B={'B0':('T','sym',0),'B1':('T','random',0),'B2':('T','greedy',0),'B3':('T','base',0),
   'C1':('S','base',0),'X':('T','X',0),'G':('T','G',0),'K':('T','K',0),'K0':('T','K0',0),
   'UT':('UT','K',0),'US':('US','K',0),'UR':('US','K0',0),'Q':('US','K',1),
   'QT':('UT','K',1),'QR':('US','K0',1),'QO':('US','K',2)}
D={'F0':('F0','base'),'F1':('F1','base'),'K0_D':('K0','base'),'K1':('K1','base'),
   'X_K1':('K1','X'),'K_K1':('K1','K')}
def work(seed,tag,arms):
    root=ensure(BASE/'reproduce'/tag)
    ex.BANKS=root/'shared'
    rr=netlist.load()
    for lab in sorted({B[a][1] if a in B else D[a][1]for a in arms}):
        method={'sym':'symmetric','random':'random','greedy':'greedy','G':'greedy','K0':'random'}.get(lab,'sa')
        d=ensure(root/str(seed)/('labels_'+lab))
        w=np.load(root/'shared/projection.npy')if lab in ['G','X']else None
        if not (d/'labels.in').exists():
            z,_=weighted.assign(rr,{},method,seed,d,60000,6.,.03,w,lab in ('K','K0'))
            atomic(d/'labels.in',''.join('%d %d\n'%(i+1,int(j))for i,j in enumerate(z)).encode())
        atomic(root/'labels'/lab/str(seed)/'labels.in',(d/'labels.in').read_bytes())
    for a in B:
        if a not in arms:continue
        bank,lab,first=B[a]
        CFG['catalogues'][bank]=CFG['catalogues'][bank[-1]]
        CFG['banks'][a]=bank;CFG['methods'][a]='labels_'+lab
        if (root/str(seed)/a/'validation.json').exists():continue
        status=(opriority if first==2 else priority if first else permitted).allowed(root,seed,a)
        print('B',seed,a,status,flush=True)
    for a in D:
        if a not in arms:continue
        bank,lab=D[a]
        dest=root if lab=='base' else root/('transfer_'+lab)
        source=root/'labels'/lab
        require((source/str(seed)/'labels.in').is_file(),'port-only solver requires a new assignment')
        stage='D0,R0'if lab!='base'else 'D0,D4,R0' if a=='K1'else 'D0,D4'
        ex.run((seed,bank,stage,20480,str(dest),source))
        if a=='K1' and 'F0'in arms:
            budget=int(rows(dest/str(seed)/'F0/D0/counts.csv')[0]['calls'])-int(rows(dest/str(seed)/'K1/D0/counts.csv')[0]['calls'])
            require(budget>0,'insufficient construction savings for this seed')
            ex.run((seed,bank,'R1',budget,str(dest),source))
    return seed
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--tag',default='repeat')
    p.add_argument('--arms',default='Q,K1')
    p.add_argument('--seeds',default='8854')
    p.add_argument('--workers',default=1,type=int)
    args=p.parse_args()
    require(args.tag.isidentifier(),'use a new local name')
    arms=list(B)+list(D)if args.arms=='all'else args.arms.split(',')
    require(set(arms)<=set(B)|set(D),'unknown arm')
    ss=CFG['seeds']if args.seeds=='all'else list(map(int,args.seeds.split(',')))
    root=ensure(BASE/'reproduce'/args.tag);ex.BANKS=root/'shared'
    require(len(set(ss))==len(ss),'duplicate seeds')
    write(root/'run.json',dict(command=sys.argv,arms=arms,seeds=ss,config=CFG,net=sha(NET)))
    bset={B[a][0]for a in arms if a in B}
    if bset & {'UT','US'}:
        bset.update(['T','S'])
    for item in ['T','S']:
        if item in bset and not(root/'shared'/item/'catalog.json').exists():catalogue.generate(root/'shared'/item,flags(item))
    if bset&{'UT','US'}:
        family_u.BR=root;family_u.PREV=root;family_u.setup()
    if set(arms)&{'X','G','X_K1'}:
        project_xy.RESULTS=root;project_xy.build()
    if set(arms)&set(D):engine.build()
    for cell in sorted({D[a][0] for a in arms if a in D}):ex.prepare(cell)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        jobs=[pool.submit(work,seed,args.tag,arms)for seed in ss]
        for j in as_completed(jobs):print('finished',j.result(),flush=True)



