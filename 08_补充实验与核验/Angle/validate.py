"""Checks use separate processes, one for the frozen project geometry checker and one for standard-library analytic intersections."""
from pathlib import Path
import sys,json,csv,subprocess,concurrent.futures,time,os,datetime,hashlib
tool=Path(sys.argv[1]).resolve();workspace=Path(sys.argv[2]).resolve()
base=tool/'experiments/COLD_START_20_HEIGHT_1024/07_g123/run_xyz_joint_1024_20h/baseline_authoritative'
angle=tool/'four_side_1024/fanout1024/xyzrouter/g5/validate_g5_angle.py'
code="""import sys
from four_side_1024.fanout1024.coldstart20 import bootstrap as B
B.assert_20_height_profile('g5')
from four_side_1024.fanout1024.xyzrouter import validate_xyz as V
sys.exit(V.main(['--run-dir',sys.argv[1],'--out-dir',sys.argv[2],'--baseline-dir',sys.argv[3],'--manual-policy','fully_optimizable']))"""
def job(tag):
    path=workspace/tag;info=[]
    for typ,args in [('angle',[angle,'--run-dir',path,'--out-dir',path/'angle','--theta-min','45' if tag in ['G6','G7'] else '5']),('xyz',['-c',code,path,path/'xyz',base])]:
        cmd=[sys.executable,'-B',*map(str,args)]
        t=time.perf_counter()
        stamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
        with (path/(typ+'.log')).open('wb') as f:
            x=subprocess.run(cmd,cwd=tool,stdout=f,stderr=subprocess.STDOUT,env=dict(os.environ,OPENBLAS_NUM_THREADS='1',PYTHONUTF8='1'))
        info.append(dict(name=typ,args=cmd,cwd=str(tool),start=stamp,rc=x.returncode,elapsed_s=time.perf_counter()-t,input_hash=hashlib.sha256((path/'routes_l3d.json').read_bytes()).hexdigest()))
        (path/'checks.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')
        print(tag,typ,x.returncode,info[-1]['elapsed_s'],flush=True)
if __name__=='__main__':
    with concurrent.futures.ThreadPoolExecutor(2) as ex:list(ex.map(job,sys.argv[3:] or ['G6','G5','G7','G4']))

