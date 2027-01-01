"""Exact integer replay of finite-domain lift-count certificates.
Input to the checker: T-vector, ownership, incompatible pairs, selected upper witness.
Domain elimination and integer-priced incompatibility cliques certify the lower side.
"""
from wg import *
from collections import Counter,defaultdict
from itertools import combinations
SCALE=10**7
def instance(d):
    meta=read(d/'library.json')
    for k,f in [('options','options.csv.gz'),('edges','edges.csv.gz')]:require(sha(d/f)==meta[k],'instance')
    rows0=rows(d/'options.csv.gz');n=len(rows0)
    costs=[];owner=[];domains=[set() for _ in range(1024)]
    for i,x in enumerate(rows0):
        k=int(x['route_id'])-1
        require(int(x['column'])==i and 0<=k<1024,'domain')
        domains[k].add(i);costs.append(int(x['transitions']));owner.append(k)
    adj=[set()for _ in range(n)]
    for x in rows(d/'edges.csv.gz'):
        i,j=int(x['left']),int(x['right'])
        require(i!=j and j not in adj[i]and owner[i]!=owner[j],'edge')
        adj[i].add(j);adj[j].add(i)
    upper={int(t['column'])for t in rows(d/'D4/chosen.csv')}
    require(len(upper)==1024 and all(len(c&upper)==1 for c in domains) and all(not adj[j]&upper for j in upper),'incumbent')
    optimum=sum(costs[j]for j in upper)
    require(optimum==meta['fixed_transitions'],'witness')
    return costs,owner,domains,adj,optimum
def floor0(c,dom):return sum(min(c[j]for j in row) for row in dom)
def simplify(c,owner,dom,adj):
    """Delete a candidate with no possible partner, or one with a nonworse
    same-net substitute whose currently relevant neighbors are a subset."""
    live=set().union(*dom);steps=[]
    while True:
        size=len(live)
        for i in sorted(live):
            k=owner[i]
            if len(dom[k])<=1:continue
            seen=Counter(owner[j]for j in adj[i]if j in live)
            peer=next((u for u in sorted(seen) if seen[u]>=len(dom[u])),None)
            if peer is not None:
                dom[k].remove(i);live.remove(i);steps.append([0,i,peer])
        for r in dom:
            if len(r)<2:continue
            saved={}
            for i in sorted(r,key=lambda j:(c[j],len(adj[j]&live),j)):
                s=adj[i]&live
                w=next((j for j,t in saved.items()if t<=s),None)
                if w is None:saved[i]=s
                else:
                    live.remove(i);r.remove(i);steps.append([1,i,w])
        if len(live)==size:break
    return steps
def replay_del(c,owner,dom,adj,steps):
    live=set().union(*dom)
    for kind,i,j in steps:
        k=owner[i];require(i in live and i in dom[k]and len(dom[k])>1,'elimination')
        if kind==0:require(dom[j]<=adj[i],'unsupported elimination')
        else:
            require(kind==1 and j in dom[k] and i!=j and c[j]<=c[i] and (adj[j]&live)<=(adj[i]&live),'dominance')
        dom[k].remove(i);live.remove(i)

def cliques(owner,dom,adj):
    """Bron-Kerbosch over the reduced graph, with all same-net alternatives adjacent."""
    left=set().union(*dom)
    A={j:(adj[j]&left)|(dom[owner[j]]-{j})for j in left}
    def search(q,P,X):
        if not P:
            if not X and any(owner[i]!=owner[q[0]]for i in q[1:]):yield tuple(sorted(q))
            return
        u=max(sorted(P|X),key=lambda v:len(A[v]&P))
        for i in sorted(P-A[u]):
            yield from search(q+[i],P&A[i],X&A[i])
            X.add(i);P.remove(i)
    gone=set()
    for j in sorted(left,key=lambda i:(len(A[i]),i)):
        left.remove(j)
        yield from search([j],A[j]&left,A[j]&gone)
        gone.add(j)
