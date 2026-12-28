"""Geometry-first re-pricing. Exact tabulated planar and discrete elevation geometry. No imputation outside the library."""
from oe_data import *
sys.path.insert(0,str(b.resolve()))
import replay as orig
from curve_metrics import board_metrics
ports=orig.table_of_ports()
assert sha(raw)==sha(b/'connections.csv')
scopes=['fund','guided']
lib={i['id']:i for i in c(b/'device_library.csv.gz')}
arc_keys={tuple(map(tuple,json.loads(x['sequence']))):x['group_id'] for x in c(sp/'01_geometry_extraction/planar_domains.csv')}
recipes={z['route_hash']:z for z in c(b/'recipes.csv.gz')}
nodes={sc:sorted([(float(v['angle_deg']),float(v['through_db'])) for v in c(b/'crossing_nodes.csv') if v['scope']==sc]) for sc in scopes}
assert all(len(z)==75 for z in nodes.values())
def arcs(t):
 for u in t['parts']:
  if u['kind']=='flat':
   for isarc,sub in itertools.groupby(u['primitives'],key=lambda x:x['kind']=='arc'):
    if not isarc:continue
    g=[]
    for z in sub:
     k=math.copysign(1,z['sweep'])/z['radius'];L=abs(z['sweep'])*z['radius']
     if g and abs(k-g[-1][1])<1e-13:g[-1][0]+=L
     else:g.append([L,k])
    yield tuple((round(u,9),round(k*math.copysign(1,g[0][1]),12)) for u,k in g)
def budget_models(t):
 pa=[arc_keys.get(k,'absent_arc') for k in arcs(t)]
 ids=[('planar',p) for p in pa]
 for x in t['parts']:
  if x['kind']=='transition':
   dz=round(abs(x['z0']-x['z1'])*1000)
   ids.append(('vertical','V'+str(dz) if abs(x['radius_mm']-15)<1.e-6 else 'unknown_R'))
 if any(x['kind'] not in ('flat','transition') for x in t['parts']):
  hh=orig.digest(t);detail=recipes[hh]
  assert json.loads(detail['planar_ids'])==pa
  ids.extend(('spatial',k) for kind,k in json.loads(detail['special']))
 return ids
def charging(rr,data,events,scope,save_events=False):
 events=sorted(events)
 ang=np.array([z[-1] for z in events])
 assert (ang>=5-1e-6).all() and (ang<=90+1e-6).all()
 charge=np.interp(ang,*zip(*nodes[scope]))
 loss=np.zeros(1025)
 for col in (1,2):np.add.at(loss,np.array([e[col] for e in events],dtype=int),charge)
 assert abs(loss.sum()-2*sum(charge))<1e-8
 d=[]
 for t in rr:
  i=t['route_id'];v=data[i]
  row=dict(route_id=i,scope=scope,length_mm=v['length_mm'],transitions=v['transitions'],events=v['crossing_incidence'],prop_db=.005*v['length_mm'],planar_db=0.,vertical_db=0.,spatial_db=0.,crossing_db=loss[i])
  ids=budget_models(t);omitted=[];flags=[]
  for kind,k in ids:
   if k not in lib or not lib[k][scope+'_db']:omitted.append(k);continue
   row[kind+'_db']+=float(lib[k][scope+'_db'])
   flags.append(lib[k][scope+'_status'])
  row.update(unsupported='|'.join(omitted),status='|'.join(sorted(set(flags))))
  for kind,k in ids:
   if k in omitted:row[kind+'_db']=None
  row['total_db']=None if omitted else math.fsum(row[c] for c in ['prop_db','planar_db','vertical_db','spatial_db','crossing_db'])
  d.append(row)
 d=sorted(d,key=lambda x:x['route_id'])
 return d,charge
