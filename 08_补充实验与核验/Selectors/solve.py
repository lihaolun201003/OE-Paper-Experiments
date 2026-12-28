"""Exact additive selection on a screened set of independent binary route choices."""
import sys,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from reprice import *
from curve_metrics import route_metrics,intersections
here=a/'Selectors'
def prepare(name):
 label={'G6':'G6r','G7':'G7r','variable_radius':'V','G4':'G4'}[name]
 inp=a/'Angle/runs'/name if name!='variable_radius' else L/'07_final_validation/baseline_variable_radius'
 bank=L/'04_joint_geometry_optimization'/(name+'_bank.json')
 audit=L/'07_final_validation'/('all_options_'+name)/'engineering/validation.json'
 payload=j(inp/'routes_l3d.json')
 base={t['route_id']:t for t in payload['routes']}
 opts={m['id']:m['route'] for m in j(bank)['moves']}
 assert len(opts)==j(bank)['selected']
 bad={int(v[k]) for v in j(audit)['violations'] if v['kind']!='flat_arc_radius_not_r15' for k in ('route_id','other_route') if v.get(k)}
 dump(here/(label+'_inputs.json'),dict(spec=sha(here/'protocol.json'),seed=j(bank)['seed'],files={ref(p):sha(p) for p in [bank,audit,inp/'routes_l3d.json',b/'connections.csv',b/'device_library.csv.gz',b/'crossing_nodes.csv',sp/'01_geometry_extraction/planar_domains.csv']}))
 reasons={};cost={};segs={};xrefs=[]
 for k,book in enumerate([base,opts]):
  for rid,t in book.items():
   try:
    assert t['route_id']==rid
    ll=defaultdict(list)
    m=route_metrics(t,ports,ll,False)
    assert all(-325<=h<=625 and (h+325)%50==0 for h in ll)
    ids=budget_models(t)
    intrinsic=.005*m['length_mm']+math.fsum(float(lib[v]['fund_db']) for kind,v in ids)
    cost[k,rid]=intrinsic
    segs[k,rid]=ll
   except Exception as e:
    if not k:raise
    reasons[rid]=repr(e)
   if k and (rid in bad or rid in (986,995)):reasons[rid]='excluded by project validation or reserved repair'
   if k and name=='G7' and rid not in reasons:
    assert t['target_z_mm']==base[rid]['target_z_mm']
    def parts(s):return [{k:v for k,v in i.items() if k!='tag'} for i in s['parts'] if i['kind']!='flat']
    assert parts(t)==parts(base[rid])
 def events(enabled):
  ll=defaultdict(list)
  for rid in base:
   for k,v in segs[int(rid in enabled),rid].items():ll[k].extend(v)
  return sorted(intersections(ll))
 before=events(set())
 def select_rid(ev,idx):return [z for z in ev if idx==z[1] or idx==z[2]]
 # Check all 4 pair combinations. For two different IDs at least one bit differs.
 def check_all(movers):
  moving=set(movers)
  after=events(moving)
  drop={}
  tests=[(set(),before),(moving,after)]
  for power in range(max(moving,default=0).bit_length()):
   subset={i for i in moving if i & (1<<power)}
   tests.extend((s,events(s)) for s in [subset,moving-subset])
  for mask,es in tests:
   for h,i,l,x,y,angle in es:
    if i in moving and l in moving:
     drop[i]=drop[l]='event between two mutable nets'
    if angle<5-1.e-7:
     for ix in (i,l):
      if ix in mask:drop[ix]='sub-5 deg'
  return after,drop
 moving=set(opts)-set(reasons)
 after,drop=check_all(moving)
 reasons.update(drop);moving-=set(drop)
 if drop:after=events(moving)
 assert all(not(i in moving and l in moving) for h,i,l,*_ in before+after)
 assert len(moving)>0
 def size(es,rid,k):
  values=select_rid(es,rid);angs=[v[-1] for v in values]
  charge=math.fsum(np.interp(angs,*zip(*nodes['fund'])))
  return len(angs),round((cost[k,rid]+2*charge)*1.e9),sum(x<45 for x in angs)
 optscores={}
 for i in sorted(opts):
  row=dict(start=label,route_id=i,route_hash=orig.digest(opts[i]),usable=i in moving,exclusion=reasons.get(i,''))
  if i in moving:
   old=size(before,i,0);new=size(after,i,1);optscores[i]=[old,new]
   row.update(old_events=old[0],new_events=new[0],old_ndb=old[1],new_ndb=new[1],old_lt45=old[2],new_lt45=new[2])
  xrefs.append(row)
 frozen45=[v for v in before if v[1] not in moving and v[2] not in moving and v[-1]<45]
 impossible=[i for i in moving if all(k[2] for k in optscores[i])]
 dump(here/(label+'_witnesses.json'),dict(frozen_events_below_45=frozen45,both_states_below_45=impossible))
 print(label,'options',len(opts),'retained',len(moving),Counter(reasons.values()),flush=True)
 outputs=[];persistent=[]
 intrinsic=sum(cost[0,i] for i in base)
 full_baseline=intrinsic+2*sum(np.interp([v[-1] for v in before],*zip(*nodes['fund'])))
 for arm in ['N','M','H']:
  tag=label+'_'+arm
  row=dict(tag=tag,start=label,arm=arm,bank=len(opts),screened=len(moving),fixed_bad_angles=len(frozen45),both_bad_angles=len(impossible),baseline_mean_db=full_baseline/1024)
  if arm=='H' and (frozen45 or impossible):
   outputs.append(dict(**row,feasible=False,reason='immutable or both alternatives below 45 degrees'));continue
  enabled=set()
  for rid,v in optscores.items():
   def key(k):
    e,c,bad=v[k]
    return (e,c,k) if arm=='N' else (int(bool(bad)) if arm=='H' else 0,c,e,k)
   if key(1)<key(0):enabled.add(rid)
  doc={k:v for k,v in payload.items() if k!='routes' and k not in ['note','joint_repair_history']}
  doc.update(label=tag,experiment='paired-v3',parent=ref(inp/'routes_l3d.json'),routes=[opts[i] if i in enabled else base[i] for i in sorted(base)])
  dest=here/'runs'/tag
  path=dest/'routes_l3d.json'
  dump(path,doc);dump(dest/'enabled.json',sorted(enabled))
  assign=c(inp/'assignment_1024.csv')
  for v in assign:
   t=doc['routes'][int(v['route_id'])-1]
   for k in ('target_layer','target_plane_label','target_z_mm','needs_transition'):v[k]=t[k]
   v['direction']='direct' if t.get('direct') else ('up' if t['target_z_mm']>t['start_z_mm'] else 'down')
  table(dest/'assignment_1024.csv',assign)
  for extra in ['layer_planes.json','physical_layer_stack.json','process_rules.json']:shutil.copy2(inp/extra,dest/extra)
  rr=geom(path);gm,m,ev=board_metrics(rr,ports)
  expect=len(before)+sum(optscores[v][1][0]-optscores[v][0][0] for v in enabled)
  pred=full_baseline+sum(optscores[v][1][1]-optscores[v][0][1] for v in enabled)*1.e-9
  detail,_=charging(rr,m,ev,'fund')
  price=summary(detail)
  assert expect==len(ev) and abs(pred-1024*price['mean_db'])<(len(enabled)+1)*1.1e-9
  assert price['unpriced_routes']==0 and gm['min_angle_deg']>=(45 if arm=='H' else 5)
  persistent.extend(dict(tag=tag,**x) for x in detail)
  outputs.append(dict(**row,feasible=True,reason='',enabled=len(enabled),**gm,below45=sum(x[-1]<45 for x in ev),**meta(rr),**price,additivity_error_ndb=(1024*price['mean_db']-pred)*1e9,sha256=sha(path),geometry=ref(path)))
 return xrefs,outputs,persistent
if __name__=='__main__':
 run_log('paired_v3')
 changes=[];results=[];channels=[]
 for tag in ['G4','variable_radius','G6','G7']:
  t,r0,e=prepare(tag)
  changes.extend(t);results.extend(r0);channels.extend(e)
  table(here/'options.csv',changes);table(here/'selection.csv',results);table(here/'channels.csv.gz',channels)
 print(pd.DataFrame(results)[['tag','feasible','enabled','same_height_events','below45','mean_db','max_db']].to_string(index=False))
