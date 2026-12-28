"""Use the compressed P0 candidate inputs and initial schedules, without loading any result from other arms."""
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
    exe=out/'factorial.exe'
    meta=dict(command=sys.argv,cwd=str(Path.cwd()),start_utc=now(),source=str(src),p0_sha256=sha(src/'run.json'),inputs=raw,definitions=sha(ROOT/'protocol.json'),code=sha(ROOT/'factorial.cpp'),driver=sha(Path(__file__)))
    write(out/'run.json',meta)
    m=system(out,[args.zig,'c++','-std=c++17','-O3','-DNDEBUG',ROOT/'factorial.cpp','-o',exe],out,out/'compile.log')
    if m['returncode']:raise RuntimeError((out/'compile.log').read_text()[-600:])
    def task(t):
        s,rep,arm=t;u,v=P['arms'][arm];folder=src/f'H20_s{s}'
        start=folder/'moves.txt';geo=folder/'routes.json'
        status=json.loads((folder/'validation.json').read_bytes())
        assert status['passed'] and status['geometry_sha256']==sha(geo)
        tag=f'{s}_{arm}';entry=out/tag;entry.mkdir()
        row=dict(run=tag,start_seed=s,search_seed=rep,arm=arm,change_xy=u,joint=v,start_moves_sha256=sha(start),start_board_sha256=sha(geo))
        m=system(entry,[exe,tag,str(rep),str(u),str(v),str(P['budget']),start],out,entry/'search.log',out/'work/board.in')
        row.update(search_s=m['elapsed_s'],returncode=m['returncode'])
        try:
            assert not m['returncode']
            row.update({k:int(x) for k,x in next(csv.DictReader((entry/'counts.csv').open())).items()})
            row.update(assess(entry,entry,20))
            def keys(path):return [tuple(map(int,l.split()[:2])) for l in path.read_text().splitlines()]
            changes=sum(x!=y for x,y in zip(keys(start),keys(entry/'moves.txt')))
            assert u or changes==0
            assert v or row['multi_committed']==0
            assert row['lifts']==row['final_lifts'] and row['calls']==P['budget'] and row['start_lifts']==status['lifts']
            assert sum(1 for line in (entry/'evaluations.csv').open())==P['budget']+1
            row.update(key_changes=changes,gain=row['start_lifts']-row['lifts'])
        except Exception:
            row['passed']=False;(entry/'failure.log').write_text(traceback.format_exc(),encoding='utf8')
        write(entry/'summary.json',row);print(tag,row.get('gain'),row.get('multi_committed'),row['passed'],flush=True)
        return row
    with concurrent.futures.ThreadPoolExecutor(2) as ex:
        rs=list(ex.map(task,[(s,r,arm) for s,r in P['pairing'] for arm in P['arms']]))
    table(out/'runs.csv',rs)
    write(out/'disposition.json',dict(end=now(),failed=[r['run'] for r in rs if not r['passed']]))
if __name__=='__main__':main()