def summary(d):
 data=pd.DataFrame(d)
 z=data.total_db.dropna().astype(float)
 record=dict(unpriced_routes=1024-len(z),unconverged=data.status.str.contains('unconverged').sum(),unresolved=data.status.str.contains('unresolved').sum())
 for k in ['prop_db','planar_db','vertical_db','spatial_db','crossing_db']:
  record[k]=data[k].mean() if not data[k].isna().any() else None
 if len(z)==1024:
  record.update(mean_db=z.mean(),median_db=z.median(),P95_db=z.quantile(.95),P99_db=z.quantile(.99),max_db=z.max(),worst_id=int(z.idxmax())+1,ge_1_4=int((z>=1.4).sum()),ge_1_5=int((z>=1.5).sum()),ge_2=int((z>=2).sum()),mean_transmission=np.mean(10**(-z/10)))
 return record
def meta(rr):
 over=[(k,h) for k,h in height_steps(rr) if abs(h)>450.00001]
 return dict(max_step_um=max(abs(h) for k,h in height_steps(rr)),over_450=len(over),over_ids=' '.join(map(str,sorted({k for k,h in over}))))
def evaluate_main():
 run_log('reprice')
 sel=sp/'11_loss_aware_milp'
 sources={n:b/(n+'.json.gz') for n in ['G4','G5','G6','G7','V','Z8204','O0','O2']}
 sources.update({n+'r':a/'Angle/runs'/n/'routes_l3d.json' for n in ['G5','G6','G7']})
 sources.update({n:sel/n/'routes_ramp.json' for n in ['O1','O3','O4','O5','O6','O7','E1','E2','E3','E4','E7','R0']})
 outrows=[];channels=[];allevents=[];failures=[];hashes=[]
 archived=df(b/'channel_budget.csv.gz')
 # Use full-precision analytic angles on repair boards. On archived boards also replay their original event rounding for exact retrieval.
 old=df(b/'crossing_events.csv.gz').replace({'scheme':{'variable_radius':'V'}})
 for n,p in sources.items():
  rr=geom(p);z=meta(rr)
  gm,details,events=board_metrics(rr,ports,allow_legacy_700=n in ('G5','G6','G7'))
  assert gm['routed']==1024 and z['over_450']==(4 if n in ('G5','G6','G7') else 0)
  if n.endswith('r') or n=='G4':
   val=a/'Angle/runs'/n[:2]
   assert j(val/'xyz/validation.json')['validation_pass']
   ver=c(val/'angle/g5_crossing_angles.csv')
   key=lambda i,jj,x,y:(min(i,jj),max(i,jj),round(float(x),4),round(float(y),4))
   assert len(ver)==len(events)
   ref1=sorted((min(int(t['route_a']),int(t['route_b'])),max(int(t['route_a']),int(t['route_b'])),float(t['angle_deg'])) for t in ver)
   new=sorted((min(i,jj),max(i,jj),deg) for z0,i,jj,x,y,deg in events)
   assert np.max(abs(np.array(new)-np.array(ref1)))<2.e-5
  if p.parent.parent==sel:
   cert=j(p.parent/'validation.json')
   assert cert['experimental_geometry_pass'] and cert['board_sha256']==sha(p)
  for sc in scopes:
   detail,charge=charging(rr,details,events,sc)
   record=summary(detail)
   assert record['unpriced_routes']==0,(n,sc,record)
   source=archived[(archived.board==n)&(archived.scope==sc)].sort_values('route_id')
   if len(source):
    err=max(abs(np.array([x['total_db'] for x in detail])-source.total_db.values))
    assert err<5e-6,(n,sc,err)
    record.update(max_reextracted_rounding_db=err)
    # Preserve the frozen published angle precisions for historical comparisons.
    for v,rec in zip(detail,source.itertuples()):
     assert v['route_id']==rec.route_id
     for k,fv in [('prop_db',rec.propagation_db),('planar_db',rec.planar_bend_db),('vertical_db',rec.vertical_transition_db),('spatial_db',rec.skew_turn_db+rec.long_ramp_db+rec.through_ramp_db)]:
      assert abs(v[k]-fv)<2e-8,(n,k,v[k],fv)
    prev=old[old.scheme==n]
    if len(prev):
     curr=np.zeros(1025);cost=np.interp(prev.angle_deg,*zip(*nodes[sc]))
     for arm in ['route_a','route_b']:np.add.at(curr,prev[arm].to_numpy(int),cost)
     for v,rec in zip(detail,source.itertuples()):
      v['total_db']=v['total_db']-v['crossing_db']+curr[v['route_id']];v['crossing_db']=curr[v['route_id']]
      assert abs(v['total_db']-rec.total_db)<1e-9
     record.update(summary(detail))
   if n.endswith('r'):
    for event,price in zip(sorted(events),charge):
     z0,i,jj,x,y,ang=event;allevents.append(dict(board=n,scope=sc,route_a=i,route_b=jj,x_mm=x,y_mm=y,z_um=z0,angle_deg=ang,arm_db=price))
   channels.extend(dict(board=n,**v) for v in detail)
   outrows.append(dict(board=n,scope=sc,**gm,**z,**record,below_20=sum(t[-1]<20 for t in events),below_45=sum(t[-1]<45 for t in events),mean_arm_mdb=(record['crossing_db']*1024*1000/(2*len(events)) if events else None),geometry=ref(p),sha256=sha(p)))
   for t in rr:
    if sc=='fund':hashes.append(dict(board=n,route_id=t['route_id'],geometry=orig.digest(t['parts']),full_route=orig.digest(t)))
  print(n,gm['same_height_events'],z['max_step_um'],round(outrows[-2]['mean_db'],9),flush=True)
 table('boards.csv',outrows);table('channels.csv.gz',channels);table('geometry_ids.csv.gz',hashes);table('repaired_events.csv.gz',allevents)
