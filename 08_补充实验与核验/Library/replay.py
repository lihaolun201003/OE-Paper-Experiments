"""Independent MILP construction from pairwise conflict witnesses. One column is disabled in C.
Read-only inputs. Run with --out pointing at a fresh folder. No warm starts or objective cutoffs."""
from verify import here,canonical,digest,j,unpack,dump,csvout,launch
from pathlib import Path
import json,datetime,time,os,sys,argparse,tempfile,zipfile,traceback
import numpy as np, scipy
from scipy.optimize import milp,LinearConstraint,Bounds
from scipy.sparse import coo_matrix,save_npz
def main(dest):
 cfg=j(here/'replay_protocol.json')
 for k,h in cfg['inputs'].items():assert digest(here/k)==h
 data=here/'inputs.zip'
 with tempfile.TemporaryDirectory(prefix='milp_audit_')as t:
  tmp=Path(t)
  with zipfile.ZipFile(data)as z:unpack(z,tmp)
  d=tmp/'experiments/optimize_1024/result'
  proof=j(d/'proof.json')
  # Each route is keyed by net and digest. Do not use the archived selection or its bound.
  routes={}
  for v in proof['inputs']:
   src=d/v['directory']/v['file']
   assert digest(src)==v['board_sha256']
   for route in j(src)['routes']:routes[route['route_id'],canonical(route)]=route
  groups=proof['domains']
  columns=[(i,k)for i,row in enumerate(groups)for k in range(len(row))]
  idx={val:n for n,val in enumerate(columns)}
  hashes=[(i+1,groups[i][k]['sha256'])for i,k in columns]
  assert set(hashes)==set(routes) and len(hashes)==len(idx)==len(routes)==9427
  block=hashes.index((741,cfg['removed']))
  costs=np.array([groups[i][k]['lifts']for i,k in columns],dtype=np.int32)
  for key,n in zip(hashes,costs):assert sum(p['kind']=='flat' for p in routes[key]['parts'])-1==n
  conflicts=[(idx[i,k],idx[j,m])for i,k,j,m,_,_ in proof['rounds'][0]['witnesses']]
  assert len(set(conflicts))==len(conflicts)==62871
  edges=[(i,k)for k,(i,z) in enumerate(columns)]
  equalities=len(groups)
  for n,(b,c) in enumerate(conflicts,equalities):edges.extend(((n,b),(n,c)))
  count=equalities+len(conflicts)
  row,col=np.asarray(edges,dtype=np.int32).T
  A=coo_matrix((np.ones(len(row)),(row,col)),shape=(count,len(columns))).tocsc()
  low=np.full(count,-np.inf);low[:equalities]=1.
  cons=LinearConstraint(A,low,np.ones(count))
  save_npz(dest/'incidence.npz',A)
  csvout(dest/'variables.csv.gz',[dict(column=i,route_id=tag[0],sha256=tag[1],lifts=int(costs[i]),F_ub=1,C_ub=int(i!=block))for i,tag in enumerate(hashes)])
  info=dict(protocol=digest(here/'replay_protocol.json'),script=digest(Path(__file__)),command=[sys.executable,'-B',*sys.argv],cwd=str(Path.cwd()),python=sys.version,scipy=scipy.__version__,numpy=np.__version__,options=cfg['options'],n=len(columns),equalities=equalities,conflicts=len(conflicts),blocked_C_column=block,first_block_of_rows='exactly one per route ID',remaining_rows='at most one per witnessed conflict',arms={})
  array={}
  for arm in cfg['arms']:
   folder=dest/arm;folder.mkdir()
   try:
    upper=np.ones(len(columns));upper[block]=int(arm=='F')
    start=datetime.datetime.now(datetime.timezone.utc).isoformat()
    now=time.monotonic()
    v=milp(costs,integrality=np.ones(len(columns)),bounds=Bounds(np.zeros(len(columns)),upper),constraints=cons,options=cfg['options'].copy())
    rec=info['arms'][arm]=dict(start=start,seconds=time.monotonic()-now,status=int(v.status),message=v.message,success=bool(v.success),objective=v.fun,dual=v.mip_dual_bound,relative_gap=v.mip_gap,nodes=v.mip_node_count)
    dump(folder/'solver.json',rec)
    if v.x is None:continue
    np.save(folder/'primal.npy',v.x)
    y=np.rint(v.x).astype(np.int64)
    assert np.max(np.abs(v.x-y))<1e-6 and np.all(y>=0) and np.all(y<=upper)
    assert np.all(A@y<=1)and np.all((A@y)[:equalities]==1)
    sel=np.flatnonzero(y)
    routecost=int(costs@y)
    assert len(sel)==1024 and abs(routecost-v.fun)<1e-6
    picks=[hashes[k]for k in sel]
    array[arm]=dict(picks)
    assert [k[0]for k in picks]==list(range(1,1025))
    board=dict(schema='through_ramp_board_v1',units='mm',routes=[routes[k] for k in picks])
    g=folder/'routes.json';g.write_text(json.dumps(board,separators=(',',':')),encoding='utf-8')
    launch(tmp,dest,'geometry_'+arm,[here.parent/'Warm/warmcheck.py',g,'20'])
    check=j(folder/'validation.json')
    assert check['passed'] and check['lifts']==routecost and check['crossings']==check['violations']==check['unresolved']==0
    rec.update(lifts=routecost,length_mm=check['length_mm'],geometry_sha256=digest(g),verified=check['passed'],route741=picks[740][1],lifts741=int(costs[sel[740]]),used_removed=bool(y[block]))
    print(arm,rec,flush=True)
   except Exception:
    info['arms'].setdefault(arm,{})['failure']=traceback.format_exc()
    (folder/'failure.log').write_text(traceback.format_exc(),encoding='utf-8')
   finally:dump(dest/'result.json',info)
  expected=j(here/'check/result.json')
  info['agrees_with_certificates']=all(info['arms'][k].get('verified') and info['arms'][k].get('lifts')==expected[field]for k,field in [('F','F_count'),('C','C_lower_from_superset')])
  if len(array)==2:
   info['changed_between_solver_selections']=sum(array['F'][i]!=array['C'][i]for i in range(1,1025))
   csvout(dest/'chosen.csv',[dict(route_id=i,F=array['F'][i],C=array['C'][i]) for i in range(1,1025)])
  dump(dest/'result.json',info)
  assert info['agrees_with_certificates']
if __name__=='__main__':
 if not __debug__:raise SystemExit('Do not run with -O')
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',required=True,type=Path)
 dest=ap.parse_args().out.resolve();dest.mkdir(parents=True,exist_ok=False)
 try:main(dest)
 except Exception:
  (dest/'failure.log').write_text(traceback.format_exc(),encoding='utf8');raise
