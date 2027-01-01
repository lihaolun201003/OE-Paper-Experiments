"""Auxiliary symmetric/SA x basic/full factorial. Independent output.
Keeps the same catalog, gate, ticket sequence, solver and validation as A2.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from study import *
from permitted import allowed
from concurrent.futures import ProcessPoolExecutor
import statistics,math
from scipy.stats import t
base=RESULTS/sys.argv[1]
dst=BASE/'diagnostics'/sys.argv[1]/'interaction'
def compute(seed):
    # Mirror only the inputs required by allowed() into the auxiliary directory.
    src=base/str(seed)
    parent=dst/str(seed)
    if (parent/'SymF'/'done.json').is_file():
        return read(parent/'SymF'/'done.json')['result']
    shutil.copytree(src/'symmetric',parent/'symmetric',dirs_exist_ok=True)
    CFG['methods']['SymF']='symmetric';CFG['banks']['SymF']='F'
    result=allowed(dst,seed,'SymF')
    fold=parent/'SymF'
    write(fold/'done.json',dict(result=result,files={p.name:sha(p)for p in fold.glob('*')if p.is_file()and p.name!='done.json'}))
    print(seed,result,flush=True)
    return result
if __name__=='__main__':
    seeds=[1909] if sys.argv[1].startswith('check') else CFG['seeds']
    ensure(dst)
    if '--summarize' not in sys.argv:
        shutil.copytree(base/'shared/F',dst/'shared/F',dirs_exist_ok=True)
        write(dst/'settings.json',dict(method='symmetric',bank='F',budget=CFG['allow_dp'],seeds=seeds,script=sha(Path(__file__)),parent=sha(base/'permitted_lock.json')))
        with ProcessPoolExecutor(int(sys.argv[2]))as pool:list(pool.map(compute,seeds))
    data=[];stats=[]
    for s in seeds:
        a=base/str(s);b=dst/str(s)/'SymF'
        if not (a/'A2'/'done.json').exists():continue
        cases=[a/'B0',a/'B3',b,a/'A2']
        q=[read(x/'task.json')for x in cases];z=[read(x/'validation.json')for x in cases]
        assert all(v['calls']==10240 for v in q)
        assert all(q[i]['labels_sha256']==q[i+2]['labels_sha256']for i in [0,1])
        assert all(q[i]['catalog']['sha256']==q[i+1]['catalog']['sha256']for i in [0,2])
        if not all(v['passed']for v in z):continue
        for k in ['crossings','crossing_pairs','transitions','length_m','mean_loss_db']:
            s0,s1,f0,f1=[v[k]for v in z]
            data.append(dict(seed=s,metric=k,symmetric_basic=s0,sa_basic=s1,symmetric_full=f0,sa_full=f1,sa_delta_basic=s1-s0,sa_delta_full=f1-f0,interaction=(f1-f0)-(s1-s0)))
    for key in sorted(set(x['metric']for x in data)):
        a=[x for x in data if x['metric']==key];n=len(a)
        u=[x['interaction']for x in a];h=float(t.ppf(.975,n-1))*statistics.stdev(u)/math.sqrt(n) if n>1 else None
        stats.append(dict(metric=key,n=n,**{k:statistics.mean(x[k]for x in a)for k in list(a[0])[2:]},ci95_lo=statistics.mean(u)-h if h is not None else None,ci95_hi=statistics.mean(u)+h if h is not None else None))
    if data:table(dst/'interaction_by_seed.csv',data);table(dst/'interaction_means.csv',stats)
