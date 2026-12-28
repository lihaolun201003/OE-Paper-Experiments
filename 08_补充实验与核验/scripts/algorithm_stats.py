"""Cross-check the full route sets, the chord proxy and all preset budgets at their native height count."""
from oe_data import *
from topology_recheck import cases,ds
from reprice import ports,board_metrics
from curve_metrics import route_metrics,intersections
p21={i:dict(v,interface_z_mm=float(v['interface_z_mm'])-.025) for i,v in ports.items()}
def actual(path,level):
 rr=geom(path);subset=[i for i in rr if i.get('parts')];layers=defaultdict(list)
 pose=ports if level==20 else p21
 assert set(x['route_id'] for x in rr)==set(pose) and len(rr)==1024
 details={x['route_id']:route_metrics(x,pose,layers) for x in subset}
 assert all((h+(325 if level==20 else 350))%50==0 and (-325 if level==20 else -350)<=h<=(625 if level==20 else 650) for h in layers)
 events=list(intersections(layers))
 hist=Counter((u,v) for h,u,v,*_ in events)
 failed=[x['route_id'] for x in rr if not x.get('parts')]
 return dict(routed=len(subset),failed=len(failed),failed_ids='|'.join(map(str,failed)),events=len(events),pairs=len(hist),repeat_events=len(events)-len(hist),transitions=sum(t['transitions'] for t in details.values()),length_mm=math.fsum(t['length_mm'] for t in details.values()),min_angle_deg=min((e[-1] for e in events),default=None),max_delta_z_um=max(abs(z) for i,z in height_steps(subset)),geometry=ref(path),sha256=sha(path)),hist
def perimeter(v,end):
 x,y=[float(v[end+'_'+k+'_mm']) for k in ['x','y']]
 return {'N':x,'E':300-y,'S':450-x,'W':450+y}[v[end+'_side']]
def chord(assign):
 for t in assign:
  v=ports[int(t['route_id'])]
  assert all(t[k]==v[k] for k in ['source_endpoint','target_endpoint']) and all(abs(float(t[k])-float(v[k]))<1.e-7 for k in ['source_x_mm','source_y_mm','target_x_mm','target_y_mm'])
 ends={int(r['route_id']):sorted([perimeter(r,'source'),perimeter(r,'target')]) for r in assign if not r['manual_group']}
 assert len(ends)==656
 edges=set()
 for (i,(a0,a1)),(k,(b0,b1)) in itertools.combinations(sorted(ends.items()),2):
  if (a0<b0<a1<b1) or (b0<a0<b1<a1):edges.add((i,k))
 h={int(i['route_id']):round(float(i['target_z_mm'])*1000) for i in assign}
 same={(i,k) for i,k in edges if h[i]==h[k]}
 return len(edges),same
def topology():
 records=[];details=[]
 for (tag,code),p in cases.items():
  assign=c(p/'assignment_1024.csv')
  seed=re.search('seed([0-9]+)',code)
  order=j(p/'assignment_plan.json').get('order','') if (p/'assignment_plan.json').exists() else ''
  n,same=chord(assign)
  z=dict(height=tag,case=code,order=order,seed=seed.group(1) if seed else '',chord_edges=n,proxy=len(same),assignment=ref(p/'assignment_1024.csv'),assignment_hash=sha(p/'assignment_1024.csv'))
  if (p/'routes_l3d.json').exists():
   y,hist=actual(p/'routes_l3d.json',int(tag[1:]))
   report=ds/(tag+'_'+code)/'validation.json';v=j(report)
   assert v['counts']['same_plane_crossings']==y['events'] and v['counts']['routed']==y['routed'] and v['counts']['same_plane_crossing_pairs']==y['pairs']
   assert v['routes_file_sha256']==y['sha256']
   z.update(**y,missing_proxy_pairs=len(same-set(hist)),extra_real_pairs=len(set(hist)-same),common_pairs=len(set(hist)&same),route_fraction=y['routed']/1024,geometry_pass=v['geometry_pass'],contract_pass=v['contract_pass'],reported_validation_pass=v['validation_pass'],whole_board_eligible=bool(v['validation_pass'] and y['routed']==1024 and y['max_delta_z_um']<=450),min_3d_mm=v['min_3d_clearance_mm'],violations=v['violation_count'],validation=ref(report))
   for pair in sorted(same|set(hist)):details.append(dict(stack=tag,case=code,i=pair[0],j=pair[1],colevel_chord=pair in same,events=hist[pair]))
   assert z['proxy']-z['missing_proxy_pairs']+z['extra_real_pairs']+z['repeat_events']==z['events']
   if 'E3_family_pure_sa' in code:assert z['proxy']==2273
  else:z.update(whole_board_eligible=False,note='Assignment only. No final routes_l3d.json in this archive entry.')
  print(tag,code,n,len(same),z.get('routed'),z.get('events'),flush=True)
  records.append(z)
 table('topology.csv',records);table('topology_by_pair.csv.gz',details)
