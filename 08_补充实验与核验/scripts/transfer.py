"""Replay historic 512 in an isolated tree and confirm the CAD-to-MPO identity and independently reconstructed curve metrics."""
from oe_data import *
import shutil,concurrent.futures
from reprice import board_metrics
rp=P('work/1217-real-engineering-512')
origin=rp/'experiments/real_engineering_512_import'
portmap=rb/'00_inputs/port_mapping.csv'
mapped=rb/'00_inputs/connectivity_real512_mapped.csv'
src512=origin/'real_512_connections.csv'
folder=a/'Transfer'; folder.mkdir(exist_ok=True)
def confirm():
 original={int(x['route_id']):x for x in c(src512)};new={int(x['route_id']):x for x in c(mapped)}
 remap={v['endpoint_id']:v for v in c(portmap)}
 mm={v['mapped_endpoint_id']:v for v in remap.values()}
 assert len(original)==len(new)==512 and len(remap)==len(mm)==1024
 tip=next(u['remote_sha'] for u in c(a/'audit/repositories.csv') if u['ref'].endswith('real-engineering-512-import'))
 blob='experiments/real_engineering_512_import/real_512_connections.csv'
 prior=subprocess.check_output(['git','-C',str(rp),'show',tip+':'+blob])
 assert prior.replace(b'\r\n',b'\n')==src512.read_bytes().replace(b'\r\n',b'\n')
 rows=[];ports={}
 for i in range(1,513):
  t=original[i];u=new[i];data=dict(u,interface_z_mm=.025+(int(u['source_row'])-1)*.5)
  for tag in ['source','target']:
   o=remap[t[tag+'_endpoint']]
   assert int(o['route_id'])==i and o['role']==tag and o['handle']==t['handle'] and o['source_file']==t['source_file']
   assert o['mapped_endpoint_id']==u[tag+'_endpoint'] and o['side']==o['mapped_side']==u[tag+'_side']
   assert int(o['mapped_row'])==int(t['source_layer']) and int(o['mapped_rank'])==int(o['local_port_rank'])
   y=5.625+9*(int(o['mapped_connector'][1:])-1)+.25*(int(o['mapped_column'])-1)
   x=0 if o['mapped_side']=='W' else 150
   assert abs(float(o['mapped_x_mm'])-x)<1e-8 and abs(float(o['mapped_y_mm'])-y)<1e-8
   assert abs(float(o['mapped_z_mm'])-data['interface_z_mm'])<1e-8
   data.update({tag+'_x_mm':x,tag+'_y_mm':y})
  ports[i]=data
  assert u['source_side']!=u['target_side'] and u['relation']=='opposite'
  rows.append(dict(id=i,source_file=t['source_file'],handle=t['handle'],from_original=t['source_endpoint'],to_original=t['target_endpoint'],from_mpo=u['source_endpoint'],to_mpo=u['target_endpoint'],pair_preserved=True))
 table('transfer_pairs.csv',rows)
 dump(folder/'mapped.json',dict(import_commit=tip,git_blob=blob,source_sha=sha(src512),mapped_sha=sha(mapped),port_mapping_sha=sha(portmap),pairs=len(rows),distinct=len(mm),source_planes=dict(Counter(v['source_layer'] for v in original.values())),route_id_and_direction=True,rank_preserved=True))
 print('512 confirmed',flush=True);return ports
def checkall():
 ports=confirm();rows=[];refs={}
 for z in c(f/'geo_transfer.csv')+c(f/'geo_transfer_arms.csv'):
  p=R3/P(z['relative_path']).relative_to('1217-report-materials');assert sha(p)==z['sha256']
  refs[z['stage']]=p
 if (folder/'cold_v2/runs.csv').is_file():
  for v in c(folder/'cold_v2/runs.csv'):
   if v['passed']=='True':refs[v['run']]=folder/'cold_v2'/v['run']/'routes.json'
 for k,p in refs.items():
  rr=geom(p);gm,metrics,events=board_metrics(rr,ports)
  assert gm['routed']==512
  dy=max((abs(z) for i,z in height_steps(rr)),default=0)
  assert dy<450.00001
  if k.startswith('E'):
   vr=j(rb/'05_validation'/(k+'.json'))
   assert vr['full_solution_pass'] and vr['route_sha256']==sha(p)
  else:
   vr=j(p.parent/'validation.json')
   assert vr['passed'] and vr['geometry_sha256']==sha(p)
  print(k,gm['same_height_events'],gm['transitions'],dy,flush=True)
  rows.append(dict(stage=k,**gm,max_step_um=dy,geometry=ref(p),sha256=sha(p),native_checks=True))
 table('transfer_recount.csv',rows)
def history():
 sand=w/'transfer_archive'
 shutil.copytree(rb,sand/rb.name,dirs_exist_ok=True)
 shutil.copytree(origin,sand/origin.name,dirs_exist_ok=True)
 work=sand/rb.name
 env=dict(os.environ,REAL512_1130=str(R2.resolve()),OPENBLAS_NUM_THREADS='1')
 def job(x):
  k,args=x
  cmd=[sys.executable,'-B',str(work/'02_algorithm'/args[0]),*args[1:]]
  t=time.perf_counter()
  with (folder/(k+'.log')).open('wb') as fp:proc=subprocess.run(cmd,cwd=sand,env=env,stdout=fp,stderr=subprocess.STDOUT)
  result=dict(cmd=cmd,label=k,cwd=str(sand),rc=proc.returncode,elapsed=time.perf_counter()-t)
  if k!='test':
   sub=next((work/'03_experiments').glob(k[:2]+'_*'))
   path=sub/k if '-' in k else sub
   out=path/'validation.json'
   if out.exists():
    y=j(out)
    result.update(passed=y['passed'],complete=y['full_solution_pass'],verified_hash=sha(path/'routes_l3d.json')==y['routes_export_sha256']==j(rb/'05_validation'/(k+'.json'))['route_sha256'],event_count=y['summary']['events'])
    shutil.copyfile(out,folder/(k+'_validation.json'))
  print(k,result.get('complete'),proc.returncode,r(folder/(k+'.log'))[-110:],flush=True);return result
 tests=[('test',['test_acceptance.py','-v'])]
 for k in ['E1','E2','E3','E4-A','E4-B','E4']:tests.append((k,['validate.py',k[:2]]+(['--arm',k] if '-' in k else [])))
 with concurrent.futures.ThreadPoolExecutor(2) as pool:jobs=list(pool.map(job,tests))
 dump(folder/'historical_run.json',jobs)
if __name__=='__main__':
 run_log('transfer');checkall()
 if 'legacy' in sys.argv:history()
