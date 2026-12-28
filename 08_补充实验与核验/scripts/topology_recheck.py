"""Use historical validators on new disposable copies. Separate 20 and 21 physical heights."""
from oe_data import *
import concurrent.futures,shutil
src=HC/'04_initial_3d_and_e5_repair/nonc4_programme'
cases={('H20', 'C4'):HC/'03_fanout_and_xy/run_initial_20h', ('H20','Family_ID'):a/'Topology/results/E1_family_pure'}
cases.update({('H20',p.name):p for p in sorted(src.glob('E*')) if (p/'assignment_1024.csv').exists()})
cases.update({('H21',p.name):p for p in sorted(campaign.glob('*')) if p.name.startswith(('E','S_')) and (p/'assignment_1024.csv').exists()})
ds=a/'Topology/validation'
def one(key):
 tag,code=key
 p=cases[key]
 if not (p/'routes_l3d.json').is_file():return
 path=ds/(tag+'_'+code)
 path.mkdir(parents=True,exist_ok=True)
 for name in ['assignment_1024.csv','routes_l3d.json','layer_planes.json','physical_layer_stack.json','process_rules.json','fanout_selected.json','fanout_validation.json','failed_routes.json','manual_frozen_check.json','final_stats.json']:
  if (p/name).is_file():shutil.copy2(p/name,path/name)
 if tag=='H20':
  cwd=w/'topo'
  prog="import sys;from pathlib import Path;from four_side_1024.fanout1024.coldstart20 import run_nonc4 as n;n.B.assert_20_height_profile('matched');z=n._validate_dir(n._nonc4(),Path(sys.argv[1]),print);sys.exit(int(not z['validation_pass']))"
 else:
  cwd=D2.resolve()
  prog="import sys;from four_side_1024.fanout1024.nonc4 import validate_nc as n;z=n.validate_experiment(sys.argv[1]);sys.exit(int(not z['validation_pass']))"
 cmd=[sys.executable,'-B','-c',prog,str(path)]
 start=datetime.datetime.now(datetime.timezone.utc).isoformat()
 with (path/'validation.log').open('wb') as f:proc=subprocess.run(cmd,cwd=cwd,stdout=f,stderr=subprocess.STDOUT)
 dump(path/'command.json',dict(cmd=cmd,cwd=str(cwd),rc=proc.returncode,start=start,original=ref(p/'routes_l3d.json'),input_sha=sha(p/'routes_l3d.json')))
 if (path/'validation.json').exists():
  z=j(path/'validation.json')
  print(key,z.get('validation_pass'),z.get('violation_kinds'),flush=True)
 else:print(key,r(path/'validation.log')[-440:],flush=True)
if __name__=='__main__':
 run_log('topology_recheck')
 with concurrent.futures.ThreadPoolExecutor(3) as pool:list(pool.map(one,cases))
