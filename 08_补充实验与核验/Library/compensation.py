"""SYS-09. Post hoc count-compensation test against O1. No new optical prices.
Use the archived conflict witnesses as necessary conditions only. Any reported upper bound
also requires verification of the complete geometry against the primary port table."""
from verify import here,canonical,digest,j,dump,unpack,csvout
from price_sources import read,describe
from concurrent.futures import ThreadPoolExecutor
from collections import Counter,defaultdict
from pathlib import Path
import sys,subprocess,json,os,time,datetime,itertools,traceback,zipfile,argparse,tempfile
def main(dest,jobs):
 cfg=j(here/'compensation_protocol.json')
 for u,h in cfg['input_hash'].items():assert digest(here/u)==h
 stamp=lambda:datetime.datetime.now(datetime.timezone.utc).isoformat()
 result=dict(utc=stamp(),command=[sys.executable,'-B','-u',*sys.argv],cwd=os.getcwd(),protocol=digest(here/'compensation_protocol.json'),script=digest(Path(__file__)),jobs=jobs,python=sys.version)
 dump(dest/'run.json',result)
 with tempfile.TemporaryDirectory(prefix='compensate_')as td:
  tmp=Path(td)
  with zipfile.ZipFile(here/'inputs.zip') as z:unpack(z,tmp/'geo')
  with zipfile.ZipFile(here/'pricing_inputs.zip')as z:unpack(z,tmp/'cost')
  path=tmp/'geo/experiments/optimize_1024/result'
  data=j(path/'proof.json');groups=data['domains']
  md=read(tmp/'cost/costs.csv.gz')
  costs={(int(t['route_id']),int(t['variant'])):t for t in md}
  lookup={(i,t['route_hash']):(i,v) for (i,v),t in costs.items()}
  assert len(costs)==len(lookup)==9427
  geom={}
  for src in data['inputs']:
   p=path/src['directory']/src['file']
   assert digest(p)==src['board_sha256']
   for rr in j(p)['routes']:
    key=lookup[rr['route_id'],canonical(rr)]
    geom[key]=rr
  assert set(costs)==set(geom)=={(i,k)for i,g in enumerate(groups,1) for k,t in enumerate(g)if t['sha256']==costs[i,k]['route_hash']}
  for k,v in costs.items():assert int(v['lifts'])==sum(x['kind']=='flat'for x in geom[k]['parts'])-1
  arcs=defaultdict(set)
  for i,b,h,c,u,v in data['rounds'][0]['witnesses']:
   a=(i+1,b);z=(h+1,c);arcs[a].add(z);arcs[z].add(a)
  assert sum(map(len,arcs.values()))==125742
  ids=list(range(1,1025))
  def pick(k):return {v['route_id']:lookup[v['route_id'],canonical(v)] for v in j(here/'pricing'/k/'routes.json')['routes']}
  orig=pick('O1');target=pick('O2')
  db=lambda t,k='fund':float(costs[t][k+'_db'])
  lift=lambda t:int(costs[t]['lifts'])
  fee=lambda t:int(costs[t]['mean_cost_ndb'])
  total=lambda board:sum(lift(k)for k in board.values())
  assert total(orig)==total(target)==1778
  allopts={i:[(i,k) for k in range(len(g))]for i,g in enumerate(groups,1)}
  floors={s:{i:min(db(u,s)for u in allopts[i])for i in ids}for s in ['fund','guided']}
  lower={s:max(col.values()) for s,col in floors.items()}
  bottleneck={s:[i for i,v in col.items()if v==lower[s]]for s,col in floors.items()}
  result.update(peak_lower_db=lower,bottleneck=bottleneck)
  csvout(dest/'floor.csv',[dict(route_id=i,options=len(allopts[i]),**{s+'_min_db':floors[s][i]for s in floors})for i in ids])
  cheap={k for k in costs if db(k)<=lower['fund']}
  assert cheap=={k for k in costs if fee(k)<=round(lower['fund']*1e9)}
  assert bottleneck['fund']==[610] and cheap&set(allopts[610])=={target[610]}
  assert all(orig[i]in cheap for i in ids if i!=610)
  assert set(orig.values()).isdisjoint(set().union(*(arcs[u]for u in orig.values())))
  assert all(k in cheap for k in target.values())
  def assess(entry):
   name,proposed=entry
   d=dest/name;d.mkdir()
   layout=d/'routes.json'
   board={'schema':'through_ramp_board_v1','units':'mm','routes':[geom[proposed[i]]for i in ids]}
   layout.write_text(json.dumps(board,separators=(',',':')),encoding='utf8')
   frozen=set(proposed.values())
   witnessed=sorted((x,y)for x in proposed.values() for y in arcs[x]&frozen if x<y)
   script=here.parent/'Warm/warmcheck.py'
   cmd=[sys.executable,'-B',str(script),str(layout),'20']
   t=time.monotonic();start=stamp()
   with (d/'audit.log').open('wb')as log:
    run=subprocess.run(cmd,cwd=tmp,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'))
   dump(d/'invocation.json',dict(command=cmd,rc=run.returncode,script=digest(script),start=start,cwd=str(tmp),elapsed=time.monotonic()-t))
   validation=j(d/'validation.json')
   assert validation['geometry_sha256']==digest(layout) and validation['lifts']==total(proposed)
   assert validation['routed']==1024 and validation['max_height_change_um']<=450+1e-7 and validation['min_3d_radius_mm']>=15-1e-7
   valid=validation['passed'] and not validation['unresolved'] and not validation['violations']
   assert valid==(run.returncode==0)
   if witnessed:assert not valid and validation['violations']>0
   changed=[i for i in ids if proposed[i]!=orig[i]]
   rec=dict(arm=name,variant610=proposed[610][1],lift610=lift(proposed[610]),loss610_fund_db=db(proposed[610]),loss610_guided_db=db(proposed[610],'guided'),changed=len(changed),changed_ids='|'.join(map(str,changed)),lifts=total(proposed),length_mm=validation['length_mm'],count_pass=total(proposed)==1778,conflict_witnesses=len(witnessed),conflicting_choices=json.dumps(witnessed),check_rc=run.returncode,geometry_pass=valid,peak_pass=all(t in cheap for t in frozen),eligible=valid and total(proposed)==1778 and frozen<=cheap,sha256=digest(layout),geometry='NEW/Library/compensation/'+name+'/routes.json',validation='NEW/Library/compensation/'+name+'/validation.json')
   if valid:
    for scope in floors:
     v=[db(proposed[i],scope)for i in ids]
     rec.update({scope+'_'+key:value for key,value in describe(v).items()})
     rec[scope+'_delta_mean_mdb']=1000*sum(y-db(orig[i],scope)for i,y in enumerate(v,1))/1024
     rec[scope+'_delta_max_mdb']=1000*(max(v)-max(db(u,scope)for u in orig.values()))
   print(name,rec['changed'],total(proposed),'geometry',valid,'eligible',rec['eligible'],flush=True)
   return rec
  variants=[('Local%02d'%k,{**orig,610:(610,k)})for i,k in allopts[610]]
  assert len(variants)==11
  with ThreadPoolExecutor(max_workers=jobs)as p:observations=list(p.map(assess,variants))
  def save():
   fields=list(dict.fromkeys(k for obs in observations for k in obs))
   csvout(dest/'results.csv',[{k:obs.get(k,'')for k in fields}for obs in observations])
  save()
  x1=target[610];B=orig.copy();B[610]=x1
  assert total(B)==1779 and not any(rec['eligible']for rec in observations)
  fixed=set(B.values())
  conflictsB={(p,q)for p in fixed for q in arcs[p]&fixed if p<q}
  result['one_change']=dict(variant=x1[1],lifts=total(B),conflicts=sorted(conflictsB),eligible=False)
  opts=[];delL={};delta={};blocking={};test2=[]
  for x in sorted(costs):
   i,k=x
   if i==610 or x==B[i]:continue
   opts.append(x)
   delL[x]=lift(x)-lift(B[i]);delta[x]=fee(x)-fee(B[i])
   blocking[x]={p[0] for p in arcs[x]&fixed if p[0]!=i}
   base_ok=all(i in (p[0],q[0])for p,q in conflictsB)
   test2.append(dict(id=i,option=k,sha256=costs[x]['route_hash'],lift_delta=delL[x],cost_delta_ndb=delta[x],inside_ceiling=x in cheap,blocking_ids='|'.join(map(str,sorted(blocking[x]))),resolves_initial=base_ok,admissible_by_graph=x in cheap and delL[x]==-1 and base_ok and not blocking[x]))
  csvout(dest/'all_two_edit_trials.csv.gz',test2)
  result['two_edit_trials']=len(test2)
  result['two_edit_after_count']=sum(v['lift_delta']==-1 for v in test2)
  result['two_edit_after_peak_and_count']=sum(v['lift_delta']==-1 and v['inside_ceiling'] for v in test2)
  trials=[((v['id'],v['option']),)for v in test2 if v['admissible_by_graph']]
  result['two_edit_survivors']=len(trials)
  def test(trials,k):
   feasible=[]
   for w in trials:
    score=sum(delta[u] for u in w)
    feasible.append((score,w))
   feasible.sort()
   if feasible:csvout(dest/('surviving_'+str(k)+'.csv.gz'),[dict(index=i,delta_ndb_from_one_edit=dc,edits=json.dumps(w))for i,(dc,w)in enumerate(feasible)])
   for idx,(dc,w)in enumerate(feasible):
    name='Edit%d_%03d'%(k,idx)
    nextboard=B.copy()
    for u in w:nextboard[u[0]]=u
    z=assess((name,nextboard))
    observations.append(z);save()
    if z['eligible']:return nextboard,name
   return None,None
  solved,tag=test(trials,2)
  if not solved:
   # Every viable candidate may be blocked by at most one additional connection, and then
   # the other changed route has to be that specific blocker. Edges between the edits are checked separately.
   possible=[x for x in opts if x in cheap and len(blocking[x])<=1 and 610 not in blocking[x]]
   bycost=defaultdict(list)
   for x in possible:bycost[delL[x]].append(x)
   trials=[];count=Counter()
   for x in possible:
    for y in bycost[-1-delL[x]]:
     if x[0]>=y[0]:continue
     count['after_count_and_initial_filters']+=1
     if (blocking[x]and y[0]not in blocking[x])or (blocking[y]and x[0]not in blocking[y]):continue
     count['after_fixed_conflicts']+=1
     if y in arcs[x]:continue
     if any(p[0] not in (x[0],y[0])and q[0]not in (x[0],y[0]) for p,q in conflictsB):continue
     trials.append((x,y))
   result.update(three_edit_filters=dict(count),three_edit_survivors=len(trials),three_edit_candidates=len(possible))
   solved,tag=test(trials,3)
  result.update(sparse_arm=tag,minimum_changes=None if not solved else sum(solved[i]!=orig[i]for i in ids))
  label={'O1':orig,'O2':target,'Local':B}
  if solved:label['Sparse']=solved
  report=[]
  for i in ids:
   if all(b0[i]==orig[i] for b0 in label.values()):continue
   row=dict(route_id=i)
   for name,board in label.items():
    key=board[i];row.update({name+'_variant':key[1],name+'_hash':costs[key]['route_hash'],name+'_lifts':lift(key),name+'_fund_db':db(key),name+'_guided_db':db(key,'guided'),name+'_delta_mdb':1000*(db(key)-db(orig[i]))})
   report.append(row)
  csvout(dest/'changed_routes.csv',report)
  dump(dest/'summary.json',result)
  print('distance',result['minimum_changes'],'two/three graph choices',len([v for v in test2 if v['admissible_by_graph']]),result.get('three_edit_survivors'))
if __name__=='__main__':
 if not __debug__:raise SystemExit('Do not run with -O')
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',type=Path,required=True);ap.add_argument('--jobs',type=int,default=2,choices=[1,2,3,4])
 opt=ap.parse_args();dest=opt.out.resolve();dest.mkdir(parents=True,exist_ok=False)
 try:main(dest,opt.jobs)
 except Exception:
  (dest/'failure.log').write_text(traceback.format_exc(),encoding='utf8');raise
