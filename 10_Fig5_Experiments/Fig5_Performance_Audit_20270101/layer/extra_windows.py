"""Local paired probes under fixed heights and obstacles. No proposal is installed."""
from wg import *
from permitted import save_ledger
def windows(w,pool,trial,d,seed,rec,start,rr,labels,evaluations,reader):
    parent=d.parent/'B3'
    v=read(parent/'validation.json')
    require(v['passed'] and v['geometry_sha256']==sha(parent/'routes.json'),'parent')
    rec.update(mode='stationary',parent_sha256=v['geometry_sha256'],budget=10240,source_code=sha(Path(__file__)))
    hh={int(x['route_id']):int(x['used'])for x in rows(parent/'routes_choices.csv')}
    for r in read(parent/'routes.json')['routes']:
        t,why=w.test(r);require(t,why)
        w.put(r['route_id'],dict(r=r,checked=t))
    require(sum(map(len,w.near.values()))==2*v['crossings'],'frozen contacts')
    out=[]
    for i,r in enumerate(rr,1):
        old=w.remove(i);h=hh[i];opts,by=pool(i)
        def metrics(c):return (len(c['checked'][2]),len(c['r']['parts'])//2,c['checked'][3])
        scores=[metrics(old)];families=[]
        for j,f in enumerate([0,0,0,0,1,1,4,4,2,3]):
            seq=by[f] or by[0]
            k=seq[(seed*71+i*589+j)%len(seq)] if j else 0
            c=trial(i,k,h,'window',j)
            families.append(evaluations[-1][5])
            scores.append(metrics(c) if c else None)
        def best(ix):return min(scores[t] for t in [0,*ix] if scores[t] is not None)
        for code,extra in [('C1',[5,6]),({'opposite':'C5','same':'C3','adjacent':'C2'}[r['relation']],[7,8]),('C4',[9,10])]:
            common=[1,2] if code!='C4' else [1,2,5,6,7,8]
            base=best(common+[3,4]);equal=best(common+extra);nested=best(common+[3,4]+extra)
            entry=dict(seed=seed,route_id=i,relation=r['relation'],contrast=code,level=h,base_slots=len(common)+2,equal_slots=len(common)+2,nested_slots=len(common)+4,eligible=sum(families[t-1]!=0 for t in extra),feasible_extra=sum(families[t-1]!=0 and scores[t] is not None for t in extra),displaced_loss=int(equal>nested),improved_equal=int(equal<base),improved_nested=int(nested<base))
            for nm,val in [('old',scores[0]),('base',base),('equal',equal),('nested',nested)]:
                entry.update({nm+'_'+k:x for k,x in zip(('incidence','lifts','mm'),val)})
            out.append(entry)
        w.put(i,old)
    require(len(evaluations)==10240 and sum(map(len,w.near.values()))==2*v['crossings'],'frozen budget')
    table(d/'windows.csv',out)
    save_ledger(d,evaluations)
    rec.update(calls=len(evaluations),elapsed_s=time.perf_counter()-start,finish=timestamp())
    write(d/'task.json',rec)
    return (len(out),len(evaluations))

