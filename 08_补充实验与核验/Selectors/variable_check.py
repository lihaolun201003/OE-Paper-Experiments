"""Independent supplementary variable-radius program. The project tests are separately recorded, including fixed-radius failures."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from oe_data import *
import concurrent.futures
here=a/'Selectors'
def work(k):
 p=here/'runs'/k
 src=p/'routes_l3d.json'
 if k=='V':src=V/'routes_l3d.json'
 out=here/'radius'/k
 out.mkdir(exist_ok=True,parents=True)
 cmd=[sys.executable,'-B',str((V/'04_validation/validate_candidate.py').resolve()),'--routes',str(src.resolve()),'--label',k,'--out',str(out),'--theta-min','5','--skip-frozen']
 start=time.perf_counter()
 with (out/'log.txt').open('wb') as fp:pr=subprocess.run(cmd,cwd=out,env=dict(os.environ,WAVEGUIDE_ROUTER_ROOT=str((w/'topo').resolve())),stdout=fp,stderr=subprocess.STDOUT)
 dump(out/'invocation.json',dict(cmd=cmd,seconds=time.perf_counter()-start,rc=pr.returncode,sha256=sha(src)))
 print(k,pr.returncode,r(out/'log.txt')[-420:],flush=True)
if __name__=='__main__':
 run_log('variable_check')
 with concurrent.futures.ThreadPoolExecutor(2) as pool:list(pool.map(work,['V_N','V_M','V']))
