"""Portable repeat of source pricing and the bottleneck compensation test. External project data are not used."""
from pathlib import Path
from restore_snapshots import A,digest
import tempfile,sys,shutil,os,traceback,subprocess,argparse,json,hashlib,gzip,datetime,time
def j(path):return json.loads(path.read_bytes())
def data_hash(p):
 if p.suffix=='.gz':
  with gzip.open(p)as f:return hashlib.sha256(f.read()).hexdigest()
 return digest(p)
def main(dest):
 L=A/'Library'
 inputs=list(j(L/'repeat/receipt.json')['inputs'])
 files=['pricing_protocol.json','pricing_inputs.zip','devices.json','devices.zip','compensation_protocol.json','price_sources.py','compensation.py','check_selection.py','check/result.json','replay/C/routes.json','replay/F/routes.json']
 inputs.extend('Library/'+rel for rel in files)
 meta=dict(script=digest(Path(__file__)),command=[sys.executable,'-B','-u',*sys.argv],cwd=os.getcwd(),python=sys.version,inputs={u:digest(A/u)for u in inputs},stages=[],checks=[])
 def save():(dest/'receipt.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding='utf8')
 with tempfile.TemporaryDirectory(prefix='oe_system_')as loc:
  home=Path(loc);new=home/'test/standalone/paper/experiments/08';lib=new/'Library'
  for file in inputs:
   pp=new/file
   pp.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(A/file,pp)
  for script,tag in [('price_sources.py','pricing'),('compensation.py','compensation'),('check_selection.py','selection_check')]:
   call=[sys.executable,'-B','-u',str(lib/script),'--out',str(lib/tag)]
   if script!='check_selection.py':call+=['--jobs','2']
   start=datetime.datetime.now(datetime.timezone.utc).isoformat()
   t=time.monotonic()
   with (dest/(tag+'.log')).open('wb')as log:
    proc=subprocess.run(call,cwd=loc,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,PYTHONPATH='',PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',TEMP=loc,TMP=loc,TMPDIR=loc))
   meta['stages'].append(dict(script=script,cwd=loc,cmd=call,rc=proc.returncode,start=start,seconds=time.monotonic()-t))
   save()
   if proc.returncode:raise RuntimeError(tag)
   paths=sorted(str(p.relative_to(L).as_posix())for p in (L/tag).rglob('*')if p.is_file() and ('.csv'in p.name or p.name in ('routes.json','validation.json')))
   assert set(paths)=={p.relative_to(lib).as_posix()for p in (lib/tag).rglob('*')if p.is_file()and('.csv'in p.name or p.name in ('routes.json','validation.json'))}
   for item in paths:
    i=data_hash(L/item);r=data_hash(lib/item);meta['checks'].append(dict(file=item,unpacked=item.endswith('.gz'),reference=i,repeat=r,identical=i==r))
   for name in ['summary.json','verified.json']:
    if (L/tag/name).is_file():
     ignore={'args','cmd','command','utc','timestamp','cwd'}
     plain=lambda file:{k:v for k,v in j(file).items()if k not in ignore}
     assert plain(L/tag/name)==plain(lib/tag/name)
   save()
   print(tag,len(paths),flush=True)
  meta['identical']=all(u['identical'] for u in meta['checks'])
  save()
  print('Compared',len(meta['checks']),'files, identical',meta['identical'])
if __name__=='__main__':
 if not __debug__:raise SystemExit('Do not run with -O')
 q=argparse.ArgumentParser(description=__doc__);q.add_argument('--out',type=Path,required=True)
 dest=q.parse_args().out.resolve();dest.mkdir(parents=True,exist_ok=False)
 try:main(dest)
 except Exception:
  (dest/'failure.log').write_text(traceback.format_exc(),encoding='utf8');raise
