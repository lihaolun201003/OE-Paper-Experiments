"""Retrospective factorial replay in the exact original 24-board finite domain.
No new routes. Only whole, archived options can be selected. Run after audit.py --certificate.
"""
import os
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
from audit import *
import time,warnings,gc
M=OPT/'result'
OUTPUT=OUT/'frozen'
ARMS=[('both',True,True),('turn_only',True,False),('straight_only',False,True),('neither',False,False)]
def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def gather(proof):
    # One archived board in memory at a time. Keep only scalars for unused candidates.
    meta={}
    inputs=[]
    for source,a in enumerate(proof['inputs']):
        p=M/a['directory']/a['file'];ck(sha(p)==a['board_sha256'],p)
        inputs.append(p)
        for i,r in enumerate(read(p)['routes']):
            h=digest(r)
            if h in meta:continue
            m=measures(r)
            t=bool(m['through_tilt'] or m['skew']);s=bool(m['through_straight'])
            meta[h]=(t,s,m['length_mm'],m['lifts'])
    choices=[]
    domains=proof['domains']
    for i,row in enumerate(domains):
        for j,item in enumerate(row):
            t,s,l,n=meta[item['sha256']]
            ck(n==item['lifts'],'lift mismatch')
            choices.append(dict(route_id=i+1,index=j,turn=int(t),straight=int(s),lifts=n,length_mm=l,source=item['sources'][0],digest=item['sha256']))
    ck(len(meta)==len(choices)==9427,'domain size')
    ck({i+1 for i,row in enumerate(domains) if len(row)==1}==FIX,'invariant 208')
    return choices,inputs

