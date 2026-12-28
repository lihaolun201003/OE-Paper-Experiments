"""Use the compressed P0 candidate inputs only, without loading any result from other arms."""
from pathlib import Path
import sys,os,json,csv,gzip,shutil,subprocess,datetime,traceback,argparse,concurrent.futures
ROOT=Path(__file__).resolve().parent
p0=ROOT.parent/'P0'
sys.path.insert(0,str(p0))
from run import system,now,assess,sha,table,write
P=json.loads((ROOT/'protocol.json').read_bytes())
def main():
    cli=argparse.ArgumentParser();cli.add_argument('--zig',required=True);cli.add_argument('--out',type=Path,required=True);cli.add_argument('--source',type=Path,default=p0/'cold')
    args=cli.parse_args();out=args.out.resolve();src=args.source.resolve()
    if out.exists() and any(out.iterdir()):raise ValueError('choose a fresh path')
    (out/'work').mkdir(parents=True)
    raw=json.loads((src/'generated.json').read_bytes())['inputs']
    for name,h in raw.items():
        r=out/'work'/name
        with gzip.open(src/'work'/(name+'.gz'),'rb') as f,r.open('wb') as t:shutil.copyfileobj(f,t)
        assert sha(r)==h
    exe=out/'packing.exe'
    meta=dict(command=sys.argv,cwd=str(Path.cwd()),start_utc=now(),source=str(src),p0_sha256=sha(src/'run.json'),inputs=raw,definitions=sha(ROOT/'protocol.json'),code=sha(ROOT/'packing.cpp'),driver=sha(Path(__file__)))
    write(out/'run.json',meta)
    m=system(out,[args.zig,'c++','-std=c++17','-O3','-DNDEBUG',ROOT/'packing.cpp','-o',exe],out,out/'compile.log')
    if m['returncode']:raise RuntimeError((out/'compile.log').read_text()[-600:])
    def task(t):
        seed,arm=t
        tag=f'{seed}_{arm}';entry=out/tag;entry.mkdir()
        le=P['arms'][arm]
        row=dict(run=tag,seed=seed,arm=arm,max_admitted=le)
        cmd=[exe,tag,str(seed),'.286','0','1','.003','.008','0',str(le),'0']
        m=system(entry,cmd,out,entry/'search.log',out/'work/board.in')
        row.update(search_s=m['elapsed_s'],returncode=m['returncode'])
        try:
            assert m['returncode'] in [0,2]
            row.update(assess(entry,entry,20,m['returncode']==2))
            v=json.loads((entry/'validation.json').read_bytes())
            assert sorted(map(int,(entry/'missing.txt').read_text().split()))==v['missing_ids']
            choices={}
            trace=list(csv.DictReader((entry/'evaluations.csv').open()))
            for x in trace:
                ls=choices.setdefault(int(x['id']),[])
                if int(x['feasible']):ls.append(int(x['lifts']))
            assert len(choices)==816 and sum(bool(t) and min(t)<=le for t in choices.values())==row['routed']-208 and row['max_lifts']<=le
            row.update(calls=len(trace),shadow_multiple_only=sum(1 for t in choices.values() if t and min(t)>2),no_option=sum(not t for t in choices.values()),geometry_valid=v['clearance']['pass_'],analysis=True)
        except Exception:
            row['analysis']=False;(entry/'failure.log').write_text(traceback.format_exc(),encoding='utf8')
        write(entry/'summary.json',row);print(row,flush=True)
        return row
    with concurrent.futures.ThreadPoolExecutor(2) as ex:
        rs=list(ex.map(task,[(s,arm) for s in P['pairs'] for arm in P['arms']]))
    table(out/'runs.csv',rs)
    for s in P['pairs']:
        def keys(n):return [(x['id'],x['key']) for x in csv.DictReader((out/(str(s)+'_'+n)/'evaluations.csv').open())]
        assert keys('OneExcursion')==keys('Multiple')
    write(out/'disposition.json',dict(end=now(),failed=[r['run'] for r in rs if not r.get('analysis')],partial=[r['run'] for r in rs if r.get('missing')]))
if __name__=='__main__':main()
