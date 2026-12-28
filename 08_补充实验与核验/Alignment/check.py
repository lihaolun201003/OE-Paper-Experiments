"""Independent intersections and admissibility on every assigned-label arm."""
from pathlib import Path as P
import sys
sys.path.insert(0,str(P(__file__).resolve().parents[1]/'scripts'))
from oe_data import *
from algorithm_stats import actual,chord
home=a/'Alignment'
def keys(rows):return {int(t['route_id']):int(t['target_layer']) for t in rows}
def parts(p):return {v['route_id']:v.get('parts',[])for v in geom(p)}
def check(path,seed,arm):
 d=path/'output';cfg=j(path/'input.json');cmd=j(path/'command.json')
 assert cmd['rc']==0 and cfg['assignment_seed']==seed and cfg['arm']==arm
 rows=c(d/'assignment_1024.csv');pri=HC/'04_initial_3d_and_e5_repair/nonc4_programme'/f'E3_family_pure_sa_seed{seed}'
 histrows=c(pri/'assignment_1024.csv')
 y0=keys(histrows);y1=keys(rows)
 assert y0=={int(k):v for k,v in cfg['original'].items()}
 assert y1=={int(k):v for k,v in cfg['used'].items()}
 assert Counter(y0.values())==Counter(y1.values()) and len(y0)==1024
 mutable={int(v['route_id']) for v in rows if not v['manual_group']}
 assert len(mutable)==656 and all(y0[i]==y1[i] for i in y0 if i not in mutable)
 edges,same=chord(rows);assert edges==114180
 old=parts(pri/'routes_l3d.json')
 new=parts(d/'routes_l3d.json')
 same_manual=sum(new[i]==old[i]for i in new if i not in mutable)
 route_set={k for k in new if new[k]}
 assert len(route_set)>=368
 met,events=actual(d/'routes_l3d.json',20)
 p=d/'validation.json';v=j(p)
 assert v['routes_file_sha256']==met['sha256'] and v['counts']['same_plane_crossings']==met['events'] and v['counts']['routed']==met['routed'] and v['counts']['same_plane_crossing_pairs']==met['pairs']
 stats=dict(seed=seed,arm=arm,permutation_seed=700000+seed,changes=sum(y0[i]!=y1[i]for i in y0),proxy=len(same),manual_exact=same_manual,identical_to_archived=sum(new[k]==old[k]for k in new),**met,geometry_pass=v['geometry_pass'],contract_pass=v['contract_pass'],validator_pass=v['validation_pass'],eligible=bool(v['validation_pass'] and met['routed']==1024 and met['max_delta_z_um']<=450.0001),min_3d_mm=v['min_3d_clearance_mm'],violations=v['violation_count'],wall_s=cmd['elapsed'],validation=ref(p),assignment=ref(d/'assignment_1024.csv'),plan=ref(path/'input.json'))
 return stats,events,route_set,mutable,same,new
def run():
 run_log('alignment')
 rows=[];paired=[];byline=[]
 for seed in j(home/'protocol.json')['seeds']:
  trials={arm:check(home/'runs'/f'{seed}_{arm}',seed,arm)for arm in ('shuffled','intact')}
  a0,a1=trials.values();cm=a0[2]&a1[2];m=a0[3];assert m==a1[3]
  assert all(a0[-1][i]==a1[-1][i] for i in a0[-1] if i not in m)
  common=cm&m
  for arm,(z,h,s,_,pred,_) in trials.items():
   def count(mask):return sum(n for (i,k),n in h.items()if i in mask and k in mask)
   z.update(common_n=len(cm),common_events=count(cm),common_movable=len(common),movable_events=count(common))
   rows.append(z)
   for pair in sorted(pred|set(h)):
    i,k=pair
    byline.append(dict(seed=seed,arm=arm,i=i,j=k,mutual=i in cm and k in cm,movable=i in m and k in m,predicted=pair in pred,events=h[pair]))
  z0,z1=a0[0],a1[0]
  paired.append(dict(seed=seed,n=len(cm),common_movable=len(common),shuffled_proxy=z0['proxy'],intact_proxy=z1['proxy'],shuffled_eligible=z0['eligible'],intact_eligible=z1['eligible'],shuffled_events=z0['common_events'],intact_events=z1['common_events'],difference=z1['common_events']-z0['common_events'],reduction=1-z1['common_events']/z0['common_events'],shuffled_movable_events=z0['movable_events'],intact_movable_events=z1['movable_events']))
  print(seed,paired[-1],flush=True)
 table('alignment.csv',rows);table('alignment_paired.csv',paired);table('alignment_pairs.csv.gz',byline)
if __name__=='__main__':run()
