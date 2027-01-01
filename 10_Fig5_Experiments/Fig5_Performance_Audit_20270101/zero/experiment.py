"""Fig. 5 performance audit. Same native engine, labels and DP calls. Read-only references."""
from study import *
from concurrent.futures import ProcessPoolExecutor,as_completed
import argparse, traceback
PREV=BASE.parents[1]/'Fig5_ReDesign_20270101'/'08_Results/formal'
U=BASE.parents[1]/'Unified_3D_Waveguide_Router'/'08_Results/formal'
F=flags('F')
BANKS=BASE/'banks'
LOCK=netlist.locks
OPT=catalogue.options
def prepare(cell):
    b=BANKS/cell
    if (b/'catalog.json').exists():return
    def opt(r,fixed,cfg):
        if cell[0]=='K':
            fn=catalogue.orthogonal.conventional
            try:
                catalogue.orthogonal.conventional=lambda r,n:catalogue.regular(r,n,True)
                yield from OPT(r,fixed,dict(cfg,extra_planar=False))
            finally:catalogue.orthogonal.conventional=fn
        else:yield from OPT(r,fixed,cfg)
    netlist.locks=netlist.nesting_templates if cell[1]=='1' else LOCK
    catalogue.options=opt
    try:meta=catalogue.generate(b,F)
    finally:netlist.locks=LOCK;catalogue.options=OPT
    if cell=='K1':require(meta['sha256']=='c4eca42d72ea3e1049daacdeec1120e4a9fa3aaab7b9aad753d1335cc98cfa8f','09 library mismatch')
    if cell=='F0':require(meta['sha256']=='ae4581370ef756ae71ada33ffc62dbfe380844ea4f4a9193a9c97d133ea56b87','F library mismatch')
    meta.update(cell=cell,library='09 regular' if cell[0]=='K' else 'full',locks_policy=cell[1])
    write(b/'catalog.json',meta)
    print(cell,meta,flush=True)
def run(arg):
    seed,cell,stage,budget,tag,labsource=arg
    dest=BASE/tag/str(seed)/cell
    cache=BANKS/cell
    labels=BASE/'labels'/labsource/str(seed)/'labels.in'
    if not labels.exists():
        src=PREV/str(seed)/'sa/labels.in'
        require(labsource=='base','labels missing')
        atomic(labels,src.read_bytes())
    for arm in stage.split(','):
        out=dest/arm
        if (out/'done.json').exists():continue
        start=None
        xy=arm not in ('D1','D2')
        joint=arm not in ('D0','D1','D3')
        if arm=='D0':mode='zero';first=4;dp=0;rs=seed
        else:
            mode='factorial';first=0;dp=budget;rs=seed+1000000;start=dest/'D0/final.moves'
            if arm.startswith('R'):
                mode='refine';seq=int(arm[1:]);rs=seed+seq*1000000+1000000
                start=dest/('D0' if seq==0 else 'D4' if seq==1 else 'R'+str(seq-1))/'final.moves'
                if seq==1 and budget==-1:
                    dp=int(rows(PREV/str(seed)/'D0/counts.csv')[0]['calls'])-int(rows(dest/'D0/counts.csv')[0]['calls'])
                    require(dp>0,'no construction savings')
                if seq==0:rs=seed+1000000
        rec=engine.run_kernel(out,cache,labels,rs,F,mode,dp,xy,joint,False,start,first)
        reader=catalogue.Reader(cache,F)
        v=engine.export_plan(reader,out/'final.moves',out,F,False)
        engine.reconcile(out,v)
        log=rows(out/'counts.csv')[0]
        if dp:require(int(log['calls'])==dp,log)
        summary=[tag,seed,cell,arm,v['passed'],v['routed'],v['crossings'],v.get('transitions'),v.get('length_m'),log['calls'],rec['elapsed_s']]
        print(summary,flush=True)
        write(out/'done.json',summary)
        if not v['passed']:return summary
    return arg
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--cells',default='F1,K1,K0')
    ap.add_argument('--seeds',default='all')
    ap.add_argument('--stage',default='D0,D4')
    ap.add_argument('--budget',default=20480,type=int)
    ap.add_argument('--workers',default=4,type=int)
    ap.add_argument('--tag',default='formal')
    ap.add_argument('--labels',default='base')
    ap.add_argument('--prepare',action='store_true')
    a=ap.parse_args()
    engine.build()
    cells=a.cells.split(',')
    seeds=CFG['seeds'] if a.seeds=='all' else list(map(int,a.seeds.split(',')))
    for cell in cells:prepare(cell)
    if not a.prepare:
        with ProcessPoolExecutor(max_workers=a.workers) as ex:
            jobs=[ex.submit(run,(s,c,a.stage,a.budget,a.tag,a.labels)) for s in seeds for c in cells]
            for future in as_completed(jobs):print('finished',future.result(),flush=True)



