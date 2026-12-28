"""Recheck required hard physics, integer selector cutoffs and full channel prices before giving an arm admissible status."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from reprice import *
sys.path.insert(0,str(w/'topo/four_side_1024/fanout1024/xyzrouter/g7'))
import frozen
here=a/'Selectors'
def verify():
 records=[];paired=[];channels=[];checks=[]
 opt=df(here/'options.csv');z=df(here/'selection.csv')
 ch=df(here/'channels.csv.gz').set_index(['tag','route_id']).sort_index()
 for v in z.to_dict('records'):
  tag=v['tag'];p=here/'runs'/tag;row=dict(**v)
  if not v['feasible']:
   assert v['arm']=='H' and v['fixed_bad_angles']+v['both_bad_angles']>0
   records.append(dict(**row,admissible=False,decision='No feasible state in this screened neighborhood'));continue
  enabled=set(j(p/'enabled.json'));kk=opt[(opt.start==v['start'])&opt.usable];assert len(kk)==v['screened']
  assert enabled<=set(kk.route_id)
  regret=0
  for u in kk.itertuples():
   def score(m):
    x=(int(getattr(u,m+'_events')),int(getattr(u,m+'_ndb')))
    if v['arm']!='N':x=x[::-1]
    return x
   ok=['old','new']
   if v['arm']=='H':ok=[m for m in ok if getattr(u,m+'_lt45')==0]
   chosen='new' if u.route_id in enabled else 'old'
   assert chosen in ok and score(chosen)==min(score(m) for m in ok)
   if len(ok)>1 and score('old')==score('new'):assert chosen=='old'
  pol=tag.startswith('V_')
  doc=j(p/'xyz/validation.json');ang=j(p/'angle/g5_angle_validation.json')['summary']
  assert sha(p/'routes_l3d.json')==doc['routes_file_sha256']==v['sha256']
  assert doc['counts']['routed']==1024 and doc['counts']['failed']==0
  assert doc['counts']['same_plane_crossings']==v['same_height_events']==ang['total_crossings']
  assert doc['counts']['same_plane_crossing_pairs']==v['unordered_pairs']==ang['unique_route_pairs']
  assert abs(ang['min_angle_deg']-v['min_angle_deg'])<1e-6 and ang['n_lt_45']==v['below45']
  assert ang['n_lt_5']==0 and ang['clearance_violation_count']==ang['overlap_event_count']==ang['endpoint_touch_count']==0
  if v['arm']=='H':assert ang['n_lt_45']==0
  rr=geom(p/'routes_l3d.json')
  angles=c(p/'angle/g5_crossing_angles.csv')
  arr=np.array([float(u['angle_deg']) for u in angles])
  cost=np.interp(arr,*zip(*nodes['fund']))
  current=np.zeros(1025)
  for k in ['route_a','route_b']:np.add.at(current,np.array([int(u[k]) for u in angles]),cost)
  errs=abs(current[1:]-ch.loc[tag].crossing_db.values)
  assert max(errs)<1e-6
  gate=True
  if pol:
   radius=j(here/'radius'/tag/'validation.json')
   assert radius['routes_sha256']==v['sha256']
   gate=radius['supplementary_pass'] and radius['summary']['checks_passed']==11 and radius['summary']['same_plane_crossings']==v['same_height_events']
   assert doc['violation_kinds']=={'flat_arc_radius_not_r15':v['non_R15_arcs']}
  if tag.startswith('G7r'):
   freeze=frozen.verify_payload(rr,frozen.build_manifest(geom(a/'Angle/runs/G7/routes_l3d.json')))
   dump(p/'frozen_geometry.json',freeze)
   gate=gate and freeze['pass']
  ok=(doc['validation_pass'] or pol) and gate and v['over_450']==0 and v['unpriced_routes']==0 and v['min_angle_deg']>=5
  row.update(validator_raw=doc['validation_pass'],R15_equality_violations=doc['violation_kinds'].get('flat_arc_radius_not_r15',0),supplement=gate,min_3d_mm=doc['counts']['min_3d_clearance_mm'],min_R_mm=doc['counts']['min_flat_arc_radius_mm'],max_angular_repricing_difference_db=max(errs),admissible=ok,decision='Accepted R>=15 mm' if ok else 'Rejected')
  checks.append(dict(tag=tag,legal=ok,raw=doc['validation_pass'],frozen=gate,meets_45=ang['n_lt_45']==0));records.append(row)
 table('selector_results.csv',records)
 ok=pd.DataFrame(records);print(pd.DataFrame(checks).to_string(index=False))
 for k,group in ok[ok.admissible].groupby('start'):
  zz=group.set_index('arm')
  for i,l in [('N','M'),('M','H')]:
   if i not in zz.index or l not in zz.index:continue
   x,y=zz.loc[i],zz.loc[l]
   change=ch.loc[y.tag].total_db-ch.loc[x.tag].total_db
   assert abs(change.mean()-y.mean_db+x.mean_db)<1e-10
   paired.append(dict(start=k,before=x.tag,after=y.tag,options=len(opt[(opt.start==k)&opt.usable]),improved=(change< -1e-9).sum(),worse=(change>1.e-9).sum(),tie=(change.abs()<=1.e-9).sum(),**{'delta_'+key:y[key]-x[key] for key in ['same_height_events','below45','mean_db','P95_db','P99_db','max_db','length_mm','transitions','crossing_db','prop_db','planar_db','vertical_db']}))
   channels.extend([dict(before=x.tag,after=y.tag,route_id=ix,delta_db=u) for ix,u in change.items()])
 table('selector_deltas.csv',paired);table('selector_channel_deltas.csv.gz',channels)
 print(pd.DataFrame(paired)[['before','after','delta_same_height_events','delta_mean_db','delta_max_db','improved','worse']].to_string(index=False))
if __name__=='__main__':run_log('verify_selector');verify()
