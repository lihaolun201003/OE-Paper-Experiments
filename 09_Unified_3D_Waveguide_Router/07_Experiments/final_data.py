"""Export the actual final solutions and objective comparisons. Does not run a solver."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from wg import *
from design import *
from analysis import Experiment,subset
from effects import describe
import statistics as st,zipfile,argparse,math
def export(root,target):
    out=ensure(target)
    cfg=read(root/'protocol.json');seeds=cfg['seeds']
    exp=Experiment(root,out);exp.timings()
    measures='routed success_rate crossings transitions vertical_mm length_m mean_loss_db median_loss_db p95_loss_db p99_loss_db max_loss_db above_1_db above_1_5_db mean_propagation_db mean_planar_db mean_vertical_db mean_spatial_db mean_crossing_db short_s inclined through ordinary min_clearance_um min_radius_mm max_step_um violations unresolved unpriced_routes n_options n_edges solver_gap solver_s runtime_s'.split()
    records=[];byseed=[];channels=[];deltas=[];layouts=[];wide=[];summaries=[];arms=['D4','D5','D6','D7','D5t']
    for domain,ids in [('new',seeds),('frozen',[None])]:
        for s in ids:
            key0='frozen' if s==None else str(s)+'/fresh'
            d=root/key0;opts={}
            for a in arms:
                v=exp.board(key0,d/a,'selection',a)
                x=dict(domain=domain,arm=a,seed=s,**subset(v,measures+['worst_id','passed','optimal','budget','count_proved','geometry_sha256','file']))
                opts[a]=x;records.append(x)
                if domain!='new' or a!='D6':continue
                byseed.append(dict(seed=s,**subset(v,measures+['worst_id','passed','optimal','geometry_sha256','file'])))
                for t in rows(d/a/'channels.csv'):
                    channels.append(dict(seed=s,**subset(t,'route_id length_mm transitions vertical_mm max_step_um min_radius_mm crossing_incidence short_s inclined through ordinary propagation_db planar_db vertical_db spatial_db crossing_db loss_db devices geometry_id'.split())))
                for name in ['routes.json','channels.csv','validation.json','solver.json','chosen.csv']:
                    layouts.append((d/a/name,'A3_D6/'+str(s)+'/'+name))
            for a,b in [('D6','D5'),('D6','D4'),('D7','D6'),('D6','D5t')]:
                left,right=opts[a],opts[b]
                deltas.append(dict(domain=domain,seed=s,contrast=a+'-'+b,**{k:left[k]-right[k]for k in measures if k not in ('runtime_s','solver_s','solver_gap')and left[k]!=None and right[k]!=None}))
        for a in arms:
            arr=[x for x in records if x['domain']==domain and x['arm']==a]
            wide.append(dict(domain=domain,arm=a,n=len(arr),**{k:st.mean(x[k] for x in arr)for k in measures if all(x[k]!=None for x in arr)}))
    for k in measures:summaries.append(dict(metric=k,**describe([r[k]for r in byseed])))
    for stem,vals in [('A3_D6_by_seed',byseed),('A3_D6_summary',summaries),('A3_D6_channels',channels),('D4_D7_means',wide),('D4_D7_by_seed',records),('D4_D7_paired',deltas)]:table(out/(stem+'.csv'),vals)
    write(out/'manifest.json',dict(protocol=key(cfg),source=rel(root),seeds=seeds,paired_A=seeds,channels=len(channels),boards=len(byseed),utc=timestamp(),files={f.name:sha(f)for f in out.glob('*.csv')}))
    with zipfile.ZipFile(out/'A3_D6_layouts.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=4)as z:
        for f,k in layouts:z.write(f,k)
        for p in (NET,INP/'physics.json',root/'protocol.json',out/'A3_D6_by_seed.csv',out/'A3_D6_summary.csv',out/'A3_D6_channels.csv'):z.write(p,p.name)
    print(len(byseed),len(channels),len(records),wide[2])
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--campaign',default='formal');ap.add_argument('--out',type=Path,default=DATA/'Final')
    a=ap.parse_args();export(location(a.campaign),a.out)

