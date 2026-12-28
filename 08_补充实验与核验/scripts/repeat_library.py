"""Check reproducibility after staging just the two-domain pack, the validators and their dependencies.
Does not read the project tree. Pass a new path to --out. The separate trial copy is discarded on exit."""
from pathlib import Path
import os,sys,datetime,zipfile,tempfile,shutil,subprocess,argparse,json,hashlib,gzip,time,traceback
from restore_snapshots import A,digest
def data(x):return json.loads(x.read_bytes())
def compare(p):
 if p.suffix=='.gz':return hashlib.sha256(gzip.open(p).read()).hexdigest()
 return digest(p)
def main(dest):
 L=A/'Library'
 with tempfile.TemporaryDirectory(prefix='library_isolated_')as temp:
  d=Path(temp);work=d/'test/root/paper/report/08';s=work/'Library';r=d/'verify'
  pack=['P0/protocol.json','P0/input/connectivity_1024.csv','Warm/protocol.json','Warm/original.json.gz','Warm/warmcheck.py','scripts/restore_snapshots.py']
  pack+=[f.relative_to(A).as_posix() for f in (A/'P0/code').rglob('*')if f.is_file()and '__pycache__' not in f.parts]
  pack+=[f.relative_to(A).as_posix() for f in L.iterdir()if f.is_file()]
  for file in pack:
   path=work/file;path.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(A/file,path)
  result=dict(entry=digest(Path(__file__)),command=[sys.executable,'-B',*sys.argv],cwd=os.getcwd(),python=sys.version,started=datetime.datetime.now(datetime.timezone.utc).isoformat(),inputs={k:digest(work/k)for k in pack},processes=[],comparisons=[])
  def write(): (dest/'receipt.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),'utf8')
  for script,tag in [('verify.py','check'),('local_proof.py','clique'),('replay.py','replay')]:
   # Later checks require the membership audit. Both signatures in their protocols apply to
   # that frozen input. Compare the fresh one first, then stage the frozen gzip as prescribed.
   cmd=[sys.executable,'-B','-u',str(s/script),'--out',str(r/tag)]
   then=time.monotonic()
   with (dest/(tag+'.log')).open('wb')as log:
    cp=subprocess.run(cmd,cwd=d,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTHONPATH='',TEMP=temp,TMP=temp,TMPDIR=temp))
   result['processes'].append(dict(cmd=cmd,cwd=str(d),rc=cp.returncode,seconds=time.monotonic()-then))
   write()
   if cp.returncode:raise ValueError(tag)
   items={'check':['result.json','selections.csv','witnesses.csv','candidate_membership.csv.gz'],'clique':['exclusions.csv','local_options.json','minima.csv'],'replay':['chosen.csv','variables.csv.gz','C/primal.npy','F/primal.npy']}[tag]
   for arm in {'check':['C','F','selected'],'clique':[],'replay':['C','F']}[tag]:
    items+=[arm+'/'+k for k in ['routes.json','validation.json','channel_metrics.csv']]
   for x in items:
    reference=compare(L/tag/x);trial=compare(r/tag/x)
    result['comparisons'].append(dict(file=tag+'/'+x,uncompressed=x.endswith('.gz'),reference=reference,replay=trial,same=reference==trial))
   if tag=='check':
    (s/'check').mkdir()
    for x in ['result.json','candidate_membership.csv.gz','C/validation.json']:
     (s/'check'/x).parent.mkdir(exist_ok=True)
     assert compare(L/tag/x)==compare(r/tag/x)
     shutil.copyfile(L/tag/x,s/'check'/x)
   elif tag=='clique':
    assert all(data(L/tag/'result.json')[a]==data(r/tag/'result.json')[a]for a in ['F','C','geometric_intersections','largest_residual_mm'])
   else:
    assert data(r/tag/'result.json')['agrees_with_certificates']
   write()
   print(tag,'verified',len(items),flush=True)
  result['all_identical']=all(t['same']for t in result['comparisons'])
  result['solver_agrees']=True
  write()
if __name__=='__main__':
 if not __debug__:raise SystemExit('Do not run with -O')
 app=argparse.ArgumentParser(description=__doc__);app.add_argument('--out',type=Path,required=True)
 g=app.parse_args().out.resolve();g.mkdir(parents=True,exist_ok=False)
 try:main(g)
 except Exception:
  (g/'failure.log').write_text(traceback.format_exc(),encoding='utf8')
  raise
