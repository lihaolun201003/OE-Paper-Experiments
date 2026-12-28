"""Repeat raw and factorial studies with a new directory containing just declared inputs and source files. Retain job logs and compare entire byte streams."""
from oe_data import *
import shutil,zipfile
target=P(sys.argv[1]).resolve()
zig=P(sys.argv[2]).resolve()
assert not target.exists() and target.is_relative_to(w)
target.mkdir(parents=True)
run_log('repeat')
files=[a/'P0'/v for v in j(a/'P0/cold/run.json')['sha_inputs']]
files.extend(a/'P1'/v for v in ['factorial.cpp','protocol.json','factorial.py'])
for path in files:
 x=target/path.relative_to(a);x.parent.mkdir(exist_ok=True,parents=True)
 shutil.copy2(path,x)
assert len(list(target.rglob('*.csv')))==1 and sha(next(target.rglob('*.csv')))==sha(raw)
table('isolated_inputs.csv',[dict(name=p.relative_to(a).as_posix(),sha256=sha(p),bytes=p.stat().st_size) for p in files])
commands=[];checks=[]
outroot=a/'checks/repetition'
outroot.mkdir(exist_ok=True,parents=True)
for sub,filename,dirout in [('P0','run.py','cold'),('P1','factorial.py','runs')]:
 end=target/sub/dirout
 cmd=[sys.executable,'-B','-u',str(target/sub/filename),'--out',str(end),'--zig',str(zig)]
 t=time.perf_counter()
 with (outroot/(sub+'.log')).open('wb') as f:pr=subprocess.run(cmd,cwd=target,stdout=f,stderr=subprocess.STDOUT)
 commands.append(dict(cmd=cmd,cwd=str(target),rc=pr.returncode,elapsed=time.perf_counter()-t))
 dump(outroot/'commands.json',commands)
 assert not pr.returncode, r(outroot/(sub+'.log'))[-910:]
 for row in c(end/'runs.csv'):
  assert row['passed']=='True'
  for k in ['moves.txt','routes.json','channel_metrics.csv']+(['evaluations.csv'] if sub=='P1' else []):
   f=end/row['run']/k
   z=a/f.relative_to(target)
   checks.append(dict(experiment=sub,run=row['run'],file=k,sha256_source=sha(z),sha256_repeat=sha(f),identical=f.read_bytes()==z.read_bytes()))
 table('repeat_hashes.csv',checks)
 with zipfile.ZipFile(outroot/(sub+'_repetition.zip'),'w',zipfile.ZIP_DEFLATED) as arch:
  for x in end.rglob('*'):
   if x.is_file() and x.suffix not in ['.exe','.pdb','.lib','.obj'] and 'work' not in x.relative_to(end).parts:
    arch.write(x,x.relative_to(target))
 print(sub,Counter(v['identical'] for v in checks if v['experiment']==sub),flush=True)
assert all(v['identical'] for v in checks)
