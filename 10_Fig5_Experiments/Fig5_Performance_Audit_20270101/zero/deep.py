"""Conditional, geometry-only reuse of 09. Never read pool, P*, D6, or another seed's shapes."""
from experiment import *
from compatibility import conflict_graph
from scipy.optimize import Bounds,LinearConstraint,milp
from scipy.sparse import coo_matrix
import warnings,psutil
import numpy as np
def one(s):
    d=ensure(BASE/'deep'/str(s))
    if (d/'result.json').exists():return read(d/'result.json')
    # Confirm the archived geometry-only ancestry, barriers, budgets and complete boards.
    p=U/str(s);last=None;hist=[];cols=[];idx={};bits=[];t=time.perf_counter()
    for k,(arm,dp,mode) in enumerate([('Z_C3',0,'zero'),('D3',16320,'factorial'),('R1',65280,'refine'),('R2',130560,'refine'),('R3',195840,'refine')]):
        a=p/arm
        h=read(a/'task.json');v=read(a/'validation.json')
        calls=int(rows(a/'counts.csv')[0]['calls'])
        require(h['mode']==mode and h['dp_budget']==dp and h['input_sha256']==sha(NET) and not h['allow_crossings'] and h['returncode']==0,'setup')
        require(h['start_sha256']==last and (not dp or calls==dp),'lineage')
        require(v['passed'] and v['crossings']==0 and v['routed']==1024 and sha(a/'routes.json')==v['geometry_sha256'],'archive')
        last=sha(a/'final.moves')
        hist.append(dict(stage=arm,seed=s,mode=mode,dp=calls,elapsed_s=h['elapsed_s'],T=v['transitions'],length_m=v['length_m'],loss_db=v['mean_loss_db'],start=h['start_sha256'],end=last,geometry_sha256=v['geometry_sha256'],catalog_sha=h['catalog']['sha256']))
        if arm not in ('R1','R2','R3'):continue
        q=verify.check_file(a/'routes.json',d/arm,False,F)
        require(q['passed'] and q['transitions']==v['transitions'] and abs(q['length_m']-v['length_m'])<1e-9 and q['crossings']==0,q.get('problem_examples'))
        for r,c in zip(read(a/'routes.json')['routes'],rows(d/arm/'channels.csv')):
            sig=key(r)
            require(sig==c['geometry_id'] and int(c['route_id'])==r['route_id'],'channel')
            if sig in idx:bits[idx[sig]]|=1<<k;continue
            idx[sig]=len(cols);bits.append(1<<k)
            cols.append(dict(route=r,id=r['route_id'],T=int(c['transitions']),mm=float(c['length_mm']),digest=sig))
    table(d/'ancestry.csv',hist)
    edges=conflict_graph(d,cols,np.asarray(bits,dtype=np.uint64))
    table(d/'edges.csv.gz',[dict(left=i,right=j,span_a=u,span_b=v)for i,j,u,v in edges],['left','right','span_a','span_b'])
    table(d/'options.csv',[dict(column=i,id=c['id'],T=c['T'],length_mm=c['mm'],digest=c['digest'],source='|'.join(h['stage']for j,h in enumerate(hist)if bits[i]&(1<<j)))for i,c in enumerate(cols)])
    write(d/'library.json.gz',[c['route']for c in cols],True)
    n=len(cols);r=[c['id']-1 for c in cols];ix=list(range(n))
    for row,(i,j,_,_) in enumerate(edges,1024):r.extend([row,row]);ix.extend([i,j])
    a=coo_matrix((np.ones(len(ix)),(r,ix)),shape=(1024+len(edges),n)).tocsc()
    T=np.array([c['T']for c in cols]);mm=np.array([c['mm']for c in cols])
    lo=np.r_[np.ones(1024),np.zeros(len(edges))]
    cs=[LinearConstraint(a,lo,np.ones(len(lo)))]
    def solve(obj,stage):
        offset=np.full(1024,np.inf);np.minimum.at(offset,np.array(r[:n]),obj)
        cost=obj-offset[np.array(r[:n])]
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore',message='Unrecognized options detected.*')
            ans=milp(cost,integrality=np.ones(n),constraints=cs,bounds=Bounds(0,1),options=dict(time_limit=90.,mip_rel_gap=0.,threads=1,random_seed=0))
            if not ans.success:
                write(d/(stage+'_presolve_issue.json'),dict(error=ans.message,action='re-solve identical model with presolve disabled'))
                ans=milp(cost,integrality=np.ones(n),constraints=cs,bounds=Bounds(0,1),options=dict(time_limit=90.,mip_rel_gap=0.,threads=1,random_seed=0,presolve=False))
        require(ans.success and ans.mip_gap<1e-9,ans.message)
        y=np.rint(ans.x).astype(int)
        require(np.max(np.abs(y-ans.x))<1e-6 and abs(cost@y-ans.mip_dual_bound)<.5 and (a@y>=lo).all() and (a@y<=1).all(),'integer check')
        write(d/(stage+'.json'),dict(objective=int(obj@y),dual=float(ans.mip_dual_bound+offset.sum()),gap=float(ans.mip_gap),columns=np.flatnonzero(y).tolist(),status=ans.message))
        return y
    y=solve(T,'min_lifts');minimum=int(T@y)
    require(minimum==read(d/'min_lifts.json')['objective'],'feasible equal-count witness')
    cs.append(LinearConstraint(T.reshape(1,n),minimum,minimum))
    y=solve(np.rint(mm*1e6),'min_length_nm')
    require(int(T@y)==minimum,'lifts changed')
    board(d/'routes.json',[cols[i]['route']for i in np.flatnonzero(y)])
    q=verify.check_file(d/'routes.json',d,False,F)
    require(q['passed'] and q['transitions']==minimum and q['crossings']==0 and abs(mm@y-q['length_m']*1000)<1e-6,'post validation')
    result=dict(seed=s,seconds=time.perf_counter()-t,columns=n,conflicts=len(edges),T=minimum,changed=sum(not bool(bits[i]&16)for i in np.flatnonzero(y)),length_m=q['length_m'],mean_loss_db=q['mean_loss_db'],old_T=hist[-1]['T'],old_length_m=hist[-1]['length_m'])
    write(d/'result.json',result)
    return result
if __name__=='__main__':
    for s in ([8854]if '--pilot' in sys.argv else CFG['seeds']):
        while psutil.virtual_memory().available<1100*1024**2:time.sleep(6)
        print(one(s),flush=True)


