"""Retain unmatched attempts as historical evidence, never an equal-budget contrast."""
from oe_data import *
def pairs(path):
 recs=c(path)
 def port(row,k):return (row[k+'_connector'],row[k+'_channel'])
 return {tuple(sorted((port(x,'source'),port(x,'target')))) for x in recs}
def netlists():
 rows=[]
 for k,p in [('primary',raw),('submission',b/'connections.csv'),('legacy',loc/'inputs/connectivity_1024.csv'),('P0',a/'P0/input/connectivity_1024.csv')]:
  ps=pairs(p);rows.append(dict(scope=k,path=ref(p),sha256=sha(p),unordered_pairs=len(ps),same_as_primary=len(ps & pairs(raw)),endpoints=len(set(itertools.chain.from_iterable(ps)))))
 assert sha(raw)==sha(b/'connections.csv')==sha(a/'P0/input/connectivity_1024.csv')
 table('connections_audit.csv',rows);print(rows)
def ablations():
 data=[]
 for p in sorted(Z.glob('0[1-6]*')):
  con=j(p/'config.json'); u=j(p/'manual_u_changes.json')['changes']; res=j(p/'summary.json'); bud=j(p/'budget_ledger.json')
  data.append(dict(height=20,arm=con['arm'],group='independent',seed=con['seed'],start=con['start_crossings'],start_sha256=con['start_routes_sha256'],events=res['crossings'],pairs=res['crossing_pairs'],length_mm=res['total_length_mm'],manual_changes=sum(int(t['geometry_changed'] or t['old_layer']!=t['new_layer']) for t in u),manual_count=len(u),**{k:bud.get(k) for k in ['route_3d_checks','d56_candidate_evals','transactions','wall_seconds']},source=ref(p/'config.json'),sha256=sha(p/'config.json')))
 p=R1/'g4_xyz_joint_1024/experiment_matrix.csv'
 for t in c(p):
  data.append(dict(height=21,arm=t['arm'],group=t['class'],seed=t['seed'],start=t['start_crossings'],start_sha256=t['start_sha256'],events=t['final_crossings'],pairs=t['crossing_pairs'],length_mm=t['total_length_mm'],manual_changes=t['manual_changed'],manual_count=t['manual_routes'],**{k:t[k] for k in ['route_3d_checks','d56_candidate_evals','transactions','wall_seconds']},source=ref(p),sha256=sha(p)))
 table('rerouting_history.csv',data)
 print(pd.DataFrame(data).iloc[:12][['height','arm','start','events','manual_changes','d56_candidate_evals','route_3d_checks','wall_seconds']].to_string(index=False))
if __name__=='__main__':run_log('route_history');netlists();ablations()