def multi():
 paired=[];all0=[];checks=[]
 for levels,where in [(20,M),(21,R2/'experiments/G4_MULTI_ARC_ABLATION_FINAL_1024')]:
  records=c(where/'tables/runs.csv');assert len(records)==12
  for v in records:
   kind='primary' if v['tag'].startswith('c1_') else 'auxiliary'
   path=where/'runs'/v['arm']/v['tag']/'best_valid/routes_l3d.json'
   d,h=actual(path,levels)
   assert d['routed']==1024 and d['events']==int(v['final_crossings']) and d['pairs']==int(v['crossing_pairs']),(path,d,v['final_crossings'])
   hh=v.get('final_routes_sha256',v['routes_sha256'])
   assert hh==d['sha256'] and abs(d['length_mm']-float(v['total_length_mm']))<1e-4 and v['validator_pass']=='True'
   all0.append(dict(levels=levels,group=kind,arm=v['arm'],seed=int(v['seed']),start=int(v['start_crossings']),regions=int(v['multi_arc_regions']),d56=int(v['d56_candidate_evals']),spatial=int(v['route_3d_checks']),wall_s=float(v['wall_seconds']),verified=v['validator_pass'],**d))
 x=pd.DataFrame(all0)
 table('arc_runs.csv',all0)
 for (n,g,seed),v in x.groupby(['levels','group','seed']):
  off=v[v.arm=='off'].iloc[0];on=v[v.arm=='on'].iloc[0]
  assert off.regions==0 and off.start==on.start
  paired.append(dict(levels=n,group=g,seed=seed,off=off.events,on=on.events,delta=on.events-off.events,off_length_mm=off.length_mm,on_length_mm=on.length_mm,delta_mm=on.length_mm-off.length_mm,event_pct=100*(1-on.events/off.events),length_pct=100*(1-on.length_mm/off.length_mm)))
 table('arc_pairs.csv',paired);x=pd.DataFrame(paired)
 for (n,g),z in x.groupby(['levels','group']):
  checks.append(dict(levels=n,group=g,counter='verified terminal',n_pairs=len(z),off=z.off.mean(),on=z.on.mean(),relative_drop=1-z.on.mean()/z.off.mean(),mean_of_drops=z.event_pct.mean()/100,off_m=z.off_length_mm.mean()*.001,on_m=z.on_length_mm.mean()*.001,length_drop=1-z.on_length_mm.mean()/z.off_length_mm.mean(),mean_length_drop=z.length_pct.mean()/100))
 for (kind,field),z in df(f/'geo_budget_checks.csv').groupby(['group','counter']):
  assert (z.last_counter<=z.threshold).all() and ((z.next_counter>z.threshold)|(z.next_counter.isna()&(z.last_counter==z.threshold))).all()
  off=z[z.arm=='OFF'].sort_values('seed').events.to_numpy()
  on=z[z.arm=='ON'].sort_values('seed').events.to_numpy()
  checks.append(dict(levels=20,group=kind,counter='log only '+field,n_pairs=len(off),off=off.mean(),on=on.mean(),relative_drop=1-on.mean()/off.mean(),mean_of_drops=(1-on/off).mean()/1.))
 table('arc_aggregate.csv',checks)
 print(pd.DataFrame(checks).round(7).to_string(index=False),flush=True)
def cold():
 checks=[]
 for x in [a/'P0/cold',a/'P1/runs']:
  for d in c(x/'runs.csv'):
   path=x/d['run']/'routes.json'
   met,_,ev=board_metrics(geom(path),ports)
   assert met['routed']==1024 and met['transitions']==int(d['lifts']) and met['same_height_events']==0 and abs(met['length_mm']-float(d['length_mm']))<.00001 and sha(path)==d['geometry_sha256']
   val=j(path.parent/'validation.json')
   assert val['passed'] and not val['unresolved'] and not val['violations'] and val['max_height_change_um']<=450.00001
   assert len(val['used_levels_um'])<=val['allowed_levels'] and val['matched_port_poses']==2048
   checks.append(dict(branch=x.parent.name,run=d['run'],levels=val['allowed_levels'],used=len(val['used_levels_um']),**met,validation_pass=True,sha256=sha(path),geometry=ref(path)))
 table('double_geometry.csv',checks)
 g=df(a/'P1/runs/runs.csv')
 rows=[]
 for s,ff in g.groupby('start_seed',sort=False):
  assert ff.start_board_sha256.nunique()==ff.start_moves_sha256.nunique()==ff.search_seed.nunique()==1
  assert (ff.calls==4800).all() and ff.passed.all()
  v=ff.set_index('arm').gain
  rows.append(dict(seed=s,replica=ff.search_seed.iloc[0],baseline=ff.start_lifts.iloc[0],**v.to_dict(),xy_given_single=v.XYZ1-v.Z1,xy_given_group=v.XYZG-v.ZG,group_given_z=v.ZG-v.Z1,group_given_xyz=v.XYZG-v.XYZ1,difference_of_differences=v.XYZG-v.ZG-v.XYZ1+v.Z1))
 table('factor_contrasts.csv',rows)
 print(pd.DataFrame(rows).to_string(index=False))
if __name__=='__main__':
 run_log('algorithm_stats');topology();multi();cold()
