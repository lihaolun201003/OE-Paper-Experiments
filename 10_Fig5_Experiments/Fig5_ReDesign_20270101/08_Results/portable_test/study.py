from wg import *
import engine,catalogue,netlist,verify
CFG=read(BASE/'config.json')
def flags(bank):
    s=CFG['catalogues'][bank]
    return dict(CFG['kernel'],short_s='S'in s,diagonal='L'in s,compact='U'in s,opposite_tangent='P'in s,inclined='H'in s,through='H'in s,extra_planar=any(t in s for t in 'LUP'))
def task(root,seed,arm,pilot=False):
    dest=ensure(root/str(seed)/arm)
    bank=CFG['banks'][arm];cfg=flags(bank)
    labels=root/str(seed)/CFG['methods'].get(arm,'sa')/'labels.in'
    cache=root/'shared'/bank
    mode='allowed';dp=CFG['allow_dp'];first=3;start=None;xy=True;joint=False;runseed=seed
    if arm=='D0':mode='zero';first=4;dp=0
    elif arm.startswith('D'):
        mode='factorial';dp=2048 if pilot else CFG['factorial_dp'];first=0;start=dest.parent/'D0'/'final.moves'
        runseed+=1000000;xy=arm in ('D3','D4');joint=arm in ('D2','D4')
    elif arm=='W':
        mode='window';dp=40;first=0;start=dest.parent/'B3'/'final.moves'
    allow=mode in ('allowed','window')
    rec=engine.run_kernel(dest,cache,labels,runseed,cfg,mode,dp,xy,joint,allow,start,first)
    if arm=='W':return rows(dest/'counts.csv')[0]
    reader=catalogue.Reader(cache,cfg)
    v=engine.export_plan(reader,dest/'final.moves',dest,cfg,allow)
    if v['passed']:
        engine.reconcile(dest,v)
        write(dest/'retention.json',engine.retention(dest,labels))
    return [arm,v['passed'],v['routed'],v['crossings'],v.get('length_m'),v.get('transitions'),v.get('problem_examples'),rows(dest/'counts.csv')[0]['calls']]

