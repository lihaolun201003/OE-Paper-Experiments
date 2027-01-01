"""Read-only verification of published artifacts, in processes that do not invoke the router."""
from wg import *
from design import *
import math,random,traceback,concurrent.futures as cf,statistics
from collections import defaultdict,Counter
import numpy as np
import model,verify,continuous as g
from scipy.sparse import load_npz
def check_sa(root,seed):
    cfg=read(root/'protocol.json')['kernel'];d=root/str(seed);src=d/'sa';ref=rows(src/'labels.csv')
    frozen=rows(INP/'reconstructed_ports.csv')
    def pos(r,prefix):
        x,y=[round(float(r[prefix+k+'_mm'])*1000) for k in 'xy']
        return x if y==0 else 150000+y if x==150000 else 450000-x if y==150000 else 600000-y
    endpoints=[sorted((pos(r,'s'),pos(r,'t'))) for r in frozen]
    adj=[[]for r in frozen]
    for i,(l,h)in enumerate(endpoints):
        for j in range(i):
            x,y=endpoints[j]
            if l<x<h<y or x<l<y<h:
                adj[i].append(j);adj[j].append(i)
    require(all(len(a)==int(r['degree'])for a,r in zip(adj,ref)),'degree')
    sym=[int(x['symmetric_layer'])for x in ref];groups=defaultdict(list)
    for j,r in enumerate(frozen):
        if not int(r['locked']):groups[int(r['source_row'])].append(j)
    def energy(z):return sum(z[i]==z[j]for i,a in enumerate(adj)for j in a if j>i)
    def check_load(z):
        for inds in groups.values():require(Counter(z[j]for j in inds)==Counter(sym[j] for j in inds),'unmatched load')
        for k,r in enumerate(frozen):
            if int(r['locked']):require(z[k]==sym[k],'fixed return')
    scores={}
    for m,f in [('symmetric',root/'shared/symmetric'),('greedy',d/'greedy'),('random',d/'random'),('sa',d/'sa')]:
        q=rows(f/'labels.csv');z=[int(x['assigned_layer'])for x in q];check_load(z)
        require(energy(z)==read(f/'assignment.json')['final_score'],'energy mismatch')
        scores[m]=energy(z)
    labels=sym[:];rng=random.Random(seed)
    for inds in groups.values():
        tmp=[labels[i]for i in inds];rng.shuffle(tmp)
        for idx,val in zip(inds,tmp):labels[idx]=val
    require(labels==[int(r['assigned_layer'])for r in rows(d/'random/labels.csv')]==[int(r['start_layer'])for r in ref],'random start mismatch')
    n=cfg['sa_steps'];Ti,Tf=cfg['sa_initial'],cfg['sa_final']
    active=groups[1]+groups[2]
    counts=[[0]*20 for z in labels]
    for z,nb in enumerate(adj):
        for j in nb:counts[z][labels[j]]+=1
    score=best=energy(labels);record=labels[:];k0=0;taken=0
    sets=[set(x)for x in adj]
    with gzip.open(src/'history.csv.gz','rt',encoding='utf-8-sig')as f:
        r=csv.reader(f);next(r);row=next(r)
        require(int(row[0])==0 and int(row[7])==int(row[8])==score,'initial row')
        for k,t in enumerate(r,1):
            i=rng.choice(active);pool=groups[int(frozen[i]['source_row'])]
            j=rng.choice(pool)
            while labels[i]==labels[j]:j=rng.choice(pool)
            require(i+1==int(t[2])and j+1==int(t[3]) and int(t[0])==k,'SA ids')
            a,b=labels[i],labels[j]
            delta=counts[i][b]+counts[j][a]-counts[i][a]-counts[j][b]-2*(i in sets[j])
            temp=Ti*(Tf/Ti)**((k-1)/max(n-1,1))
            allowed=delta<=0 or rng.random()<math.exp(-delta/temp)
            require(abs(temp-float(t[1]))<1e-13 and delta==int(t[4]) and allowed==int(t[5]),'temperature/rejection')
            if allowed:
                for x in adj[i]:counts[x][a]-=1;counts[x][b]+=1
                for x in adj[j]:counts[x][b]-=1;counts[x][a]+=1
                labels[i],labels[j]=b,a;taken+=1;score+=delta
                if score<best:best=score;record=labels[:];k0=k
            require([taken,score,best,k0]==list(map(int,t[6:])),'SA state')
    require(k==n and record==[int(r['assigned_layer'])for r in ref]and score==energy(labels),'SA result')
    info=read(src/'assignment.json');require(taken==info['accepted_moves'] and best==scores['sa'],'SA result record')
    return dict(seed=seed,graph_edges=sum(map(len,adj))//2,sweeps=n,accepted=taken,rejected=n-taken,best_iteration=k0,terminal_score=score,**scores)

def metalog(root,job):
    # Log checks independent of timing. Counts of accepted actions must reconcile.
    k=job['id'];p=root/k
    if job['kind']!='route':return
    b=read(p/'budget.json');ct=b['counts'];rot=rows(p/'transactions.csv')
    commits=[z for z in rot if z['committed']=='1']
    multi=[z for z in rot if int(z['n_routes'])>1]
    require(ct['accepted']==len(commits) and len(multi)==ct['multi_attempted'] and sum(z['committed']=='1' for z in multi)==ct['multi_committed'],'transaction audit')
    tr=rows(p/'progress.csv')
    x=next(z for z in tr if z['stage']=='initial')
    saved=sum(int(z['before_t'])-int(z['after_t'])for z in commits)
    require(int(x['transitions'])-int(tr[-1]['transitions'])==saved,'transition ledger')
    require(int(x['crossings'])-int(tr[-1]['crossings'])==sum(int(z['before_crossings'])-int(z['after_crossings'])for z in commits),'crossing ledger')
    require(ct['calls']==int(x['calls'])+job['dp'],'budget')
    if job.get('start'):
        sv=root/job['start']
        require(sha(p/'initial.moves')==sha(sv/'final.moves'),'wrong starting solution')
        require(read(p/'done.json')['result']['start_geometry']==sha(sv/'routes.json'),'start hash')
    else:require(not read(p/'task.json')['start_sha256'],'unexpected input')
    if job['mode']=='factorial':
        require(job['joint']or not multi,'unexpected joint move')
        if not job['move_xy']:
            ord0=[z.split()[:2]for z in (p/'initial.moves').read_text().splitlines()]
            ord1=[z.split()[:2]for z in (p/'final.moves').read_text().splitlines()]
            require(ord0==ord1,'fixed XY changed')
    return dict(run_id=k,dp=b['post_dp'],start_t=int(x['transitions']),end_t=int(tr[-1]['transitions']),saved=saved,committed=len(commits),multi_accepted=ct['multi_committed'],rolled_back=ct['rolled_back'],committed_multi_savings=sum(int(z['before_t'])-int(z['after_t'])for z in commits if int(z['n_routes'])>1))

def paired_work(root,seed):
    # The physical windows and native proposal tickets are paired, not their outcomes.
    d=root/str(seed);templates=[];ids=[];audit=[]
    for j,tags in enumerate([PERMITTED,ISOLATED]):
        for k in tags:
            p=d/k;mark=read(p/'budget.json')['initial_dp']
            with (p/'evaluations.csv').open('rt',encoding='utf8')as f:
                order=[int(r['leader']) for r in csv.DictReader(f)if int(r['call'])>mark]
            if k==tags[0]:reference=order
            require(order==reference,('unpaired proposals',seed,k))
        audit.append(key(reference))
    for k in WINDOWS:
        w=rows(d/k/'windows.csv')
        z=[(x['route_id'],x['first'],x['last'],x['turn_deg'],x['delta_um'],x['slots'])for x in w]
        if k==WINDOWS[0]:turn=z
        require(turn==z,'window mismatch')
    for k in DI:
        ids.append(sha(d/k/'initial.moves'))
        require(read(d/k/'budget.json')['post_dp']==read(root/'protocol.json')['budgets']['zero_dp'],'D-I budget')
    require(len(set(ids))==1,'different starts')
    return dict(seed=seed,allowed_order=audit[0],local_order=audit[1],window_hash=key(turn),window_count=len(turn),D_start=ids[0])

def milp(root,task):
    # Certificate audit with no use of in-memory optimization state.
    d=root/task;meta=read(d/'library.json');opts=rows(d/'options.csv.gz')
    for f,tag in [('options.csv.gz','options'),('geometries.json.gz','geometries'),('edges.csv.gz','edges')]:
        require(sha(d/f)==meta[tag],'library fingerprint')
    edges=rows(d/'edges.csv.gz');graph=load_npz(d/'incidence.npz')
    n=len(opts)
    require(graph.shape==(1024+len(edges),n)and graph.nnz==n+2*len(edges),'matrix dimension')
    T=np.array([int(x['transitions'])for x in opts],np.int64)
    L=np.array([round(float(x['length_mm'])*1e9)for x in opts],np.int64)
    C=np.array([round(float(x['loss_db'])*1e9)for x in opts],np.int64)
    require(meta['netlist']==sha(NET)==RAW_SHA and meta['n_options']==n and meta['n_conflicts']==len(edges),'input and domain')
    use_flags=None
    if task.endswith('/fresh') and (root/'lock.json').exists():
        use_flags=read(d/'spec.json')['flags']
        require(meta['domain']=='extended_'+d.parent.name,'wrong intervention')
    elif task.endswith('/fresh'):
        use_flags=read(root/'protocol.json')['kernel']
        source=read(d.parent/'library/library.json')
        require(all(meta[a]==source[a]for a in ['options','geometries','edges']),'source domain')
    if task.endswith('/geometric'):
        source=rows(d.parent/'library/options.csv.gz')
        expected=[q['sha256']for q in source if any(not z.endswith('_opt')for z in q['sources'].split('|'))]
        require(expected==[q['sha256']for q in opts],'geometric subset')
        keep={i:0 for i,q in enumerate(source)if any(not z.endswith('_opt')for z in q['sources'].split('|'))}
        keep={i:j for j,i in enumerate(keep)}
        def properties(row):return {k:v for k,v in row.items()if k not in ('column','variant')}
        require(all(properties(source[i])==properties(opts[j]) and j==int(opts[j]['column']) for i,j in keep.items()),'changed column in geometric subset')
        require([(int(x['old']),int(x['new']))for x in rows(d/'column_map.csv')]==list(keep.items()),'column renumbering')
        inherited=[]
        for e in rows(d.parent/'library/edges.csv.gz'):
            a,b=int(e['left']),int(e['right'])
            if a in keep and b in keep:
                inherited.append((keep[a],keep[b],int(e['span_i']),int(e['span_j'])))
        require(inherited==[tuple(int(t[k])for k in ('left','right','span_i','span_j')) for t in edges],'geometric conflict subset')
    chosen={};maxprice=0.;maxlen=0.;co=Counter();witnesses=0
    if not task.endswith('/geometric'):
        pieces=[]
        for v,r in zip(opts,read(d/'geometries.json.gz'),strict=True):
            require(key(r)==v['sha256']and int(v['route_id'])==r['route_id'],'column digest')
            score,spans=verify.check_route(r)
            if use_flags:
                for variant in ('short_s','inclined','through'):
                    require(use_flags[variant] or not score[variant],('disabled family in candidate set',variant,task))
            val=model.evaluate(r,score['length_mm'])['loss_db']
            require(score['transitions']==int(v['transitions'])and val is not None,'candidate score')
            maxprice=max(maxprice,abs(val-float(v['loss_db'])));maxlen=max(maxlen,abs(score['length_mm']-float(v['length_mm'])))
            pieces.append(spans)
        require(maxprice<1e-8 and maxlen<2e-7,'column repricing')
        for z in edges:
            a,b=[pieces[int(z[i])][int(z[s])]for i,s in [('left','span_i'),('right','span_j')]]
            lim=.08 if a.lo==a.hi==b.lo==b.hi else .05
            issue=g.compare(a.arc,b.arc,lim,co)
            require(issue and issue['status']=='violation',('edge certificate',z))
            witnesses+=1
        del pieces
    for a in DII:
        so=read(d/a/'solver.json');p=rows(d/a/'chosen.csv')
        require(so['options_sha256']==meta['options']and so['edges_sha256']==meta['edges'],'unequal solver inputs')
        y=np.zeros(n,np.int64);y[[int(z['column'])for z in p]]=1
        v=graph@y
        require(len(p)==1024 and y.sum()==1024 and np.all(v[:1024]==1)and np.all(v[1024:]<=1)and T@y==meta['fixed_transitions'],'selection infeasible')
        require(not any(y[int(t['left'])]and y[int(t['right'])]for t in edges),'conflicting pair')
        for h,c in zip(p,rows(d/a/'channels.csv'),strict=True):
            require(opts[int(h['column'])]['sha256']==c['geometry_id'],'wrong curve')
        objective=int((T if a=='D4'else L if a=='D5'else C)@y)
        s=so['stages'][-1]
        require(abs(objective-s['primal_full'])<.5,'integer primal')
        if s['optimal']:require(abs(objective-s['dual_full'])<.5,'integer dual')
        if a=='D7':
            peak=max(float(q['loss_db'])for q in p)
            require(abs(peak-so['peak_cap_db'])<1e-9,'peak constraint')
            if peak>so['peak_floor_db']+1e-12:
                grid=sorted(set(float(q['loss_db']) for q in opts if float(q['loss_db'])<peak))
                require(any(t['status']==2 and abs(t['cap_db']-grid[-1])<1e-12 for t in so['stages']),'peak lower cap')
        chosen[a]=y
    require(L@chosen['D5t']==L@chosen['D5']<=L@chosen['D6'] and C@chosen['D6']<=C@chosen['D5t']<=C@chosen['D5'] and C@chosen['D6']<=C@chosen['D7'],'objective comparison')
    return dict(domain=task,options=n,edges=len(edges),budget=int(T@chosen['D4']),repriced=n if not task.endswith('/geometric')else 0,edge_witnesses=witnesses,max_price_error_db=maxprice if witnesses else None,max_length_error_mm=maxlen if witnesses else None,integral_choices=5*1024)

def one_board(root,out,p):
    src=root/p;dest=ensure(out/'boards'/p)
    old=read(src/'validation.json')
    if (dest/'equal.json').exists():
        rep=read(dest/'equal.json')
        if rep['sha256']==sha(src/'routes.json')and rep['checks']==sha(src/'validation.json'):
            for f in ['channels','events']:
                require(rep[f+'_sha256']==sha(dest/(f+'.csv'))==sha(src/(f+'.csv')),'cached verification disagreement')
            return rep
    flags=None
    if (src/'task.json').exists():flags=read(src/'task.json')['flags']
    if src.name=='initial':flags=read(src.parent/'task.json')['flags']
    if (src/'local.json').exists():flags=read(src/'local.json')['flags']
    if (src/'solver.json').exists() and (src.parent/'spec.json').exists():
        spec=read(src.parent/'spec.json')
        if 'flags'in spec:flags=spec['flags']
        elif spec.get('job',{}).get('kind')=='select':flags=read(root/'protocol.json')['kernel']
    v=verify.check_file(src/'routes.json',dest,old.get('allow_crossings',False),flags)
    require({k:x for k,x in v.items() if k!='validation_s'}=={k:x for k,x in old.items()if k!='validation_s'},('replay discrepancy',p))
    for f in ['channels.csv','events.csv']:require(sha(src/f)==sha(dest/f),('per-channel mismatch',p,f))
    rep=dict(run_id=p,sha256=sha(src/'routes.json'),checks=sha(src/'validation.json'),routed=v['routed'],passed=v['passed'],violations=v['violations'],unresolved=v['unresolved'],unpriced=v['unpriced_routes'],elapsed_s=v['validation_s'],channels_sha256=sha(dest/'channels.csv'),events_sha256=sha(dest/'events.csv'))
    write(dest/'equal.json',rep)
    return rep

def audit_job(data):
    root,out,kind,x=data
    begin=time.perf_counter()
    try:
        if kind=='board':r=one_board(root,out,x)
        elif kind=='assignment':r=check_sa(root,x)
        elif kind=='milp':r=milp(root,x)
        elif kind=='paired':r=paired_work(root,x)
        elif kind=='ledger':r=metalog(root,x)
        return kind,r,None
    except Exception as e:
        return kind,None,dict(task=x,error=repr(e),traceback=traceback.format_exc(),seconds=time.perf_counter()-begin)
def run(root,out=None,workers=None):
    begin=time.perf_counter();out=ensure(out or RESULTS/(root.name+'_replay'))
    require(out!=root and not out.is_relative_to(root),'replay output must be separate')
    q=read(root/'tasks.json');cfg=read(root/'protocol.json')
    require(all((root/k/'done.json').exists()for k in q),'missing tasks')
    entries=[];results=defaultdict(list);errors=[]
    items=[('assignment',s) for s in cfg['seeds']]+[('paired',s)for s in cfg['seeds']]
    jobs=[('milp',k)for k,j in q.items()if j['kind']in ('select','frozen')]
    items.extend([('ledger',j)for j in q.values()if j['kind']=='route'])
    for k,j in q.items():
        for v in sorted((root/k).rglob('validation.json')):
            items.append(('board',v.parent.relative_to(root).as_posix()))
    def dispatch(items,workers):
        with cf.ProcessPoolExecutor(workers)as p:
            futures=[p.submit(audit_job,(root,out,kind,x))for kind,x in items]
            for i,job in enumerate(cf.as_completed(futures)):
                label,r,err=job.result()
                if err:
                    errors.append(err);appendlog(out/'errors.jsonl',dict(kind=label,**err))
                    print('FAILED',label,err['error'],flush=True)
                else:results[label].append(r)
                if (i+1)%50==0 or i+1==len(items):
                    print(i+1,'/',len(items),{k:len(v)for k,v in results.items()},'errors',len(errors),flush=True)
                    write(out/'progress.json',dict(utc=timestamp(),outputs={k:len(v)for k,v in results.items()},errors=len(errors)))
    nw=workers or 4
    dispatch(items,nw);dispatch(jobs,min(2,nw))
    for k,data in results.items():
        data.sort(key=lambda row:str(row.get('run_id',row.get('seed',row.get('domain')))))
        table(out/(k+'.csv'),data)
    report=dict(utc=timestamp(),scope=root.name,counts={k:len(v)for k,v in results.items()},errors=len(errors),seconds=time.perf_counter()-begin,
                total_channels=sum(v['routed']for v in results['board']),all_passed=all(v['passed']for v in results['board']) and not errors,
                certificates=sum(v['edge_witnesses']for v in results['milp']),recomputed_prices=sum(v['repriced']for v in results['milp']),SA_moves_checked=sum(v['sweeps']for v in results['assignment']))
    write(out/'summary.json',report);print(report,flush=True)
    require(not errors,'replay differences, see errors.jsonl')
    return report
