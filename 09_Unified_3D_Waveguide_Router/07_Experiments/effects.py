"""Board-wise association and paired contrasts. No waveguide is a replicate."""
from wg import *
import statistics as st, math
from collections import defaultdict
from functools import lru_cache
from scipy.stats import t as student,rankdata
import numpy as np
@lru_cache(None)
def critical(n):return float(student.ppf(.975,n-1))
def describe(v):
    a=[float(x)for x in v if x is not None and x!='' and math.isfinite(float(x))]
    n=len(a)
    if not n:return dict(n=0,mean=None,sd=None,median=None,ci_low=None,ci_high=None,minimum=None,maximum=None)
    m=st.mean(a);sd=st.stdev(a) if n>=2 else None
    span=critical(n)*sd/math.sqrt(n) if n>=2 else None
    return dict(n=n,mean=m,sd=sd,median=st.median(a),ci_low=m-span if n>=2 else None,ci_high=m+span if n>=2 else None,minimum=min(a),maximum=max(a))
mainmetrics='crossings transitions vertical_mm length_m mean_loss_db p95_loss_db max_loss_db'.split()
components=['mean_'+x+'_db'for x in ('propagation','planar','vertical','spatial','crossing')]
extra='short_s inclined through median_loss_db p99_loss_db above_1_db above_1_5_db'.split()
statcols=mainmetrics+components+extra+'initial_score final_score initial_crossings min_clearance_um min_radius_mm accepted_moves body_matches movable_flat_length_match runtime_s task_s kernel_s validation_s solver_s solver_gap initial_dp post_dp calls post_leaders post_repairs accepted multi_committed rolled_back generated_options n_options n_edges isolated_reduction xy_changed move_schedule_changed'.split()
factors={'C':['C0','C1','C2','C3'],'C_local':['L0','L1','L2','L3'],'C_window':['W0','W1','W2','W3'],'C_zero':['C0','C1','C2','C3'],'C_zero_post':['C0','C1','C2','C3'],'D_I':['D0','D1','D2','D3']}
factors.update({'E_C':['C0','C1','C2','C3'],'E_C_recovered':['C0','C1','C2','C3']})
def compare_sets(groups):
    effects=[]
    def simple(g,a,b):
        effects.append((g,a+'-'+b,{a:1.,b:-1.},a,b))
    for j in range(1,4):simple('A','A%d'%j,'A%d'%(j-1))
    simple('A','A3','A0')
    for g in ['B','B_initial','B_zero','B_zero_post','E_B','E_B_recovered']:
        for arm in ['B0','B1','B2']:simple(g,'B3',arm)
    for g,arms in factors.items():
        a,b,c,d=arms
        for t,r in [(b,a),(c,a),(d,b),(d,c),(d,a)]:simple(g,t,r)
        for label,co in [('factor_1',[-.5,.5,-.5,.5]),('factor_2',[-.5,-.5,.5,.5]),('interaction',[1.,-1.,-1.,1.])]:
            effects.append((g,label,dict(zip(arms,co)),None,None))
    for g in ['D_II_frozen','D_II_new','D_II_geometric']:
        for pair in [('D5','D4'),('D6','D4'),('D6','D5'),('D7','D5'),('D7','D6'),('D5t','D5'),('D6','D5t')]:
            simple(g,*pair)
    for a,b in zip(['D3','R1','R2','R3','D6'],['Start','D3','R1','R2','R3']):
        simple('Pipeline',a,b)
    return [x for x in effects if x[0]in groups]
def statistics(groups,out):
    # groups[scope][arm][seed] holds a board once in each particular analysis.
    groupstats=[];contrasts=[];summary=[];metrics=statcols+['success_rate','routed','violations','unresolved','unpriced_routes']
    for scope,arms in groups.items():
        for arm,entries in arms.items():
            for metric in metrics:
                a=[r[metric] for r in entries.values() if r.get(metric)!=None and (r.get('passed') or metric in ('success_rate','routed','violations','unresolved','unpriced_routes'))]
                if not a:continue
                groupstats.append(dict(scope=scope,arm=arm,metric=metric,requested=len(entries),**describe(a)))
    for scope,name,co,test,ref in compare_sets(groups):
        ag=groups[scope];seeds=list(dict.fromkeys(s for a in co for s in ag.get(a,{})))
        cols=mainmetrics+['runtime_s']
        if scope.startswith('B'):cols+=['final_score','body_matches','movable_flat_length_match']
        if scope.startswith('C'):cols+=['short_s','inclined','through','isolated_reduction']
        if scope.startswith(('D_II','E_'))or scope=='A':cols+=components+extra
        if scope=='D_I':cols+=['post_leaders','post_repairs','kernel_s']
        for metric in dict.fromkeys(cols):
            values=[];changes=[]
            for seed in seeds:
                r={a:ag.get(a,{}).get(seed,{}) for a in co}
                if not all(t.get('passed')and t.get(metric)!=None for t in r.values()):continue
                x=math.fsum(w*r[a][metric]for a,w in co.items())
                base=r[ref][metric] if ref else None
                change=x*100/base if base else None
                values.append(x);changes.append(change)
                contrasts.append(dict(scope=scope,contrast=name,metric=metric,seed=seed,test=r[test][metric] if test else None,reference=base,delta=x,change_pct=change))
            if not values:continue
            eps=1e-10 if metric.endswith('_db')else 1e-12
            summary.append(dict(scope=scope,contrast=name,metric=metric,requested=len(seeds),**describe(values),lower=sum(x< -eps for x in values),equal=sum(abs(x)<=eps for x in values),higher=sum(x>eps for x in values),mean_change_pct=describe(changes)['mean']))
    table(out/'Group_statistics.csv',groupstats)
    table(out/'Paired_runs.csv',contrasts)
    table(out/'Paired_summary.csv',summary)
    side=[]
    for name,arms in factors.items():
        for arm in arms:
            for seed,r in groups.get(name,{}).get(arm,{}).items():
                side.append(dict(scope=name,seed=seed,arm=arm,factor_1=arms.index(arm)%2,factor_2=arms.index(arm)//2,**{k:r.get(k)for k in mainmetrics+['short_s','inclined','through','passed','runtime_s']}))
    for row in side:
        one,two=('joint','variable_xy') if row['scope']=='D_I' else ('inclined','through') if row['scope']=='C_window' else ('short_s','turning')
        row.update(factor_1_name=one,factor_2_name=two)
    if side:table(out/'Factorial_runs.csv',side)
    cross=[]
    if groups.get('B'):
        for seed in groups['B']['B3']:
            rec=[groups['B'][a][seed]for a in ('B0','B1','B2','B3')]
            for k in ['initial_crossings','crossings']:
                if any(not r.get('passed')or r.get(k)is None for r in rec):continue
                x=[r['final_score']for r in rec];y=[r[k]for r in rec]
                if len(set(x))<=1 or len(set(y))<=1:continue
                cross.append(dict(seed=seed,stage=k,methods=4,pearson=float(np.corrcoef(x,y)[0,1]),spearman=float(np.corrcoef(rankdata(x),rankdata(y))[0,1]),best_score_arm='B%d'%x.index(min(x)),fewest_crossings_arm='B%d'%y.index(min(y))))
    if cross:table(out/'Proxy_correlations.csv',cross)
    return groupstats,summary
