"""Replay the last three logged commits, without replaying rejected proposals."""
from pathlib import Path as P
import json,sys,shutil,zipfile,subprocess,hashlib,os,datetime,time,traceback
here=P(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'scripts'))
from oe_data import *
home=here
src=(M/'runs/on/c1_on_20261116').resolve()
checkpoint=src/'checkpoints/step_00137'
meta=j(src/'run_meta.json')
def inside(sand,res):
 os.chdir(sand);sys.path.insert(0,str(sand))
 os.environ.update(G4_ENABLE_MULTI_ARC='1',COLDSTART20_START_SHA=sha(checkpoint/'routes_l3d.json'),COLDSTART20_START_CROSSINGS='2261')
 from four_side_1024.fanout1024.coldstart20 import bootstrap as boot
 boot.assert_20_height_profile('arc-cut')
 from four_side_1024.fanout1024.xyzrouter.g4 import arm_base as AB,alns as AL,make_way as MW,artifacts as ART
 spec=AB.ArmSpec('G4c_free',out_dir=sand/'tmp',seed=meta['seed'],manual_frozen=False,start_dir=checkpoint,log=print)
 ctx=AB.ArmContext(spec).load()
 orig=j(src/'strategy_stats.json')['extra']
 s=AL.G4Search(ctx,spec,cfg=orig['cfg'],log=print)
 assert s.state.total==2261
 txn=[(i,x)for i,x in enumerate(orig['history_records']) if x['stage']==3 and x['accepted']]
 assert [i for i,x in txn]==[266,284,297]
 result=[]
 for step,(i,hist) in enumerate(txn,138):
  s.refresh_graph(force=True)
  assert s.state.total-hist['gain']==hist['total']
  rids=hist['routes']
  if hist['operator']=='recreate':
   size=len(rids);free=size<=s.cfg['recreate_free_max_size']
   pin=s._pin_hot_routes(rids,pins=int(s.cfg['recreate_seed_pins']))
   print('pins',pin)
   x=MW.try_recreate(s.jw,rids,strategy=hist['strategy'],cfg=s._recreate_cfg(size,free=free),ledger=s.ledger,min_gain=1,forced_map=pin,forced_same=not free,graph=s.graph,note='recreate_%d_%s'%(size,hist['strategy']))
  else:
   assert hist['operator']=='lift_direct' and rids==[438]
   x=MW.try_migrate(s.jw,rids[0],frozen=s.frozen,graph=s.graph,index=s.index,probe_limit=2,max_frozen=0,beam=2,ledger=s.ledger,min_gain=1)
  print('recovered',step,s.state.total,'expect',hist['total'],str(x)[:220],flush=True)
  final=res/str(step)
  ART.flush(s.state,ctx.baseline,final,note='Retrospective commit %d at %d D56 evaluations.'%(step,hist['d56']),include_stats=False)
  d=dict(step=step,record=i,budget_after=hist['d56'],crossings=s.state.total,expected=hist['total'],order_equal=list(x.get('order',[]))==hist['order'],route_set=rids,recorded=hist,returned=x)
  dump(final/'action.json',json.loads(json.dumps(d,default=str)))
  result.append({k:d[k]for k in list(d)[:6]})
  assert x['accepted'] and s.state.total==hist['total'],(i,x.get('reason'),s.state.total)
 old=geom(src/'best_valid/routes_l3d.json');cur=geom(res/'140/routes_l3d.json')
 same=[k['route_id']for k,v in zip(cur,old)if k==v]
 identical_parts=[k['route_id']for k,v in zip(cur,old)if k['parts']==v['parts']]
 print('terminal equal',len(same),'parts',len(identical_parts))
 dump(res/'replay.json',dict(actions=result,expected_routes=1024,terminal_object_matches=len(same),terminal_parts_matches=len(identical_parts),terminal_src=ref(src/'best_valid/routes_l3d.json'),sha256=sha(src/'best_valid/routes_l3d.json')))
 assert len(identical_parts)==1024
if __name__=='__main__' and sys.argv[1]=='inside':
 inside(P(sys.argv[2]),P(sys.argv[3]))
elif __name__=='__main__':
 sand=P(sys.argv[1]).resolve();res=P(sys.argv[2]).resolve()
 assert not sand.exists() and not res.exists()
 sand.mkdir(parents=True);res.mkdir(parents=True)
 z=a/'Topology/frozen_backend.zip'
 with zipfile.ZipFile(z) as f:f.extractall(sand)
 layer='four_side_1024/fanout1024/layer2d.py'
 overlay=R2/'experiments/20H_G4_MULTI_ARC_ABLATION_1024/03_PER_STRUCTURE_CONTRIBUTION/04_code_changes'/layer
 shutil.copy2(overlay,sand/layer)
 checks=[]
 for k,v in meta['source_snapshot'].items():
  got=sha(sand/k)
  assert got==v or k.endswith('run_multiarc.py'),k
  checks.append(dict(file=k,expected=v,sha256=got,agrees=got==v,executed=k.endswith(('bootstrap.py','model20.py','layer2d.py','alns.py','local_reroute.py'))))
 records=[]
 def call(cmd,n):
  t=time.perf_counter()
  rec=dict(cmd=cmd,cwd=str(sand),utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),code_sha256=sha(P(__file__)))
  with (res/(n+'.log')).open('wb') as f:rc=subprocess.call(cmd,cwd=sand,stdout=f,stderr=subprocess.STDOUT)
  rec.update(rc=rc,duration_s=time.perf_counter()-t);records.append(rec)
  dump(res/'invocation.json',dict(driver=sys.argv,seed=meta['seed'],source=ref(src/'strategy_stats.json'),digest=sha(src/'strategy_stats.json'),backend=ref(z),overlay=ref(overlay),checks=checks,commands=records,checkpoint=ref(checkpoint/'routes_l3d.json'),checkpoint_sha=sha(checkpoint/'routes_l3d.json'),rule_sha256=sha(here/'protocol.json')))
  print(n,rc,r(res/(n+'.log'))[-680:],flush=True);return rc
 rc=call([sys.executable,'-B','-u',str(P(__file__).resolve()),'inside',str(sand),str(res)],'replay')
 if not rc:rc=call([sys.executable,'-B','-m','four_side_1024.fanout1024.coldstart20.run_g4','validate','--run-dir',str(res/'139'),'--out-dir',str(res/'validate139'),'--manual-policy','fully_optimizable'],'validate139')
 sys.exit(rc)

