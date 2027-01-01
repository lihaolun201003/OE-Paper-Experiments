"""Read-only replay of long-budget interventions, including rejected and corrected cases."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from wg import *
from design import *
import campaign,extended,replay,argparse,traceback,concurrent.futures as cf
import itertools

def validate_header(root):
    lk=extended.check(root);parent=RESULTS/lk['parent']
    cfg=campaign.check_lock(parent)
    require(key(cfg)==lk['protocol_hash'],'source protocol')
    if 'original_run' in lk:
        src=BASE/lk['original_run']
        require(sha(src/lk['failed']/'validation.json')==lk['original_validation'],'repair history changed')
        for stage in next(iter(lk['order'].values())):
            dest=root/next(iter(lk['order']))/stage
            if not (dest/'done.json').exists():break
            for name in ('initial.moves','final.moves','evaluations.csv','transactions.csv','trials.moves'):
                if (src/stage/name).exists():require(sha(src/stage/name)==sha(dest/name),'repair changed search')
    return lk,parent,cfg

def check_stage(root,b,k,done):
    seed,arm=b.split('/');seed=int(seed)
    parent,cfg,d,p,flags,labels,common=extended.layout(root,seed,arm)
    order=extended.steps(arm);n=order.index(k);folder=p[k]
    spec=read(folder/'spec.json')
    require(spec['seed']==seed and spec['flags']==flags and spec['stage']==k and spec['arm']==arm,'wrong specification')
    require(spec['previous']==(sha(p[order[n-1]]/'done.json')if n else None),'parent digest')
    require(spec['upstream']=={rel(q):sha(q/'done.json')for q in common} and spec['label_sha256']==sha(labels),'parent or label digest')
    require(spec['parent_lock']==sha(parent/'locked.json'),'wrong parent')
    contents=read(folder/'done.json') if done else {}
    for name,h in contents.get('outputs',{}).items():
        require(sha(folder/name)==h,('artifact changed',folder,name))
    state=dict(run_id=b+'/'+k,completed=done,artifacts=len(contents.get('outputs',{})),seed=seed,arm=arm,stage=k,assignment=labels.parent.name,assignment_sha256=sha(labels))
    if k.startswith('bank'):
        r=read(folder/'catalog.json')
        require(r['extended_from']==sha(p['bank'+str(int(k[-1])-1)]/'catalog.bin'),'projection lineage')
        require(r['sha256']==sha(folder/'catalog.bin'),'bank digest')
        return state
    if k=='fresh':
        if done:
            m=read(folder/'library.json')
            require(m['netlist']==RAW_SHA and m['domain']=='extended_'+arm,'unexpected selection domain')
        return state
    bgt=cfg['budgets'];u=cfg['stage_seed_offset']
    if k=='Z':dp=offset=0;prev=None;bank='bank1'
    elif k=='D3':dp=bgt['zero_dp'];offset=u['zero_dp'];prev='Z';bank='bank1'
    elif k.startswith('R'):
        j=int(k[-1])-1
        dp=bgt['refine_dp'][j];offset=u['refine'][j];prev='R'+str(j) if j else 'D3';bank='bank'+str(j+1)
    else:
        j=int(k[-1])-2
        dp=bgt['pool_dp'][j];offset=u['pool'][j];prev='R'+k[-1];bank='bank'+k[-1]
    t=read(folder/'task.json');a=read(folder/'budget.json')
    require(t['input_sha256']==RAW_SHA and t['binary_sha256']==read(parent/'locked.json')['binary'] and sha(labels)==t['labels_sha256'],'kernel input')
    require(t['flags']=={i:flags[i]for i in t['flags']} and not t['allow_crossings'],'flags')
    require(t['seed']==seed+offset and dp==a['post_dp']==t['dp_budget'],'unpaired seed or budget')
    require(t['catalog']['sha256']==sha(p[bank]/'catalog.bin'),'projection digest')
    if prev:
        require(sha(folder/'initial.moves')==sha(p[prev]/'final.moves')==t['start_sha256'],'not restored from accepted parent')
        if done:require(contents['result']['start_sha256']==sha(p[prev]/'routes.json'),'start geometry')
    else:require(not t['start_sha256'],'hidden start')
    if k.startswith('P'):require(sha(folder/'final.moves')==sha(folder/'initial.moves'),'stationary pool changed')
    s=a['counts'];require(s['calls']==dp+a['initial_dp'] and s['multi_attempted']==s['multi_committed']+s['rolled_back'],'DP or transaction ledger')
    for i,family in enumerate(('conventional','short_s','inclined','through','variable_radius')):
        if not flags[family]:
            require(not any(s[q+str(i)]for q in ('evaluated','installed','retained')),'disabled geometry')
            require(t['catalog']['by_family'][family]==0,'disabled catalog')
    txn=rows(folder/'transactions.csv');entry=rows(folder/'progress.csv')
    ini=next(x for x in entry if x['stage']=='initial');end=entry[-1]
    saved=sum(int(x['before_t'])-int(x['after_t'])for x in txn if x['committed']=='1')
    require(saved==int(ini['transitions'])-int(end['transitions']),'transition ledger')
    require(sum(x['committed']=='1'for x in txn)==s['accepted'],'accepted ledger')
    require(sum(x['committed']=='1' and int(x['n_routes'])>1 for x in txn)==s['multi_committed'],'multi ledger')
    state.update(native_seed=t['seed'],dp=dp,initial_dp=a['initial_dp'],post_leaders=a['post_leaders'],post_repairs=a['post_repairs'],accepted=s['accepted'],multi_committed=s['multi_committed'],rolled_back=s['rolled_back'],saved=saved)
    return state

def run(root,out,workers=2,partial=False):
    lk,parent,cfg=validate_header(root);begin=time.perf_counter()
    out=ensure(out)
    require(out!=root and not out.is_relative_to(root),'separate verification directory')
    completed=[];expected_rejections=[];missing=[];boards=[];libs=[];states=[];blocked=[]
    for b,stages in lk['order'].items():
        stopped=False
        for k in stages:
            relpath=b+'/'+k;d=root/relpath
            if stopped:
                require(not (d/'done.json').exists(),'continued a rejected branch')
                blocked.append(relpath);continue
            ok=(d/'done.json').exists()
            rejected=(d/'failure.json').exists()
            if not ok and not rejected:
                missing.append(relpath);continue
            if rejected:
                if partial and (root/'active.json').exists() and b not in read(root/'progress.json')['failed']:
                    missing.append(relpath);continue
                stopped=True
            states.append(check_stage(root,b,k,ok))
            if ok:completed.append(relpath)
            else:expected_rejections.append(relpath)
            if k=='fresh' and ok:libs.append(('milp',relpath))
            for p in sorted(d.rglob('validation.json')):
                boards.append(('board',p.parent.relative_to(root).as_posix()))
    errors=[];result={'board':[],'milp':[]}
    write(out/'coverage.json',dict(missing=missing,rejected=expected_rejections,blocked=blocked,complete=len(completed)))
    table(out/'ledger.csv',states)
    def dispatch(jobs,n):
        with cf.ProcessPoolExecutor(n)as ex:
            futures={}
            for kind,x in jobs:
                if kind=='milp':
                    path=out/'libraries'/x/'verified.json'
                    if path.exists():
                        saved=read(path)
                        if saved['status_hash']==sha(root/x/'done.json') and saved['checker']==sha(Path(replay.__file__)):
                            result[kind].append(saved['record']);continue
                fut=ex.submit(replay.audit_job,(root,out,kind,x));futures[fut]=(kind,x)
            for i,fut in enumerate(cf.as_completed(futures),1):
                kind,x=futures[fut];_,rec,e=fut.result()
                if e:
                    errors.append(e);appendlog(out/'errors.jsonl',e)
                    print('FAILED',kind,x,e['error'],flush=True)
                else:
                    if kind=='milp':
                        write(out/'libraries'/x/'verified.json',dict(status_hash=sha(root/x/'done.json'),record=rec,checker=sha(Path(replay.__file__))))
                    result[kind].append(rec)
                if i%20==0 or i==len(futures):
                    print(root.name,kind,i,'/',len(futures),'mismatches',len(errors),flush=True)
                    write(out/'progress.json',dict(utc=timestamp(),counts={k:len(z)for k,z in result.items()},errors=len(errors)))
    dispatch(boards,workers);dispatch(libs,min(workers,2))
    for k,x in result.items():table(out/(k+'.csv'),sorted(x,key=lambda w:w.get('run_id',w.get('domain'))))
    rejected=sorted(z['run_id']for z in result['board']if not z['passed'])
    status=dict(utc=timestamp(),source=root.name,tasks=len(completed),failed_tasks=expected_rejections,blocked=len(blocked),pending=len(missing),boards=len(result['board']),rejected_boards=rejected,reported_channels=sum(x['routed']for x in result['board']),libraries=len(result['milp']),recomputed_prices=sum(x['repriced']for x in result['milp']),certificates=sum(x['edge_witnesses']for x in result['milp']),errors=len(errors),elapsed_s=time.perf_counter()-begin)
    write(out/'summary.json',status);print(status,flush=True)
    require(not errors and (partial or not missing),'failed verification jobs or unfinished stages')
    require(all(any(x==r or x.startswith(r+'/') for r in expected_rejections)for x in rejected),'unrecorded rejection')
    require(len(result['board'])==len(boards) and len(result['milp'])==len(libs),'verification coverage')
    return status
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--campaign',nargs='+',default=['extended'])
    p.add_argument('--workers',default=2,type=int)
    p.add_argument('--partial',action='store_true')
    a=p.parse_args()
    for name in a.campaign:run(location(name),RESULTS/(name+'_replay'),a.workers,a.partial)

