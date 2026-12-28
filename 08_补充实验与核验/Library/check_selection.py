"""Verify SYS-08/09 from raw curves, the frozen component data and archived exclusion witnesses.
No use of the optimizer, its nearest-neighbor queries, or the SYS-09 search functions."""
from pathlib import Path
from collections import Counter,defaultdict
from functools import lru_cache
import sys,os,gzip,csv,json,math,argparse,zipfile,tempfile,traceback,itertools,statistics,datetime,io
from verify import here,j,digest,canonical,dump,unpack,csvout
sys.path.insert(0,str(here.parent/'P0/code/optimize_1024/master'))
from solve import g,expand
def csvread(p):
 with (gzip.open if p.suffix=='.gz'else open)(p,'rt',encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def extract(t):
 plane=[];ordinary=[];spatial=[]
 for section in t['parts']:
  kind=section['kind']
  if kind=='flat':
   for arc,pieces in itertools.groupby(section['primitives'],key=lambda s:s['kind']=='arc'):
    if not arc:continue
    spans=[]
    for p in pieces:
     r=p['radius'];L=abs(p['sweep'])*r;curvature=math.copysign(1/r,p['sweep'])
     if spans and abs(curvature-spans[-1][1])<1e-13:spans[-1][0]+=L
     else:spans.append([L,curvature])
    sign=1 if spans[0][1]>0 else -1
    plane.append(tuple((round(z,9),round(c*sign,12))for z,c in spans))
  elif kind=='transition':
   assert abs(section['radius_mm']-15.)<1e-6
   ordinary.append('V'+str(round(abs(section['z0']-section['z1'])*1000)))
  else:spatial.append([kind,canonical(section)])
 return plane,ordinary,spatial
def quant(x,t):
 y=(len(x)-1)*t
 return x[int(y)]*(1-y%1)+x[math.ceil(y)]*(y%1)
def verify(tmp,dest):
 p=here/'pricing';s=here/'compensation'
 for name in ['inputs','pricing_inputs','devices']:
  with zipfile.ZipFile(here/(name+'.zip'))as z:unpack(z,tmp/name)
 md=j(here/'devices.json');raw=tmp/'devices'
 assert digest(here/'devices.zip')==md['archive']
 for file,v in md['inputs'].items():assert digest(raw/file)==v['sha256']
 devices={u['id']:u for u in csvread(raw/'devices.csv.gz')}
 recipes={u['route_hash']:u for u in csvread(raw/'recipes.csv.gz')if u['board']=='LIB'}
 angles={tuple(tuple(v)for v in json.loads(row['sequence'])):row['group_id'] for row in csvread(raw/'planar.csv')}
 terms={u['route_hash']:u for u in csvread(tmp/'pricing_inputs/costs.csv.gz')}
 index={(int(u['route_id']),int(u['variant'])):key for key,u in terms.items()}
 assert len(index)==len(terms)==len(recipes)==9427
 src=tmp/'inputs/experiments/optimize_1024/result';proof=j(src/'proof.json')
 geometry={};price={};lengths={};checked=[]
 for i,entry in enumerate(proof['inputs']):
  original=src/entry['directory']/entry['file']
  recorded=p/f'Input{i:02}'
  assert digest(original)==digest(recorded/'routes.json')==entry['board_sha256']
  for t,r in zip(j(original)['routes'],csvread(recorded/'channel_metrics.csv')):
   key=canonical(t);geometry[key]=t
   assert abs(lengths.setdefault(key,float(r['length_mm']))-float(r['length_mm']))<1e-9
 assert set(geometry)==set(terms)
 for key,t in geometry.items():
  recipe=recipes[key];v=terms[key]
  assert int(v['route_id'])==t['route_id'] and v['route_hash']==key
  groups,vertical,special=extract(t)
  planar=[angles[u] for u in groups]
  assert planar==json.loads(recipe['planar_ids']) and vertical==json.loads(recipe['vertical_ids'])
  assert [[x,h[:20]]for x,h in special]==json.loads(recipe['special'])
  assert all(devices[h[:20]]['geometry_sha256']==h for x,h in special)
  identifiers=planar+vertical+[h[:20]for x,h in special]
  assert len(identifiers)==int(v['n_terms'])
  price[key]={receiver:math.fsum([.005*lengths[key],*(float(devices[x][receiver+'_db'])for x in identifiers)]) for receiver in ('fund','guided')}
  residual={s:price[key][s]-float(v[s+'_db']) for s in ('fund','guided')}
  assert max(map(abs,residual.values()))<1e-9
  checked.append(dict(route_id=t['route_id'],variant=v['variant'],hash=key,n=len(identifiers),fund_residual_db=residual['fund'],guided_residual_db=residual['guided'],length_mm=lengths[key],device_ids='|'.join(identifiers)))
 csvout(dest/'component_check.csv.gz',sorted(checked,key=lambda x:(x['route_id'],int(x['variant']))))
 print('Checked',len(price),'costs. Max deviation',max(max(abs(z[s+'_residual_db']) for s in ('fund','guided')) for z in checked),flush=True)
 def summary(board,scope):
  vals=[price[u][scope]for u in board.values()];v=sorted(vals)
  return dict(mean_db=math.fsum(vals)/1024,median_db=statistics.median(v),P95_db=quant(v,.95),P99_db=quant(v,.99),max_db=v[-1],ge1=sum(z>=1 for z in vals),ge1_4=sum(z>=1.4 for z in vals),ge1_5=sum(z>=1.5 for z in vals),ge2=sum(z>=2 for z in vals))
 def recognize(folder):
  store={t['route_id']:canonical(t)for t in j(folder/'routes.json')['routes']}
  assert set(store)==set(range(1,1025))and all(k in price for k in store.values())
  return store
 boards={};actual={}
 for record in csvread(p/'boards.csv'):
  name=record['board'];key=record['scope']
  if name not in boards:boards[name]=recognize(p/name)
  vals=actual[name,key]=summary(boards[name],key)
  assert all(abs(float(record[k])-v)<1e-9 for k,v in vals.items()),name
 for v in csvread(p/'paired.csv'):
  z=v['scope'];lhs,rhs=v['before'],v['after']
  d=[price[boards[rhs][i]][z]-price[boards[lhs][i]][z]for i in range(1,1025)]
  assert [sum(x< -1e-9 for x in d),sum(abs(x)<=1e-9 for x in d),sum(x>1e-9 for x in d)]==[int(v[k])for k in ('improved','same','worse')]
  assert abs(float(v['mean_db'])-statistics.fmean(d))<1e-9 and abs(float(v['delta_741_db'])-d[740])<1e-9
 for u in csvread(s/'results.csv'):
  name=u['arm'];bb=recognize(s/name)
  if u['geometry_pass']=='True':
   for scope in ('fund','guided'):
    vals=summary(bb,scope)
    assert all(abs(float(u[scope+'_'+k])-v)<1e-9 for k,v in vals.items())
  else:assert not u['fund_max_db'] and not u['guided_max_db']
 print('29 paired-receiver layouts, channel changes and local tests verified',flush=True)
 # Independent lower bound on the number of changed net IDs. Enumerate by actual route digest.
 ref=boards['O1']
 alt=boards['O2']
 candidates=defaultdict(list)
 for key,t in geometry.items():candidates[t['route_id']].append(key)
 floors={i:min(price[k]['fund'] for k in paths)for i,paths in candidates.items()}
 ceiling=max(floors.values())
 assert max(floors,key=floors.get)==610 and len(candidates[610])==11
 chosen,=[k for k in candidates[610] if price[k]['fund']<=ceiling+1.e-9]
 assert chosen==alt[610]!=ref[610]
 only=ref.copy();only[610]=chosen
 costs={k:sum(p['kind']=='flat' for p in v['parts'])-1 for k,v in geometry.items()}
 assert sum(costs[x] for x in only.values())==1779
 assert recognize(s/'Local05')==only
 blocked={}
 for i,n,v,k,a,b in proof['rounds'][0]['witnesses']:
  x=proof['domains'][i][n]['sha256'];y=proof['domains'][v][k]['sha256']
  if x==only[i+1]:blocked.setdefault(y,[]).append((x,b,a))
  if y==only[v+1]:blocked.setdefault(x,[]).append((y,a,b))
 assert not set(blocked)&set(only.values())
 @lru_cache(None)
 def spans(k):return list(expand(geometry[k]))
 after=[];excluded=[];total=0
 for i,paths in sorted(candidates.items()):
  if i==610:continue
  for key in sorted(paths):
   if only[i]==key:continue
   total+=1
   if costs[key]-costs[only[i]]!=-1:continue
   after.append(key)
   if price[key]['fund']>ceiling+1e-9:continue
   other,a,b=sorted(blocked[key])[0]
   x=spans(key)[a];y=spans(other)[b]
   lim=.08 if x.lo==x.hi==y.lo==y.hi else .05
   evidence=g.compare(x.arc,y.arc,lim,Counter())
   assert evidence['status']=='violation' and evidence['witness_upper_mm']<lim
   assert other==only[geometry[other]['route_id']] and geometry[other]['route_id']!=i
   excluded.append(dict(changed_id=i,changed_variant=terms[key]['variant'],changed_hash=key,retained_id=geometry[other]['route_id'],retained_variant=terms[other]['variant'],retained_hash=other,changed_span=a,retained_span=b,limit_mm=lim,**evidence))
 assert (total,len(after),len(excluded))==(8393,186,185)
 assert len(set(z['changed_id']for z in excluded))==51
 csvout(dest/'exclusions185.csv',excluded)
 witness=recognize(s/'Edit3_000')
 edited=sorted(k for k in ref if ref[k]!=witness[k])
 assert edited==[610,614,615] and max(price[k]['fund'] for k in witness.values())<=ceiling+1e-9
 assert sum(costs[k]for k in witness.values())==1778
 assert j(s/'Edit3_000/validation.json')['passed']
 assert digest(s/'Edit3_000/routes.json')==j(s/'Edit3_000/validation.json')['geometry_sha256']
 delta=(actual['Input12','fund']['mean_db']-actual['O2','fund']['mean_db'])*1000
 assert boards['Input12'][610]==witness[610]==alt[610] and abs(actual['Input12','fund']['max_db']-ceiling)<1e-9
 assert min(actual[f'Input{k:02}','fund']['mean_db'] for k in range(24))==actual['Input00','fund']['mean_db']
 assert [i for i in range(1,1025)if boards['Input00'][i]!=boards['Input01'][i]]==[741]
 values=dict(timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),script=digest(Path(__file__)),cmd=[sys.executable,'-B','-u',*sys.argv],cwd=str(Path.cwd()),python=sys.version,verified_options=len(checked),verified_boards=len(boards),largest_cost_error_db=max(max(abs(v[k+'_residual_db'])for k in ('fund','guided'))for v in checked),nominal_peak_lower_bound_db=ceiling,alternative_second_edits=total,count_permitted=len(after),count_and_peak_permitted=len(excluded),verified_blockers=len(excluded),distinct_compensating_ids=len(set(z['changed_id']for z in excluded)),max_ratio_to_clearance_limit=max(v['witness_upper_mm']/v['limit_mm']for v in excluded),minimum_changed_from_O1=len(edited),feasible_changed_ids=edited,source12_to_O2_mean_saving_mdb=delta,scope='Lower exclusion plus a separate feasible board prove the minimum distance. Original geometric primitive and clearance-checking functions are shared. This is not an independent optical simulation.')
 dump(dest/'verified.json',values);print('Verified',len(excluded),'pair exclusions, sparse witness',edited,flush=True)
if __name__=='__main__':
 if not __debug__:raise SystemExit('Do not run with -O')
 q=argparse.ArgumentParser(description=__doc__);q.add_argument('--out',type=Path,required=True)
 dest=q.parse_args().out.resolve();dest.mkdir(parents=True,exist_ok=False)
 try:
  with tempfile.TemporaryDirectory(prefix='verify_cost_')as d:verify(Path(d),dest)
 except Exception:
  (dest/'failure.log').write_text(traceback.format_exc(),encoding='utf8');raise
