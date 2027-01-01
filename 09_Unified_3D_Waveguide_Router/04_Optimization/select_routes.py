"""Finite set partitioning. Optimize count, length, mean or peak-then-mean on ONE graph."""
from wg import *
import itertools,math,logging,warnings,traceback,collections
import numpy as np
from scipy.optimize import milp,LinearConstraint,Bounds
from scipy.sparse import coo_matrix,save_npz,vstack,csc_matrix
import scipy, shapely
import continuous as g,curve_metrics as cm,model,verify

def make_option(r,j,sources):
    # A price builder independent of the continuous verification pass (fresh analytic length).
    s=cm.route_metrics(r,verify.reference()[1],collections.defaultdict(list))
    parts=r['parts'];d,plane,_=model.db()
    ids=[];codes=[]
    for block in parts:
        if block['kind']=='flat':
            groups=[];arc_seq=[]
            for p in [*block['primitives'],{'kind':'line'}]:
                if p['kind']=='arc':
                    length=p['radius']*abs(p['sweep']);k=(1 if p['sweep']>0 else -1)/p['radius']
                    if arc_seq and abs(k-arc_seq[-1][1])<1e-13:arc_seq[-1][0]+=length
                    else:arc_seq.append([length,k])
                elif arc_seq:
                    first=1 if arc_seq[0][1]>0 else -1
                    signature=tuple((round(l,9),round(a*first,12)) for l,a in arc_seq)
                    require(signature in plane,('unpriced planar',signature))
                    ids.append(plane[signature]);arc_seq=[]
        elif block['kind']=='transition':
            require(block['radius_mm']==15 and abs(block['z0']-block['z1'])<=.450000001,'vertical')
            ids.append('V'+str(round(abs(block['z0']-block['z1'])*1000)))
        else:
            code,mode,*_=model.spatial_id(block)
            require(code in d,'unpriced spatial structure')
            ids.append(code);codes.append(mode)
    cost=math.fsum([.005*s['length_mm']]+[float(d[k]['fund_db']) for k in ids])
    return dict(route_id=r['route_id'],variant=j,sources=sources,sha256=key(r),transitions=s['transitions'],length_mm=s['length_mm'],loss_db=cost,devices='|'.join(ids),rigid_devices=codes.count('rigid_frame'),route=r)

def serialize(dest,cols,edges):
    fields=['column','route_id','variant','sha256','transitions','length_mm','loss_db','rigid_devices','devices','sources']
    table(dest/'options.csv.gz',(dict(column=k,**{a:b for a,b in t.items()if a!='route'}) for k,t in enumerate(cols)),fields)
    # Write complete routes, not just the prices used in the solver.
    write(dest/'geometries.json.gz',[v['route'] for v in cols],True)
    table(dest/'edges.csv.gz',(dict(left=i,right=j,span_i=a,span_j=b) for i,j,a,b in edges),['left','right','span_i','span_j'])
    return dict(options=sha(dest/'options.csv.gz'),geometries=sha(dest/'geometries.json.gz'),edges=sha(dest/'edges.csv.gz'))

def matrix(cols,edges):
    n=len(cols)
    ij=[(v['route_id']-1,i)for i,v in enumerate(cols)]
    require(set(x for x,y in ij)==set(range(1024)),'incomplete domain')
    for row,(i,j,_,_)in enumerate(edges,start=1024):
        require(cols[i]['route_id']!=cols[j]['route_id'],'within-route conflict')
        ij.extend([(row,i),(row,j)])
    a,b=np.array(ij,dtype=np.int32).T
    return coo_matrix((np.ones(len(a)),(a,b)),shape=(1024+len(edges),n)).tocsc()

def compact(x):return {k:v for k,v in x.items() if k not in ['route','devices','sources']}

