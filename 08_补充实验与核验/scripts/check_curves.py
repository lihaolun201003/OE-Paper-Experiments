"""Repeat the continuous-curve checks on a new temporary copy. Inputs are never overwritten."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import os,sys,time,json,hashlib,tempfile,subprocess,shutil,argparse,datetime
A=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def test(one):
    key,checker,source=one
    ref=read(source/'validation.json')
    nlevels=ref['allowed_levels']
    partial=(key=='FirstPass')
    name='partial.json'if partial else 'routes.json'
    start=time.time()
    evidence=source.relative_to(A).as_posix()
    with tempfile.TemporaryDirectory(prefix='oe_geometry_')as fs:
        target=Path(fs)
        shutil.copyfile(source/name,target/name)
        command=[sys.executable,'-B',str(A/checker),str(target/name),str(nlevels)]
        try:
            trace=subprocess.run(command,cwd=target,capture_output=True,env={**os.environ,'PYTHONUTF8':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'},timeout=250)
            if trace.returncode:raise RuntimeError(trace.stderr.decode('utf8','replace')[-850:])
            result=read(target/'validation.json')
            checks=dict(geometry_sha=(sha(target/name)==ref['geometry_sha256']),all_fields=(result==ref),clearance=(result['clearance']['pass_']and result['violations']==0 and result['unresolved']==0),zero=(result['crossings']==0),bounds=(result['min_3d_radius_mm']>=15-1e-7 and result['max_height_change_um']<=450+1e-6),correct_status=(result['passed']==(not partial) and result['complete']==(not partial)),per_channel=(sha(source/'channel_metrics.csv')==sha(target/'channel_metrics.csv')))
            ok=all(checks.values())
            return dict(input=evidence+'/'+name,script=checker,script_hash=sha(A/checker),command=command,checks=checks,ok=ok,complete=ref['complete'],routed=result['routed'],lifts=result['lifts'],elapsed_s=time.time()-start)
        except Exception as e:
            return dict(input=evidence,ok=False,reason=str(e),command=command)
if __name__=='__main__':
    if not __debug__:raise SystemExit('Use Python without -O')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--jobs',type=int,default=2,choices=[1,2,3,4])
    p.add_argument('--report',type=Path,help='New report path, never overwritten')
    p.add_argument('--group',choices=['core','levels','all'],default='core',help='core: 38 original runs, levels: four follow-up runs, all: all 42')
    opt=p.parse_args()
    if opt.report and opt.report.exists():raise FileExistsError(opt.report)
    jobs=[]
    for key,folder,checker,n in [('P0','P0/cold','P0/check.py',5),('P1','P1/runs','P0/check.py',12),('FirstPass','FirstPass/runs','P0/check.py',6),('Warm','Warm/runs','Warm/warmcheck.py',12),('Transfer','Transfer/cold_v2','Transfer/router_v2/check.py',3),('Levels','Levels/runs','Levels/check.py',4)]:
        if opt.group!='all'and (key=='Levels')!=(opt.group=='levels'):continue
        dirs=sorted(t.parent for t in (A/folder).glob('*/validation.json'))
        if len(dirs)!=n:raise RuntimeError(folder+' missing results')
        jobs.extend((key,checker,d)for d in dirs)
    meta=dict(command=[sys.executable,'-B',*sys.argv],start=datetime.datetime.now(datetime.timezone.utc).isoformat(),cwd=str(Path.cwd()),version=sys.version)
    with ThreadPoolExecutor(opt.jobs)as executor:
        rows=[]
        for i,r in enumerate(executor.map(test,jobs)):
            rows.append(r);print(i+1,r['input'],r.get('routed'),r.get('lifts'),'OK' if r['ok']else 'CHECK',flush=True)
    meta.update(rows=rows,ok=sum(x['ok']for x in rows))
    if opt.report:
        with opt.report.open('x',encoding='utf8')as f:json.dump(meta,f,ensure_ascii=False,indent=2)
    print(meta['ok'],'/',len(rows),'matched, including expected partial boards.')
    if not all(x['ok']for x in rows):raise SystemExit(1)

