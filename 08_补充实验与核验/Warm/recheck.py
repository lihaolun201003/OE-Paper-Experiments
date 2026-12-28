"""Preserve raw attempts. The old manual_group metadata in this archived layout must be checked against the archive in addition to all physical IDs against the connectivity CSV."""
from pathlib import Path
import sys
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'scripts'))
from reprice import *
from curve_metrics import route_metrics,intersections
def main(folder):
 summary=[];details=[]
 for row in c(folder/'runs.csv'):
  d=folder/row['run']
  assert r(d/'failure.log').rstrip().endswith('AssertionError') and 'ValueError: net identity' in r(d/'check.log')
  target=d/'routes.json';v0=sha(target)
  cmd=[sys.executable,'-B',str(here/'warmcheck.py'),str(target),'20']
  with (d/'warmcheck.log').open('wb') as g:rc=subprocess.call(cmd,cwd=d,stdout=g,stderr=subprocess.STDOUT)
  dump(d/'warmcheck.json',dict(cmd=cmd,cwd=str(d),returncode=rc,checker_sha=sha(here/'warmcheck.py'),input_sha=v0))
  assert not rc
  vk=j(d/'validation.json');rr=geom(target)
  assert vk['passed'] and v0==vk['geometry_sha256']
  stats=c(d/'changes.csv');ev=c(d/'calls.csv')
  assert len(ev)==2048 and len(stats)==1024
  vm,sts,events=board_metrics(rr,ports)
  assert not events and vm['transitions']==vk['lifts'] and vm['routed']==1024 and sum(int(x['lifts']) for x in stats)==vk['lifts']
  assert abs(vm['length_mm']-vk['length_mm'])<1e-4
  detail,_=charging(rr,sts,events,'fund')
  for u in detail:details.append(dict(run=row['run'],**u))
  loss=[t['total_db'] for t in detail if t['total_db'] is not None]
  row.update(calls=len(ev),eligible=sum(int(x['eligible']) for x in ev),**{k:sum(int(t[k]) for t in stats) for k in ['changed','return_changed','projection_changed']},**{k:vk[k] for k in ['passed','routed','missing','crossings','violations','unresolved','lifts','length_mm','total_abs_dz_mm','max_height_change_um','min_3d_radius_mm','flat_routes','max_lifts','geometry_sha256']},gain=8204-vk['lifts'],priced=len(loss),nominal_mean_db=np.mean(loss) if len(loss)==1024 else None,geometry=ref(target))
  summary.append(row)
  print(row['run'],vk['lifts'],row['projection_changed'],row['priced'],flush=True)
 table('warm_results.csv',summary);table('warm_pricing.csv.gz',details)
 comp=[]
 for seed in j(here/'protocol.json')['seeds']:
  d={row['arm']:row['lifts'] for row in summary if int(row['seed'])==seed}
  comp.append(dict(seed=seed,start=8204,**d,vertical_free=8204-d['ZU'],xy_if_frozen=d['ZF']-d['XYZF'],xy_if_free=d['ZU']-d['XYZU'],unlock_if_z=d['ZF']-d['ZU'],unlock_if_xy=d['XYZF']-d['XYZU']))
 table('warm_effects.csv',comp);print(comp)
 data=[]
 for row in c(a/'FirstPass/runs/runs.csv'):
  d=a/'FirstPass/runs'/row['run']
  geo=d/'partial.json';layers=defaultdict(list);rs=geom(geo)
  stats={z['route_id']:route_metrics(z,ports,layers) for z in rs};events=list(intersections(layers))
  assert not events and len(stats)==len(rs)==int(row['routed']) and sum(v['transitions'] for v in stats.values())==int(row['lifts'])
  assert sha(geo)==row['geometry_sha256'] and set(ports)-set(stats)==set(j(d/'validation.json')['missing_ids'])
  data.append(dict(**row,independent_events=len(events),independent_count=len(stats),geometry=ref(geo)))
 table('firstpass_results.csv',data)
if __name__=='__main__':
 run_log('warmcheck');main(P(sys.argv[1]).resolve() if len(sys.argv)>1 else here/'runs')
