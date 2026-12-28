"""Audit archived native rerouting independently of report summaries."""
from algorithm_stats import *
def main():
 rec=[]
 for base,h in [(J/'native_3d_crossing_opt_1024',21),(J/'native_3d_joint_opt_1024',21),(H/'05_native3d_abc',20),(H/'06_native3d_def',20),(H/'07_g123',20)]:
  for p in sorted(base.rglob('routes_l3d.json')):
   if h==21 and not p.parent.name.startswith('experiment_'):continue
   stats,_=actual(p,h)
   u=dict(stack=h,group=base.name,arm=p.parent.name,**stats)
   if (p.parent/'summary.json').is_file():
    v=j(p.parent/'summary.json');u.update(summary_file=ref(p.parent/'summary.json'),original_count=v.get('final_crossings'),archived_validation=str(v.get('validation',{}))[:260])
   rec.append(u)
 p=J/'native_3d_crossing_opt_1024/experiment_B'
 summ=j(p/'summary.json');batch=j(p/'batch_result.json')['summary']
 v=next(row for row in rec if row['arm']=='experiment_B')
 assert summ['final_crossings']==batch['final_total']==v['events'] and summ['crossing_pairs']==v['pairs']
 table('native_recount.csv',rec)
 table('native_strategies.csv',[{k:v for k,v in z.items() if k!='statistics'} for z in j(p/'strategy_comparison.json')['strategies']+[batch]])
 print(pd.DataFrame(rec)[['stack','arm','events','pairs','routed','transitions','max_delta_z_um']].to_string(index=False))
if __name__=='__main__':run_log('native_recount');main()
