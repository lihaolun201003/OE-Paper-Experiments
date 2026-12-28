"""Replay the compiled routing studies in a new directory from the recorded inputs only.
No path in the evidence directory is opened for writing. See README for Zig setup."""
from pathlib import Path
import argparse,datetime,os,sys,subprocess,csv,json,hashlib,shutil,time,traceback
A=Path(__file__).resolve().parents[1]
def js(path):return json.loads(path.read_bytes())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def getcsv(path):
    with path.open('r',encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
jobs={
 'cold':('P0','run.py','P0/cold',['moves.txt','routes.json','channel_metrics.csv','validation.json']),
 'joint':('P1','factorial.py','P1/runs',['moves.txt','routes.json','channel_metrics.csv','evaluations.csv','validation.json']),
 'first':('FirstPass','packing.py','FirstPass/runs',['partial_moves.txt','partial.json','channel_metrics.csv','evaluations.csv','validation.json','missing.txt']),
 'returns':('Warm','sweep.py','Warm/runs',['choices.txt','calls.csv','changes.csv','routes.json','channel_metrics.csv','validation.json']),
 'transfer':('Transfer/router_v2','run.py','Transfer/cold_v2',['moves.txt','routes.json','channel_metrics.csv','validation.json'])}
def inputs(folder,group):
    files=[]
    for src,logs in [('P0','P0/cold'),('Transfer/router_v2','Transfer/cold_v2')]:
        if (src=='P0'and group!='transfer')or(src.startswith('Transfer')and group in ('all','transfer')):
            for name,h in js(A/logs/'run.json')['sha_inputs'].items():
                assert sha(A/src/name)==h,src+'/'+name
                files.append(Path(src)/name)
    for name,items in [('joint',['factorial.cpp','protocol.json','factorial.py']),('first',['packing.cpp','protocol.json','packing.py']),('returns',['original.json.gz','sweep.cpp','protocol.json','sweep.py','warmcheck.py'])]:
        if group in ('all',name):files.extend(Path(jobs[name][0])/x for x in items)
    record={}
    for file in files:
        new=folder/file
        assert new.resolve().is_relative_to(folder)
        new.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(A/file,new)
        record[file.as_posix()]=sha(new)
    return record
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True,help='New empty destination outside this package')
    p.add_argument('--zig',type=Path,required=True,help='Path to Zig 0.13.0 compiler')
    p.add_argument('--group',choices=[*jobs,'all'],default='cold')
    args=p.parse_args()
    if not __debug__:raise RuntimeError('Do not use -O')
    base=args.out.resolve()
    if base.is_relative_to(A.parent)or base.exists():raise ValueError('Supply a new path outside 03')
    zig=args.zig.resolve(strict=True)
    require=subprocess.check_output([str(zig),'version'],text=True).strip()
    if require!='0.13.0':raise RuntimeError('Archived compiler version: Zig 0.13.0')
    base.mkdir(parents=True)
    private=base/'temp'
    private.mkdir()
    env={**os.environ,**{k:str(private)for k in ('TEMP','TMP','TMPDIR')},'PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'}
    env.setdefault('ZIG_GLOBAL_CACHE_DIR',str(base/'cache'))
    env.setdefault('ZIG_LOCAL_CACHE_DIR',str(base/'local'))
    meta=dict(request=[sys.executable,'-B',*sys.argv],driver_sha256=sha(Path(__file__)),started=stamp(),sources=inputs(base,args.group),zig_version=require,steps=[],matches=[])
    def save():
        (base/'reproduction.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding='utf8')
    def run(cmd,key):
        log=base/(key+'.log')
        t=time.perf_counter()
        step=dict(cmd=list(map(str,cmd)),cwd=str(base),started=stamp(),log=log.name)
        with log.open('xb')as f:proc=subprocess.run(cmd,cwd=base,env=env,stdout=f,stderr=subprocess.STDOUT)
        step.update(rc=proc.returncode,seconds=time.perf_counter()-t)
        meta['steps'].append(step);save()
        if proc.returncode:raise RuntimeError('See '+str(log))
    save()
    order=list(jobs)if args.group=='all'else (['cold',args.group] if args.group in ('joint','first')else [args.group])
    try:
        for name in order:
            src,driver,reference,expected=jobs[name]
            saved=A/reference
            dest=base/reference
            print(name,'starting',stamp(),flush=True)
            run([sys.executable,'-B','-u',base/src/driver,'--out',dest,'--zig',zig],name)
            records=getcsv(saved/'runs.csv')
            assert {i['run'] for i in records}=={i['run'] for i in getcsv(dest/'runs.csv')}
            for row in records:
                folder=dest/row['run']
                if name=='returns':
                    # The original checker expects blank historical labels. Keep that rejection,
                    # then use the archived label-aware checker on exactly the same routes.
                    assert 'ValueError: net identity' in (folder/'check.log').read_text(encoding='utf8',errors='replace')
                    run([sys.executable,'-B',base/src/'warmcheck.py',folder/'routes.json','20'],'labels_'+row['run'])
                for leaf in expected:
                    before=saved/row['run']/leaf
                    fresh=folder/leaf
                    record=dict(file=fresh.relative_to(base).as_posix(),archive=sha(before),fresh=sha(fresh))
                    record.update(match=record['archive']==record['fresh'])
                    meta['matches'].append(record)
            print(name,len(records),'runs compared, cumulative byte matches',sum(x['match']for x in meta['matches']),flush=True)
            save()
        meta.update(complete=True,identical=all(x['match']for x in meta['matches']))
        if not meta['identical']:raise RuntimeError('Byte difference: see reproduction.json, retain the new output for inspection.')
    except Exception:
        meta.update(error=traceback.format_exc());raise
    finally:
        meta.update(finished=stamp());save()
if __name__=='__main__':main()

