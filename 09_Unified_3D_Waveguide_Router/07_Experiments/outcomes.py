"""Compact release of complete, paired experimental outcomes while other arms are pending."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from wg import *
from design import *
import argparse,statistics,math
from effects import describe
from analysis import subset,VALID

def export(base,out,section):
    seeds=read(base/'protocol.json')['seeds']
    if section=='raw':
        arms={'raw':'raw'};contrasts=[]
    elif section=='loss':
        arms={z:'fresh/'+z for z in DII}
        contrasts=[('D6','D5'),('D7','D6'),('D6','D4'),('D6','D5t')]
    elif section=='pipeline':
        arms={'Start':'Z_C3','D3':'D3','R1':'R1','R2':'R2','R3':'R3','D6':'fresh/D6'}
        contrasts=[('D6','Start'),('D6','R3')]
    elif section=='A':
        arms=A_REF;contrasts=[('A1','A0'),('A2','A1'),('A3','A2'),('A3','A0')]
    elif section=='D_I':
        arms={z:z for z in DI};contrasts=[('D1','D0'),('D2','D0'),('D3','D1'),('D3','D2'),('D3','D0')]
    elif section=='B':
        arms={z:z for z in PERMITTED[:4]};contrasts=[('B3',k)for k in ('B0','B1','B2')]
    else:
        arms=C_REF;contrasts=[('C1','C0'),('C2','C0'),('C3','C1'),('C3','C2'),('C3','C0')]
    def source(seed,arm):
        return base/str(seed)/arms[arm]
    if not all((base/str(seed)/arms[arm].split('/')[0]/'done.json').exists() for seed in seeds for arm in arms):
        print(section,'pending',flush=True);return
    records=[];stats=[];details=[];wide=[]
    metrics='routed unpriced_routes crossings transitions vertical_mm length_m mean_loss_db median_loss_db p95_loss_db p99_loss_db max_loss_db above_1_db above_1_5_db mean_propagation_db mean_planar_db mean_vertical_db mean_spatial_db mean_crossing_db short_s inclined through min_clearance_um min_radius_mm violations unresolved'.split()
    for domain,ids in [('new',seeds)]+([('frozen',[None])] if section=='loss' else []):
        data={}
        for s in ids:
            for a in arms:
                path=source(s,a) if s is not None else base/'frozen'/a
                v=read(path/'validation.json')
                r=dict(domain=domain,arm=a,seed=s,run_id=path.relative_to(base).as_posix(),**subset(v,VALID),file=rel(path/'routes.json'))
                if (path/'solver.json').exists():
                    r.update(subset(read(path/'solver.json'),'n_options n_edges budget solver_gap solver_s optimal options_sha256 edges_sha256'.split()))
                if (path/'budget.json').exists():
                    r.update(subset(read(path/'budget.json'),'initial_dp post_dp post_leaders post_repairs'.split()))
                    r['kernel_s']=read(path/'task.json')['elapsed_s']
                records.append(r);data[a,s]=r
        for a in arms:
            block=dict(domain=domain,arm=a,requested=len(ids),accepted=sum(int(data[a,s]['passed']) for s in ids))
            for k in metrics:
                arr=[data[a,s][k] for s in ids if data[a,s].get(k)!=None and data[a,s]['passed']]
                if not arr:continue
                values=describe(arr)
                stats.append(dict(domain=domain,arm=a,metric=k,**values))
                block[k]=values['mean']
            wide.append(block)
        pairs={a+'-'+b:{a:1,b:-1} for a,b in contrasts}
        if section in ('C','D_I'):
            for label,weights in [('factor_1',[-.5,.5,-.5,.5]),('factor_2',[-.5,-.5,.5,.5]),('interaction',[1,-1,-1,1])]:
                pairs[label]=dict(zip(arms,weights))
        for label,coeff in pairs.items():
            for k in metrics:
                v=[math.fsum(w*data[a,s][k] for a,w in coeff.items())for s in ids if all(data[a,s].get(k)!=None and data[a,s]['passed']for a in coeff)]
                if v:details.append(dict(domain=domain,contrast=label,metric=k,**describe(v),lower=sum(q< -1e-10 for q in v),higher=sum(q>1e-10 for q in v)))
    dir=ensure(out/section)
    for name,rs in [('Boards',records),('Means',wide),('Statistics',stats),('Paired',details)]:table(dir/(name+'.csv'),rs)
    if section=='A':
        names=['Baseline','Topology-aware layer assignment','3D geometric routing','Loss-aware joint 3D routing']
        fields=['Routing strategy','Crossings','Transitions','Total length (m)','Mean loss (dB)','Maximum loss (dB)']
        ids=[s for s in seeds if all(data[a,s]['passed']and data[a,s].get('mean_loss_db')!=None for a in arms)]
        if ids:
            table(dir/'Fig5a_overall_comparison.csv',[dict(zip(fields,[label]+[statistics.mean(data[a,s][k]for s in ids)for k in ('crossings','transitions','length_m','mean_loss_db','max_loss_db')]))for label,a in zip(names,arms)])
    for r in wide:print(section,r['domain'],r['arm'],r['accepted'],r.get('crossings'),r.get('transitions'),r.get('length_m'),r.get('mean_loss_db'),r.get('max_loss_db'))
    for r in details:
        if r['metric']=={'D_I':'transitions','raw':'transitions','B':'crossings','C':'crossings','A':'crossings','pipeline':'transitions','loss':'mean_loss_db'}[section]:
            print(r['domain'],r['contrast'],r['mean'],r['ci_low'],r['ci_high'],r['lower'],r['higher'])

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--campaign',default='formal')
    p.add_argument('--out',type=Path,default=DATA/'Results')
    p.add_argument('sections',nargs='+',choices=['loss','pipeline','A','B','C','D_I','raw'])
    opt=p.parse_args()
    for sec in opt.sections:export(location(opt.campaign),ensure(opt.out),sec)
