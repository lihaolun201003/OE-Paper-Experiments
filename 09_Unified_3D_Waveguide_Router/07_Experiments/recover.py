"""Separate numerical re-export after a documented ambiguous terminal-height check.
No change to the locked program or its original output. Recompute a whole branch.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from wg import *
import extended,nominal,engine,catalogue,campaign,subprocess,psutil,traceback,argparse,contextlib
from design import *
def invoke(root,name):
    # Only this process uses the exact-plane output writer.
    catalogue.Reader=nominal.NominalReader
    try:
        seed,arm,k=name.split('/')
        extended.do_task(root,int(seed),arm,k)
    finally:catalogue.Reader=nominal.OriginalReader

def replay(source,root,branch):
    src=source/branch;seed,arm=branch.split('/')
    old=extended.check(source);require(branch in old['order'],'not requested')
    failed=next(k for k in old['order'][branch] if (src/k/'failure.json').exists())
    require(arm.startswith('B'),'this type of recovery starts with an empty board')
    original=read(src/failed/'validation.json')
    require(original['routed']==1024 and original['unresolved'] and not original['violations'],'only for unresolved complete boards')
    if not(root/'lock.json').exists():
        q=dict(old);q['order']={branch:q['order'][branch]};q['arms']=[arm];q['seeds']=[int(seed)]
        q['code'].update({rel(p):sha(p)for p in [Path(__file__),BASE/'06_Validation/nominal.py',ROOT/'NUMERICAL_REPLAY.md']})
        q.update(utc=timestamp(),reason='re-export terminal caps on exact planes',original_run=rel(src),original_validation=sha(src/failed/'validation.json'),failed=failed)
        write(root/'lock.json',q)
    q=extended.check(root)
    require(q['original_run']==rel(src),'different branch')
    for stage in q['order'][branch]:
        k=branch+'/'+stage;dest=root/k
        if (dest/'done.json').exists():
            for name,h in read(dest/'done.json')['outputs'].items():require(sha(dest/name)==h,'changed replay artifact')
            continue
        campaign.archive_interrupted(root,k)
        ensure(dest)
        with (dest/'process.log').open('wb')as h:
            begin=timestamp()
            code=subprocess.run([sys.executable,'-B','-u',str(Path(__file__).resolve()),'task','--name',root.name,'--key',k],stdout=h,stderr=subprocess.STDOUT,cwd=BASE).returncode
        compare=[]
        for name in ('initial.moves','final.moves','evaluations.csv','transactions.csv','trials.moves'):
            if (src/stage/name).exists():
                equal=sha(src/stage/name)==sha(dest/name)
                require(equal,('different native schedule',stage,name))
                compare.append(name)
        appendlog(root/'queue.jsonl',dict(start_utc=begin,stage=k,unchanged_native_files=compare,rc=code))
        print(k,code,compare,flush=True)
        require(code==0,'see '+rel(dest/'process.log'))
    write(root/'summary.json',dict(source=rel(src),results=rel(root/branch),unchanged_schedules_through=failed,conditions='secondary sensitivity only, failed original retained',outcomes=read(root/branch/'fresh/summary.json')))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('command',choices=['task','replay'])
    a.add_argument('--name',required=True);a.add_argument('--key',required=True)
    opt=a.parse_args();r=ensure(location(opt.name))
    if opt.command=='task':invoke(r,opt.key)
    else:replay(RESULTS/'extended',r,opt.key)