def ranks(proof,options):
    import numpy as np
    from scipy import sparse
    from scipy.optimize import milp,linprog,LinearConstraint,Bounds
    import scipy
    # Same clique generator as the archived solver. Import no optimizer or validator state.
    # The function is read from the version recorded in source_files.csv.
    src=(OPT/'master/fast.py').read_text(encoding='utf-8-sig')
    fn=next(x for x in ast.parse(src).body if isinstance(x,ast.FunctionDef) and x.name=='maximal_groups')
    ns={};exec(compile(ast.Module(body=[fn],type_ignores=[]),'maximal_groups','exec'),ns)
    domains=proof['domains']
    edges=set(tuple(w[:4]) for stage in proof['rounds'] for w in stage['witnesses'])
    ck(len(edges)==62871,'original witnesses')
    numbered={(o['route_id']-1,o['index']):i for i,o in enumerate(options)}
    clauses=list(ns['maximal_groups'](domains,edges))
    for c in clauses:
        ck(all(i>=j or (i,a,j,b) in edges for i,a in c for j,b in c),'unwitnessed clique')
    n=len(options)
    c=np.array([o['lifts'] for o in options],dtype=np.float64)
    E=sparse.csr_matrix((np.ones(n),([o['route_id']-1 for o in options],np.arange(n))),shape=(1024,n))
    cols=[numbered[tuple(e)] for clause in clauses for e in clause]
    starts=np.cumsum([0]+[len(z) for z in clauses])
    A=sparse.csr_matrix((np.ones(len(cols)),cols,starts),shape=(len(clauses),n))
    def mip(obj,constraints,bounds):
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore',message='Unrecognized options detected.*')
            return milp(obj,integrality=1,bounds=bounds,constraints=constraints,options={'time_limit':180,'threads':1,'random_seed':0,'mip_rel_gap':0.})
    summaries=[];subset={}
    for name,turn,straight in ARMS:
        d=OUTPUT/name;d.mkdir(exist_ok=True,parents=True)
        keep=np.array([(turn or not z['turn']) and (straight or not z['straight']) for z in options],dtype=bool)
        mask=[j for j,on in enumerate(keep) if on]
        keep_domain=E@keep.astype(float)
        counts=dict(arm=name,turn=int(turn),straight=int(straight),options=n,allowed=int(keep.sum()),covered=int((keep_domain>0).sum()),
              n_edges=len(edges),n_cliques=len(clauses),scipy=scipy.__version__,threads=1,per_milp_s=180)
        if not keep_domain.min():
            summaries.append(dict(**counts,status='empty domain',missing_ids='|'.join(str(i+1) for i,m in enumerate(keep_domain) if not m)))
            continue
        allowed=Bounds(np.zeros(n),keep.astype(float))
        con=[LinearConstraint(E,1.,1.),LinearConstraint(A,-np.inf,1.)]
        tic=time.time()
        r=mip(c,con,allowed)
        counts.update(count_seconds=time.time()-tic,status=r.message)
        print(name,counts['allowed'],r.status,r.fun,flush=True)
        summaries.append(counts)
        if not r.success:continue
        ck(r.mip_gap==0 and abs(round(r.fun)-r.fun)<1e-5,'MIP count')
        best=round(r.fun)
        counts.update(lifts=best,count_mip_gap=r.mip_gap,bound=r.mip_dual_bound)
        # Round positive LP prices to integers. The per-route minimum closes
        # an independent weak-duality bound irrespective of solver numerics.
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore',message='Unrecognized options detected.*')
            lp=linprog(c[mask],A[:,mask],np.ones(len(clauses)),E[:,mask],np.ones(1024),method='highs',options={'threads':1})
        ck(lp.success,'LP')
        scale=10**7
        adj=[int(x)*scale for x in c]
        price=[];paid=0
        for clause,x in zip(clauses,lp.ineqlin.marginals):
            val=max(0,round(-float(x)*scale))
            if not val:continue
            price.append([val,clause]);paid+=val
            for pair in clause:adj[numbered[tuple(pair)]]+=val
        low=sum(min(adj[numbered[i,k]] for k in range(len(z)) if keep[numbered[i,k]]) for i,z in enumerate(domains))-paid
        cert=-(-low//scale)
        ck(cert<=best,'dual')
        counts.update(dual_integer_lb=cert)
        (d/'bound.json').write_text(json.dumps(dict(scale=scale,prices=price,integer_lower=cert,count=best,allowed=counts['allowed'],archive=sha(M/'proof.json'))),encoding='utf-8')
        # Select the shortest solution in the same count class using nanometre costs.
        cost=np.array([round(1e6*z['length_mm']) for z in options],float)
        for i in range(1024):
            ids=E.indices[E.indptr[i]:E.indptr[i+1]]
            cost[ids]-=cost[ids].min()
        tic=time.time()
        second=mip(cost,con+[LinearConstraint(c[None,:],best,best)],allowed)
        counts.update(length_seconds=time.time()-tic,length_status=second.message,length_mip_gap=second.mip_gap)
        ck(second.success and second.mip_gap==0,'length selection')
        x=np.rint(second.x)
        ck((E@x==1).all() and (A@x<=1).all() and (x<=keep).all() and (x>=0).all() and c@x==best,'binary assignment')
        selected=[z for z,y in zip(options,x) if y]
        subset[name]=selected
        dump('frozen/'+name+'/chosen',selected)
        print(name,'LB',cert,'UB',best,'mm',math.fsum(t['length_mm'] for t in selected),flush=True)
    return summaries,subset

def validate(inp,summaries,subset):
    sys.path.insert(0,str(RED))
    import wg,verify
    wg.BASE=OUT
    source_id=defaultdict(set)
    for arm,chosen in subset.items():
        for a in chosen:source_id[a['source']].add((a['route_id']-1,a['digest']))
    pool={}
    for j,keys in source_id.items():
        rows=read(inp[j])['routes']
        for i,h in keys:
            ck(digest(rows[i])==h,'selected source')
            pool[h]=rows[i]
    del rows
    for s in summaries:
        name=s['arm']
        if name not in subset:continue
        d=OUTPUT/name;selected=subset[name]
        r=[pool[t['digest']] for t in selected];p=d/'routes.json'
        wg.write(p,dict(schema='through_ramp_board_v1',units='mm',routes=r),True)
        v=verify.check_file(p,d,False)
        s.update(passed=v['passed'],crossings=v['crossings'],routed=v['routed'],violations=v['violations'],unresolved=v['unresolved'],
                 min_radius_mm=v['min_radius_mm'],min_clearance_um=v['min_clearance_um'],max_step_um=v['max_step_um'],unpriced=v['unpriced_routes'],sha256=v['geometry_sha256'])
        ck(v['passed'] and v['transitions']==s['lifts'],name)
        counts=aggregate([measures(a) for a in r])
        s.update(length_m=v['length_m'],mean_loss_db=v.get('mean_loss_db'),skew=v['inclined'],tilted=v['through'],straight_used=v['straight_ramps'],zero=counts['zero'],two=counts['two'],excess=counts['excess'],max_lifts=counts['max_lifts'])
        print(name,v['passed'],v['transitions'],v['length_m'],v.get('mean_loss_db'),flush=True)
    dump('frozen_summary',summaries)
if __name__=='__main__':
    proof=read(M/'proof.json')
    ck(sha(M/'proof.json')==read(M/'validation.json')['proof_sha256'],'proof hash')
    ck('Verified 24 boards, 9427 variants, 62871 witnesses.' in (OUT/'certificate.log').read_text(),'replay historical certificate first')
    options,inputs=gather(proof)
    dump('frozen_options',options)
    summaries,subset=ranks(proof,options)
    dump('frozen_solver',summaries)
    del proof,options
    gc.collect()
    validate(inputs,summaries,subset)