def price_bound(c,dom,priced,scale=SCALE):
    charges=defaultdict(int);deduct=0
    for members,amount in priced:
        deduct+=amount
        for i in members:charges[i]+=amount
    lhs=sum(min(scale*c[j]+charges[j] for j in group)for group in dom)
    return (lhs-deduct+scale-1)//scale,lhs,deduct

def solve_lp(c,owner,dom,adj):
    import numpy as np,warnings
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix,hstack
    live=sorted(set().union(*dom));ix={k:i for i,k in enumerate(live)}
    qs=list(cliques(owner,dom,adj))
    def sparse(groups):
        x,y=zip(*[(j,ix[i])for j,t in enumerate(groups)for i in t])
        return coo_matrix((np.ones(len(x)),(x,y)),shape=(len(groups),len(live))).tocsc()
    A=sparse(qs);E=sparse(dom)
    T=[c[i]for i in live];opts={'threads':1,'presolve':True}
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore',message='Unrecognized options detected.*')
        res=linprog(T,A,np.ones(len(qs)),E,np.ones(len(dom)),method='highs',options=opts)
        if res.status==2:
            phase=linprog(np.r_[np.zeros(len(live)),1.],hstack([A,-np.ones((len(qs),1))]),np.ones(len(qs)),hstack([E,np.zeros((len(dom),1))]),np.ones(len(dom)),method='highs',options=opts)
            require(phase.success,'phase I')
            amounts=[max(0,round(-q*SCALE))*100000 for q in phase.ineqlin.marginals]
            values={}
        else:
            require(res.success,res.message)
            amounts=[max(0,round(-q*SCALE))for q in res.ineqlin.marginals]
            values={i:float(z) for i,z in zip(live,res.x)}
    priced=[[list(q),v] for q,v in zip(qs,amounts) if v]
    return len(qs),priced,values

def impossible(dom,adj):
    if any(not v for v in dom):return True
    forced={next(iter(g))for g in dom if len(g)==1}
    return any(adj[i]&forced for i in forced)
def fork(dom,owner,i):
    k=owner[i]
    require(i in dom[k] and len(dom[k])>=2,'not a split')
    for nxt in ({i},dom[k]-{i}):
        copy=[m.copy() for m in dom];copy[k]=nxt
        yield copy
def prove(c,owner,dom,adj,target,stats):
    stats['nodes']+=1
    if stats['nodes']>199:raise RuntimeError('node limit')
    if impossible(dom,adj):return dict(rule='infeasible')
    edits=simplify(c,owner,dom,adj)
    node=dict(operations=edits)
    if impossible(dom,adj):return dict(node,rule='infeasible')
    lo=floor0(c,dom)
    if lo>=target:return dict(node,rule='minimum',lower=lo)
    n,prices,x=solve_lp(c,owner,dom,adj)
    lb,lhs,penalty=price_bound(c,dom,prices)
    if lb>=target:
        return dict(node,rule='price',lower=lb,domain_sum=lhs,deduction=penalty,cliques=prices)
    live=set().union(*dom)
    fractional=[i for i,v in x.items()if 1e-7<v<1-1e-7 and len(dom[owner[i]])>1]
    if not fractional:raise ArithmeticError('scalar multiplier insufficient')
    split=max(fractional,key=lambda i:(min(x[i],1-x[i])*len(live&adj[i]),-i))
    return dict(node,rule='split',column=split,children=[prove(c,owner,t,adj,target,stats)for t in fork(dom,owner,split)])