class Selector:
    def __init__(self,dest,cols,edges,domain,seconds=600,flags=None):
        self.dest=ensure(dest);self.cols=cols;self.domain=domain;self.limit=seconds;self.flags=flags
        self.base=matrix(cols,edges)
        self.n=len(cols);self.T=np.array([t['transitions'] for t in cols],float)
        self.C=np.array([t['loss_db']for t in cols],float)
        self.L=np.array([t['length_mm']for t in cols],float)
        self.index=np.array([t['route_id']-1 for t in cols],np.int32)
        self.lower=np.full(self.base.shape[0],-np.inf);self.lower[:1024]=1.
        self.manifest=dict(domain=domain,n_options=len(cols),n_conflicts=len(edges),netlist=sha(NET),**serialize(self.dest,cols,edges),scipy=scipy.__version__,timeout_s=seconds,threads=1,mip_rel_gap=0,duality='numerical MILP; no assertion about unsampled continuous curves')
        save_npz(self.dest/'incidence.npz',self.base)
        write(self.dest/'library.json',self.manifest)
        self.T0=None
    def reduce(self,c):
        a=np.full(1024,np.inf);np.minimum.at(a,self.index,c)
        return c-a[self.index],float(a.sum())
    def optimize(self,arm,name,c,cap=None,budget=None,length_score=None):
        p=ensure(self.dest/arm);A=self.base;lo=self.lower;up=np.ones(len(lo))
        if budget is not None:
            A=vstack((A,csc_matrix([self.T])),format='csc')
            lo=np.r_[lo,budget];up=np.r_[up,budget]
        if length_score is not None:
            length,shift=self.reduce(np.rint(self.L*1e9))
            rhs=length_score-shift
            A=vstack((A,csc_matrix([length])),format='csc')
            lo=np.r_[lo,rhs];up=np.r_[up,rhs]
        b=np.ones(self.n) if cap is None else (self.C<=cap).astype(float)
        start=time.perf_counter()
        opts=dict(mip_rel_gap=0.0,presolve=True,threads=1,random_seed=0,time_limit=float(self.limit))
        # Costs are shifted by a constant per route to maintain precision without cancellation.
        cost,offset=self.reduce(c)
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore',message='Unrecognized options detected.*',category=RuntimeWarning)
            res=milp(cost,integrality=np.ones(self.n),constraints=LinearConstraint(A,lo,up),bounds=Bounds(np.zeros(self.n),b),options=opts)
        def val(k):
            a=getattr(res,k,None)
            return float(a) if a is not None and math.isfinite(a) else None
        rec=dict(stage=name,seconds=time.perf_counter()-start,status=int(res.status),message=res.message,optimal=bool(res.success),budget=budget,length_score=length_score,cap_db=cap,options=opts,objective_offset=offset,reduced_objective=val('fun'),dual_reduced=val('mip_dual_bound'),gap=val('mip_gap'),nodes=val('mip_node_count'))
        if rec['dual_reduced'] is not None:rec['dual_full']=rec['dual_reduced']+offset
        if rec['reduced_objective'] is not None:rec['primal_full']=rec['reduced_objective']+offset
        write(p/(name+'.json'),rec);appendlog(self.dest/'solver.jsonl',dict(arm=arm,**rec))
        if res.status==2:return None,rec
        if res.x is None:raise RuntimeError((arm,name,res.message))
        y=np.rint(res.x);v=A@y
        require(np.max(np.abs(y-res.x))<1e-6 and np.all(y>=0) and np.all(y<=b) and np.all(v>=lo) and np.all(v<=up) and int(y.sum())==1024,'integrality or constraints')
        chosen=np.flatnonzero(y)
        score=int(cost@y)
        rec.update(integer_reduced=score,rounding_residual=score-float(res.fun),max_binary_error=float(np.max(np.abs(y-res.x))))
        if rec['dual_reduced'] is not None:rec['integer_bound_distance']=score-rec['dual_reduced']
        write(p/(name+'.json'),rec)
        # The discrete objective spacing is one whole unit. Re-evaluate every
        # rounded constraint exactly and require <1/2 unit to BOTH bounds.
        require(abs(rec['rounding_residual'])<.5 and (not res.success or abs(rec['integer_bound_distance'])<.5),'integer objective not resolved')
        return chosen,rec
    def publish(self,arm,sel,res,elapsed,**extra):
        p=ensure(self.dest/arm)
        require(sel is not None,'infeasible common budget')
        board(p/'routes.json',[self.cols[i]['route'] for i in sel])
        table(p/'chosen.csv',[dict(column=int(i),**compact(self.cols[i])) for i in sel])
        solved=dict(arm=arm,domain=self.domain,options_sha256=self.manifest['options'],edges_sha256=self.manifest['edges'],n_options=self.n,n_edges=self.manifest['n_conflicts'],runtime_s=elapsed,solver_s=sum(x['seconds'] for x in res),budget=self.T0,solver_gap=max((x['gap'] for x in res if x['status']!=2),default=None) if all(x['status']==2 or x['gap'] is not None for x in res) else None,optimal=all(x['status'] in (0,2) for x in res),stages=res,**extra)
        write(p/'solver.json',solved)
        a=verify.check_file(p/'routes.json',p,False,self.flags)
        require(a['passed'] and a['transitions']==self.T0 and a['unpriced_routes']==0,('chosen board failed',arm,a.get('problem_examples')))
        chk=rows(p/'channels.csv');errors=[]
        for k,r in zip(sel,chk):
            v=self.cols[k]
            require(int(r['route_id'])==v['route_id'] and r['geometry_id']==v['sha256'] and int(r['transitions'])==v['transitions'],'selected option mismatch')
            errors.append((abs(float(r['loss_db'])-v['loss_db']),abs(float(r['length_mm'])-v['length_mm'])))
        dl,dx=map(max,zip(*errors));require(dl<2e-9 and dx<1e-7,'independent repricing')
        solved.update(max_price_error_db=dl,max_length_error_mm=dx,geometry_sha256=a['geometry_sha256'])
        write(p/'solver.json',solved)
        print(self.domain,arm,self.T0,a['length_m'],a['mean_loss_db'],a['max_loss_db'],'gap',solved['solver_gap'],flush=True)
        return a
    def length_tie(self):
        # Robustness to geometric degeneracy. Fix the exact same integer
        # length score returned by D5, then take the most favorable mean.
        cells=rows(self.dest/'D5'/'chosen.csv')
        score=sum(round(float(r['length_mm'])*1e9)for r in cells)
        begin=time.perf_counter()
        sel,q=self.optimize('D5t','length_then_mean',np.rint(self.C*1e9),budget=self.T0,length_score=score)
        require(sel is not None and int(np.sum(np.rint(self.L[sel]*1e9)))==score,'length tie score')
        return self.publish('D5t',sel,[q],time.perf_counter()-begin,unit='1e-9 dB conditional on D5 integer length score',length_score=score)
    def run(self,with_tie=True):
        # D4 uses the solver's deterministic integral solution. No length/loss tie breaker.
        t=time.perf_counter();sel,q=self.optimize('D4','count',self.T)
        require(sel is not None,'empty selection')
        self.T0=int(self.T[sel].sum());self.manifest.update(fixed_transitions=self.T0,count_proved_by_milp=q['optimal'])
        write(self.dest/'library.json',self.manifest)
        out={'D4':self.publish('D4',sel,[q],time.perf_counter()-t,tie='first optimum returned by pinned solver, original column order, no secondary cost')}
        for arm,label,c,unit in [('D5','length',self.L,'1e-9 mm'),('D6','mean',self.C,'1e-9 dB')]:
            t=time.perf_counter()
            sel,q=self.optimize(arm,label,np.rint(c*1e9),budget=self.T0)
            out[arm]=self.publish(arm,sel,[q],time.perf_counter()-t,unit=unit)
        # Peak cap is searched over actual floating-point catalogue entries, not rounded labels.
        t=time.perf_counter()
        # Direct construction avoids cancellation when a route has a unique cheapest option.
        mins=np.full(1024,np.inf);np.minimum.at(mins,self.index,self.C)
        low=float(max(mins));high=float(max(self.C[sel]));grid=np.unique(self.C[(self.C>=low)&(self.C<=high)])
        lo=0;hi=len(grid)-1;solves=[];trial=0
        while lo<hi:
            k=lo if trial==0 else (lo+hi)//2
            trial+=1
            v,rec=self.optimize('D7','cap%02d'%trial,np.zeros(self.n),cap=float(grid[k]),budget=self.T0)
            solves.append(rec)
            if v is not None:hi=k
            else:lo=k+1
        peak=float(grid[lo])
        chosen,rec=self.optimize('D7','conditional_mean',np.rint(self.C*1e9),cap=peak,budget=self.T0)
        solves.append(rec)
        out['D7']=self.publish('D7',chosen,solves,time.perf_counter()-t,peak_floor_db=low,peak_cap_db=peak,unit='exact catalog peak, conditional 1e-9 dB')
        require(abs(out['D7']['max_loss_db']-peak)<1e-9,'peak result mismatch')
        write(self.dest/'summary.json',out)
        if with_tie:
            out['D5t']=self.length_tie()
            write(self.dest/'summary.json',out)
        return out
