"""Apply fixed completed-transaction rules to the 12 trials. Do not impute missing lengths."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from catalogue import *
from algorithm_stats import actual
path=a/'ArcCut'
run_log('arc_cut')
replay=path/sys.argv[1]
obs=[]
for t in c(q/'arc_runs.csv'):
 if t['levels']!='20':continue
 end=resolve(t['geometry']);p=end.parents[1]
 ledger=p/'strategy_stats.json'
 hist=j(ledger)['extra']['history_records']
 k,cut=('d56',24000) if t['group']=='primary' else ('wall',900)
 assert all(u[k]<=v[k]for u,v in zip(hist,hist[1:]))
 assert hist[-1][k]>cut>=hist[-2][k]
 mask=[v for v in hist if v[k]<=cut]
 last=mask[-1];expected=last['total']
 commits=sum(bool(v['accepted'])for v in mask)
 total=sum(bool(v['accepted'])for v in hist)
 terminal=sorted((p/'checkpoints').iterdir())[-1]
 assert int(terminal.name[-5:])==total and geom(terminal/end.name)==geom(end)
 assert j(p/'run_meta.json')['start_routes_sha256']==sha(M/'common_start_off/routes_l3d.json')
 if commits==total:
  route=end
  audit=p/'validation_final/validation.json'
  src='unchanged after cutoff'
 else:
  assert p.name=='c1_on_20261116' and commits==139 and total==140
  assert j(replay/'replay.json')['terminal_parts_matches']==1024
  route=replay/'139/routes_l3d.json';audit=replay/'validate139/validation.json'
  src='replayed commits 138 and 139'
 proof=j(audit)
 assert proof['validation_pass'] and proof['geometry_pass'] and proof['contract_pass']
 assert proof['routes_file_sha256']==sha(route)
 z,_=actual(route,20)
 assert z['routed']==1024 and z['events']==expected and z['max_delta_z_um']<=450.0001
 obs.append(dict(arm=t['arm'],group=t['group'],seed=t['seed'],metric=k,cap=cut,used=last[k],first_over=hist[-1][k],used_3d=last['r3d'],used_d56=last['d56'],wall_s=last['wall'],commits=commits,terminal_commits=total,terminal_count=t['events'],entry=src,validation=ref(audit),validation_sha256=sha(audit),log=ref(ledger),log_sha256=sha(ledger),checkpoint=ref(terminal/end.name),**z))
 print(t['arm'],t['seed'],k,expected,z['length_mm'],flush=True)
table('arc_cutoff.csv',obs)
data=pd.DataFrame(obs)
summary=[]
for which,sub in data.groupby('group',sort=False):
 T1=sub[sub.arm=='on'].set_index('seed');T0=sub[sub.arm=='off'].set_index('seed')
 for seed in list(T0.index)+['mean']:
  a1=T1.loc[seed] if seed!='mean' else T1.mean(numeric_only=True)
  a0=T0.loc[seed] if seed!='mean' else T0.mean(numeric_only=True)
  summary.append(dict(group=which,seed=seed,off=a0.events,on=a1.events,reduction=1-a1.events/a0.events,off_m=a0.length_mm/1000,on_m=a1.length_mm/1000,length_reduction=1-a1.length_mm/a0.length_mm))
table('arc_cutoff_pairs.csv',summary)
print(pd.DataFrame(summary).to_string(index=False))

