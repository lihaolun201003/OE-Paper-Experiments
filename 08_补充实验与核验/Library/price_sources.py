"""SYS-08. Reprice the entire source cohort using only the locked v3 catalogue and complete routes.
No route search. No inferred costs. No writes outside --out, apart from deleted temporary files."""
from pathlib import Path
from verify import here,j,digest,dump,canonical,unpack,launch,csvout
import sys,tempfile,json,gzip,csv,hashlib,traceback,datetime,shutil,statistics,math,os,zipfile,argparse
from concurrent.futures import ThreadPoolExecutor
def read(p):
 with (gzip.open if p.suffix=='.gz'else open)(p,'rt',encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def quant(arr,p):
 k=(len(arr)-1)*p
 return arr[int(k)]+(k-int(k))*(arr[math.ceil(k)]-arr[int(k)])
def describe(values):
 arr=sorted(values)
 return dict(mean_db=statistics.fmean(arr),median_db=statistics.median(arr),P95_db=quant(arr,.95),P99_db=quant(arr,.99),max_db=max(arr),worst_id=values.index(max(arr))+1,ge1=sum(t>=1 for t in arr),ge1_4=sum(t>=1.4 for t in arr),ge1_5=sum(t>=1.5 for t in arr),ge2=sum(t>=2 for t in arr))
def run(dest,jobs):
 protocol=here/'pricing_protocol.json';cfg=j(protocol)
 for k,y in cfg['inputs'].items():assert digest(here/k)==y
 meta=dict(timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),args=[sys.executable,'-B','-u',*sys.argv],cwd=os.getcwd(),protocol=digest(protocol),script=digest(Path(__file__)),python=sys.version,workers=jobs)
 dump(dest/'run.json',meta)
 with tempfile.TemporaryDirectory(prefix='net_cost_')as t:
  src=Path(t)
  for name in ['inputs.zip','pricing_inputs.zip']:
   with zipfile.ZipFile(here/name)as z:unpack(z,src/('routing' if name=='inputs.zip' else 'optical'))
  for tag,entry in cfg['files'].items():assert digest(src/'optical'/tag)==entry['sha256']
  base=src/'routing/experiments/optimize_1024/result'
  catalog={(int(row['route_id']),row['route_hash']):row for row in read(src/'optical/costs.csv.gz')}
  inputs=read(src/'optical/inputs.csv')
  proof=j(base/'proof.json')
  assert len(inputs)==len(proof['inputs'])==24
  assert len(catalog)==9427 and set(catalog)=={(i,g['sha256'])for i,row in enumerate(proof['domains'],1)for g in row}
  sourcefiles={}
  for i,(item,record)in enumerate(zip(inputs,proof['inputs'])):
   p=base/record['directory']/record['file']
   assert int(item['input_index'])==i and digest(p)==item['sha256']==record['board_sha256']
   assert p.resolve()==(base/item['source_from_result']).resolve()
   sourcefiles[f'Input{i:02}']=(p,record['directory'].lstrip('./'),'source')
  for k in ('O0','O1','O2'):
   sourcefiles[k]=(src/'optical'/(k+'.json'+('' if k=='O1' else '.gz')),k,'paper')
  for k in ('F','C'):sourcefiles['Count'+k]=(here/('replay/'+k+'/routes.json'),'MILP '+k,'replay')
  def audit(entry):
   tag,(p,name,group)=entry
   folder=dest/tag;folder.mkdir()
   try:
    layout=folder/'routes.json'
    if p.suffix=='.gz':
     with gzip.open(p,'rb')as fp:layout.write_bytes(fp.read())
    else:shutil.copyfile(p,layout)
    launch(src,folder,'audit',[here.parent/'Warm/warmcheck.py',layout,'20'])
    g=j(folder/'validation.json')
    assert g['routed']==1024 and g['passed'] and g['violations']==g['unresolved']==g['crossings']==0
    stats=read(folder/'channel_metrics.csv');rr=j(layout)['routes']
    assert len(rr)==len(stats)==1024
    assert all(r['route_id']==i for i,r in enumerate(rr,1))
    rows=[]
    parts=['propagation_db','planar_bend_db','vertical_transition_db','skew_turn_db','through_ramp_db','long_ramp_db','crossing_db']
    for i,(r,v) in enumerate(zip(rr,stats),1):
     h=canonical(r)
     val=catalog[i,h]
     assert int(val['lifts'])==int(v['lifts']) and abs(float(val['length_mm'])-float(v['length_mm']))<1.e-6
     assert float(val['unknown'])==float(val['crossing_db'])==0. and math.isfinite(float(val['guided_db']))
     assert abs(math.fsum(float(val[k])for k in parts)-float(val['fund_db']))<1.e-8
     rows.append(dict(board=tag,**val))
    if group=='source':
     orig=inputs[int(tag[-2:])]
     assert g['lifts']==int(orig['transitions'])and abs(g['length_mm']-float(orig['length_mm']))<1e-5
    common=dict(board=tag,name=name,group=group,sha256=g['geometry_sha256'],original_sha=digest(p),routed=g['routed'],events=g['crossings'],lifts=g['lifts'],length_mm=g['length_mm'],max_step_um=g['max_height_change_um'],min_radius_mm=g['min_3d_radius_mm'],guarded_routes=sum(int(v['guarded_blocks'])>0 for v in rows),unresolved=sum(int(v['unresolved'])>0 for v in rows),unconverged=sum(int(v['unconverged'])>0 for v in rows),validation='NEW/Library/pricing/'+tag+'/validation.json',geometry='NEW/Library/pricing/'+tag+'/routes.json')
    metrics=[]
    for scope in ('fund','guided'):
     db=[float(v[scope+'_db'])for v in rows]
     metrics.append(dict(**common,scope=scope,**describe(db),**{k:statistics.fmean(float(v[k])for v in rows)if scope=='fund' else '' for k in parts}))
    return dict(tag=tag,rows=rows,metrics=metrics,ok=True,error='')
   except Exception:
    err=traceback.format_exc()
    (folder/'failure.log').write_text(err,encoding='utf8')
    return dict(tag=tag,ok=False,error=err)
  with ThreadPoolExecutor(max_workers=jobs)as pool:results=list(pool.map(audit,sourcefiles.items()))
  csvout(dest/'admission.csv',[dict(board=u['tag'],admissible=u['ok'],error=u['error'])for u in results])
  rows={u['tag']:u['rows']for u in results if u['ok']}
  report=[m for u in results if u['ok'] for m in u['metrics']]
  if rows:
   csvout(dest/'channels.csv.gz',[val for g in rows.values() for val in g])
   csvout(dest/'boards.csv',report)
  assert len(rows)==len(sourcefiles),'Missing member. See admission.csv'
  metrics={(r['board'],r['scope']):r for r in report}
  concise=[]
  for s in ('fund','guided'):
   srcrows=[z for z in report if z['group']=='source'and z['scope']==s]
   for k in ('lifts','length_mm','mean_db','P95_db','P99_db','max_db'):
    values=[z[k]for z in srcrows]
    concise.append(dict(scope=s,metric=k,minimum=min(values),minimum_ids='|'.join(z['board'] for z in srcrows if abs(z[k]-min(values))<=1e-9),median=statistics.median(values),maximum=max(values),maximum_ids='|'.join(z['board'] for z in srcrows if abs(z[k]-max(values))<=1e-9)))
  csvout(dest/'source_ranges.csv',concise)
  pairs=[];perroute=[]
  for start,end in cfg['pairs']:
   delta=[]
   for x,y in zip(rows[start],rows[end]):
    assert x['route_id']==y['route_id']
    delta.append(dict(before=start,after=end,route_id=int(x['route_id']),changed=x['route_hash']!=y['route_hash'],**{k:float(y[k])-float(x[k])for k in ('fund_db','guided_db','lifts','length_mm','propagation_db','planar_bend_db','vertical_transition_db','skew_turn_db','through_ramp_db','long_ramp_db')}))
   perroute.extend(delta)
   for s in ('fund','guided'):
    ds=[v[s+'_db']for v in delta]
    a0,a1=metrics[start,s],metrics[end,s]
    change={k:a1[k]-a0[k] for k in ('lifts','length_mm','mean_db','P95_db','P99_db','max_db','ge1','ge1_4','ge1_5','ge2')}
    assert abs(statistics.fmean(ds)-change['mean_db'])<1e-12
    pairs.append(dict(before=start,after=end,scope=s,changed=sum(v['changed'] for v in delta),improved=sum(z< -1e-9 for z in ds),same=sum(abs(z)<=1e-9 for z in ds),worse=sum(z>1e-9 for z in ds),delta_741_db=ds[740],**change))
  csvout(dest/'paired.csv',pairs);csvout(dest/'deltas.csv.gz',perroute)
  meta.update(completed=len(rows),pairs=len(pairs),all_sources=len(inputs),receivers=['fund','guided'])
  dump(dest/'run.json',meta)
  print('Fully priced',len(rows),'boards,',len(perroute),'paired records.')
if __name__=='__main__':
 if not __debug__:raise SystemExit('Do not run with -O')
 opt=argparse.ArgumentParser(description=__doc__);opt.add_argument('--out',type=Path,required=True);opt.add_argument('--jobs',type=int,default=2,choices=[1,2,3,4])
 v=opt.parse_args();d=v.out.resolve();d.mkdir(parents=True,exist_ok=False)
 try:run(d,v.jobs)
 except Exception:
  (d/'failure.log').write_text(traceback.format_exc(),encoding='utf8');raise