def one(item):
 idx,p=item;rr=geom(p);d=meta(rr)
 record=dict(geometry=ref(p),sha256=sha(p),**d)
 try:
  gm,metrics,ev=board_metrics(rr,ports,allow_legacy_700=True)
  record.update(gm)
  raw,cost=charging(rr,metrics,ev,'fund')
  record.update(summary(raw))
  record['below_45']=sum(t[-1]<45 for t in ev)
  record['missing']=str(Counter(x['unsupported'] for x in raw if x['unsupported']))
  table('repriced/'+str(idx)+'.csv.gz',raw)
  record['geometric_lower_db']=math.fsum(sum(t[k] or 0 for k in ('prop_db','vertical_db','spatial_db','planar_db','crossing_db')) for t in raw)/1024
  record['missing_ids']='|'.join(str(v['route_id']) for v in raw if v['unsupported'])
 except Exception as why:
  record['error']=str(why);record['trace']=traceback.format_exc()[-440:]
 return record
def campaign_scan():
 import concurrent.futures
 run_log('campaign')
 records=c(L/'comparison.csv')
 paths=list(dict.fromkeys(L/x['geometry'] for x in records)); data=[]
 with concurrent.futures.ProcessPoolExecutor(3) as pool:
  for i,d in enumerate(pool.map(one,enumerate(paths))):
   data.append(dict(geometry_index=i,**d))
   if i%25==0:print(i,d.get('error'),d.get('unpriced_routes'),d['max_step_um'],flush=True)
 lookup=dict(zip(paths,data))
 table('historical_geometry_scan.csv',data)
 merged=[]
 for row in records:
  rec=lookup[L/row['geometry']]
  val=j(L/row['validation']);pass0=val.get('validation_pass',False)
  ok=pass0 and val.get('geometry_sha256')==rec['sha256'] and rec.get('routed')==1024 and rec['over_450']==0 and rec.get('unpriced_routes')==0 and int(row['events'])==rec.get('same_height_events')
  merged.append(dict(**{k:row[k] for k in ['stage','run','mode','seed','start','theta']},old_model_mean_db=row['mean_db'],old_max_db=row['max_db'],archived_events=int(row['events']),archived_validation=pass0,archived_hash_match=val.get('geometry_sha256')==rec['sha256'],eligible_v3=ok,validation=ref(L/row['validation']),**rec))
 table('historical_objectives.csv',merged)
 print('exact',sum(i['eligible_v3'] for i in merged),'of',len(merged))
if __name__=='__main__':
 (campaign_scan if 'campaign' in sys.argv else evaluate_main)()