def check_tree(c,owner,dom,adj,target,node,stats):
    stats['checked_nodes']+=1
    edits=node.get('operations',[])
    replay_del(c,owner,dom,adj,edits)
    stats['pruned']+=len(edits)
    rule=node['rule']
    if rule=='infeasible':
        require(impossible(dom,adj),'feasible branch dropped')
    elif rule=='minimum':
        require(floor0(c,dom)==node['lower']>=target,'weak independent bound')
    elif rule=='price':
        for q,charge in node['cliques']:
            require(type(charge)is int and charge>0 and len(q)==len(set(q))>1,'bad charge')
            require(all(i in dom[owner[i]]for i in q),'dead clique member')
            require(all(owner[i]==owner[j]or j in adj[i]for i,j in combinations(q,2)),'unwitnessed pair')
        z,a,b=price_bound(c,dom,node['cliques'])
        require((z,a,b)==(node['lower'],node['domain_sum'],node['deduction']) and z>=target,'weak integer bound')
        stats['certified_cliques']+=len(node['cliques'])
    elif rule=='split':
        require(len(node['children'])==2,'missing branch')
        for h,v in zip(fork(dom,owner,node['column']),node['children']):check_tree(c,owner,h,adj,target,v,stats)
    else:raise ValueError('unknown rule')

def problem(d,setup,arm,weight):
    T,owner,dom,adj,t0,options=setup
    selarm='D7'if arm=='peak'else arm
    sel={int(x['column']) for x in rows(d/selarm/'chosen.csv')}
    require(len(sel)==1024 and sum(T[j]for j in sel)==t0 and all(not adj[j]&sel for j in sel)and all(len(r&sel)==1 for r in dom),'upper bound')
    value=[float(r['loss_db'])for r in options]
    if arm in ('D7','peak'):
        ceiling=max(value[i]for i in sel)
        dom=[{i for i in r if (value[i]<ceiling if arm=='peak' else value[i]<=ceiling)}for r in dom]
    else:dom=[r.copy()for r in dom]
    if arm in ('D4','peak'):return T,dom,t0+int(arm=='peak')
    require(arm in ('D5','D6','D7') and type(weight)is int,'goal')
    numbers=[float(x['length_mm'])for x in options]if arm=='D5'else value
    # A multiplier is valid for ANY value because all compared choices have T=T0.
    # The scalarized bound below is actually proved on the larger unconstrained domain.
    c=[round(v*1e9)+t*weight for v,t in zip(numbers,T)]
    return c,dom,sum(c[i]for i in sel)
def certify(d,out,generate=True):
    d=Path(d);out=ensure(out);t=time.perf_counter()
    data=(*instance(d),rows(d/'options.csv.gz'))
    meta=read(d/'library.json');all_stats=[]
    for arm in ['D4','D5','D6','peak','D7']:
        proof=out/(arm+'.json.gz')
        start=time.perf_counter()
        if generate and not proof.is_file():
            for alpha in ([0]if arm in ('D4','peak')else [100,1000,10000] if arm=='D5'else[2,20,200]):
                weight=int(alpha*10**9)
                c,dom,target=problem(d,data,arm,weight)
                try:
                    tree=prove(c,data[1],dom,data[3],target,Counter());break
                except ArithmeticError:continue
            else:raise ValueError(('objective not certified',arm))
            write(proof,dict(arm=arm,weight=weight,quantum=1.e-9,scale=SCALE,options=meta['options'],edges=meta['edges'],budget=data[4],target=target,proof=tree),True)
        q=read(proof)
        require(q['arm']==arm and q['scale']==SCALE and q['edges']==meta['edges']and q['options']==meta['options']and q['budget']==data[4],'proof binding')
        c,dom,target=problem(d,data,arm,q['weight']);st=Counter()
        require(q['target']==target,'wrong target')
        check_tree(c,data[1],dom,data[3],target,q['proof'],st)
        all_stats.append(dict(source=rel(d),arm=arm,transitions=data[4],n_options=len(c),n_edges=meta['n_conflicts'],integer_certified=True,weight=q['weight'],target=target,nodes=st['checked_nodes'],deletions=st['pruned'],cliques=st['certified_cliques'],proof_sha256=sha(proof),elapsed_s=time.perf_counter()-start))
    if generate:table(out/'proofs.csv',all_stats)
    return all_stats

if __name__=='__main__':raise SystemExit('Run from project root via verify_counts.py')
