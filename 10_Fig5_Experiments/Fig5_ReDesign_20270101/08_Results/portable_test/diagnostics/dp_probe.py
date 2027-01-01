from pathlib import Path
import sys,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from study import *
from concurrent.futures import ThreadPoolExecutor
dest=BASE/'diagnostics';campaign=sys.argv[1] if len(sys.argv)>1 else 'formal';root=RESULTS/campaign
exe=dest/('dp_probe.exe' if os.name=='nt'else'dp_probe')
build=read(engine.BUILD/'build.json');cc=build['command'][:-3]
env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=str(engine.BUILD/'global'),ZIG_LOCAL_CACHE_DIR=str(engine.BUILD/'local'),TEMP=str(dest),TMP=str(dest))
if not exe.exists() or exe.stat().st_mtime<(dest/'dp_probe.cpp').stat().st_mtime:
    subprocess.run(cc+[str(dest/'dp_probe.cpp'),'-o',str(exe)],cwd=BASE,env=env,check=True)
def work(s):
    d=root/str(s);u=d/'D0';folder=ensure(dest/campaign/str(s));out=folder/'height_probe.csv'
    assert read(u/'validation.json')['passed']
    args=[exe,root/'shared/F/catalog.bin',d/'sa/labels.in',u/'final.moves',out]
    subprocess.run(list(map(str,args)),check=True)
    write(folder/'manifest.json',{rel(p):sha(p)for p in args+[dest/'dp_probe.cpp']})
    data=rows(out);ck=rows(u/'channels.csv')
    assert len(data)==1024 and all((r['route_id'],r['initial_lifts'])==(q['route_id'],q['transitions'])for r,q in zip(data,ck))
    return dict(seed=s,n=len(data),basic=sum(int(r['basic_feasible'])for r in data),sequence=sum(int(r['sequence_feasible'])for r in data),basic_calls=1024,sequence_calls=1024)
with ThreadPoolExecutor(2)as pool:
    stats=list(pool.map(work,[1909] if 'pilot' in campaign else CFG['seeds']))
table(dest/campaign/'dp_summary.csv',stats)
print(stats)
