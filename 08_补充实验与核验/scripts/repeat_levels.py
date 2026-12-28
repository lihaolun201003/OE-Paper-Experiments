"""Rebuild the four added matched-level runs in a fresh scratch directory. No stored shape may enter the search."""
from restore_snapshots import A,digest
import json,argparse,sys,os,datetime,shutil,csv,subprocess,time
from pathlib import Path
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def main():
 q=argparse.ArgumentParser(description=__doc__);q.add_argument('--out',type=Path,required=True);q.add_argument('--zig',type=Path,required=True)
 opt=q.parse_args();dest=opt.out.resolve();zig=opt.zig.resolve(strict=True)
 dest.mkdir(parents=True,exist_ok=False);src=A/'Levels';local=dest/'src'
 cfg=json.loads((src/'protocol.json').read_bytes())
 inputs=['run.py','raw.py','check.py','protocol.json','input/connectivity_1024.csv']+[p.relative_to(src).as_posix()for p in (src/'code').rglob('*')if p.is_file()and '__pycache__' not in p.parts]
 for file in inputs:
  path=local/file;path.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src/file,path)
  if file!='protocol.json':assert digest(A/'P0'/file)==digest(path)
 assert digest(A/'P0/protocol.json')==cfg['parent']
 meta=dict(driver=digest(Path(__file__)),invocation=[sys.executable,'-B','-u',*sys.argv],cwd=os.getcwd(),inputs={k:digest(local/k)for k in inputs},started=stamp(),python=sys.version)
 target=dest/'data';cmd=[sys.executable,'-B','-u',str(local/'run.py'),'--out',str(target),'--zig',str(zig)]
 meta['command']=cmd
 env=dict(os.environ,PYTHONUTF8='1',PYTHONPATH='',PYTHONDONTWRITEBYTECODE='1')
 with (dest/'repeat.log').open('wb')as fd:rc=subprocess.run(cmd,cwd=dest,env=env,stdout=fd,stderr=subprocess.STDOUT).returncode
 meta.update(returncode=rc,end=stamp())
 if rc==0:
  outputs=[]
  for h,seed in cfg['runs']:
   folder=target/f'H{h}_s{seed}'
   for name in ['moves.txt','partial.json'if (folder/'partial.json').is_file()else 'routes.json','validation.json','channel_metrics.csv']:
    outputs.append(dict(file=(folder/name).relative_to(target).as_posix(),sha256=digest(folder/name)))
  meta['outputs']=outputs
  meta['generation']=json.loads((target/'generated.json').read_bytes())['inputs']
  if (src/'runs').is_dir():meta['matched']=sum(digest(src/'runs'/t['file'])==t['sha256']for t in outputs)
 (dest/'receipt.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False),'utf8')
 print('Replay RC',rc,'outputs',len(meta.get('outputs',[])),'matches',meta.get('matched','deferred'))
 assert rc==0
if __name__=='__main__':main()
