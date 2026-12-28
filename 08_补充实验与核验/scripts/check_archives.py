"""Read-only cross-checks. Run from project root. Historical outputs are never regenerated in their original paths."""
import os,sys,time,json,subprocess,shutil,hashlib,concurrent.futures,datetime
from pathlib import Path
A=Path(__file__).resolve().parents[1];root=A.parents[3];w=root/'tmp/oe_audit_1228'
rev=root/'OE_Paper/Revision_03'
dest=A/'checks'
assert (root/'experiments').is_dir()
def check(item):
    name,cwd,cmd=item
    args=[sys.executable,'-B',*cmd]
    t=time.perf_counter();start=datetime.datetime.now(datetime.timezone.utc).isoformat()
    with (dest/(name+'.log')).open('wb') as f:
        proc=subprocess.run(args,cwd=cwd,stdout=f,stderr=subprocess.STDOUT,env=dict(os.environ,PYTHONUTF8='1',OPENBLAS_NUM_THREADS='1'))
    d=dict(name=name,cwd=str(cwd),command=args,sha256=hashlib.sha256((cwd/cmd[0]).read_bytes()).hexdigest(),started=start,elapsed_s=round(time.perf_counter()-t,3),rc=proc.returncode)
    print(name,d['rc'],d['elapsed_s'],flush=True)
    (dest/(name+'.json')).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8')
    return d
if __name__=='__main__':
    for sub in ['03_Supplementary/Supporting_Data','02_Figures/data','02_Figures/code']:
        shutil.copytree(rev/sub,w/'Rev'/sub,dirs_exist_ok=True,ignore=shutil.ignore_patterns('PDF','PNG','SVG','__pycache__'))
    exp=root/'experiments'
    jobs=[('library_complete',exp/'optimize_1024',['verify.py'])]
    jobs.extend([(s,w/'Rev/03_Supplementary/Supporting_Data',[s+'.py']) for s in ['replay','comparisons','check_bounds','replay_selection','local_checks','order_check']])
    jobs+=[('heights',w/'Rev/02_Figures/code',['level_exclusion.py'])]
    shutil.copytree(exp/'direct_8204',w/'experiments/direct_8204',dirs_exist_ok=True,ignore=shutil.ignore_patterns('*.zip','__pycache__'))
    for sub in ['zero_crossing_1024','ten_ideas_1024','elegant_3d_1024','optimize_1024']:
        shutil.copytree(exp/sub,w/'experiments'/sub,dirs_exist_ok=True,ignore=shutil.ignore_patterns('*.zip','*.exe','*.png','__pycache__','work','runs','evidence'))
    jobs+=[('turn_'+k,w/'experiments/direct_8204',['run.py','--out','study/'+k,'--verify']) for k in ['A','B','C','B80']]
    with concurrent.futures.ThreadPoolExecutor(3) as ex:report=list(ex.map(check,jobs))
    (dest/'archive_checks.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')

