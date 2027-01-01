"""Review raw SA moves without using the incremental neighbor matrix."""
from analyze_layer import *
import random
def replay(seed,arm):
    if arm=='B3':d=FORMAL/str(seed)/'sa'
    else:d=RESULTS/str(seed)/('labels_'+arm)
    s=read(d/'assignment.json');lbl=rows(d/'labels.csv')
    z=[int(x['start_layer']) for x in lbl]
    zbest=z.copy()
    src=W if arm=='X' else A
    edges=np.nonzero(np.triu(src,1));weights=src[edges].astype(int)
    def score(z):
        # Directly sum the upper triangular edge list.
        n=np.array(z);return int(weights[n[edges[0]]==n[edges[1]]].sum())
    sc=best=score(z)
    require(sc==s['initial_score'],'initial full score')
    curve=[];accepted=0;at=0
    with gzip.open(d/'history.csv.gz','rt',encoding='utf-8-sig',newline='') as f:
        reader=csv.reader(f)
        require(next(reader)=='iteration temperature route_i route_j delta accepted accepted_total current_score best_score best_iteration'.split(),'columns')
        for t,line in enumerate(reader):
            n,temp,i,j,delta,take,count,current,opt,when=line
            require(int(n)==t,'missing record')
            if t:
                i,j=int(i)-1,int(j)-1;delta=int(delta)
                require(i!=j and z[i]!=z[j],'null move')
                require((tag[i]==tag[j] and family_code[i]!='U') if arm=='K' else rr[i]['source_row']==rr[j]['source_row'],'swap domain')
                if t%1000==0:
                    # Every thousandth move, compare a newly calculated incident energy.
                    w=np.asarray(z)
                    def incident(i,a,j,b):
                        return int(src[i,w==a].sum()+src[j,w==b].sum())
                    d0=incident(i,z[j],j,z[i])-incident(i,z[i],j,z[j])-2*int(src[i,j])
                    require(d0==delta,'wrong energy difference')
                if take=='1':
                    sc+=delta;accepted+=1
                    z[i],z[j]=z[j],z[i]
                    if sc<best:best=sc;at=t;zbest=z.copy()
                else:require(delta>0 and take=='0','invalid reject')
            require((sc,best,accepted,at)==tuple(map(int,(current,opt,count,when))),'log mismatch')
            if t%1000==0:
                curve.append(dict(arm=arm,seed=seed,iteration=t,temperature=float(temp),current=sc,best=best,accepted=accepted,best_iteration=at))
            if t%10000==0:require(score(z)==sc,'full score drift')
    require(t==60000 and accepted==s['accepted_moves'] and s['final_score']==score(zbest) and key(zbest)==s['labels_sha256'],'replayed best mismatch')
    return dict(seed=seed,arm=arm,moves=t,accepted=accepted,best=best,best_at=at,label_sha256=key(zbest),log_sha256=sha(d/'history.csv.gz'),passed=True),curve
def audit_sources():
    base=BASE.parents[1]/'OpticalWaveguideRouter2D/four_side_1024/fanout1024'
    files=[]
    for folder in ('01_Inputs','02_Router','03_Geometry','05_Optical_Model','06_Validation'):
        for p in sorted((BASE/folder).rglob('*')):
            if p.is_file() and p.suffix in ('.py','.json','.hpp','.cpp','.csv','.gz','.exe'):
                old=PREV/p.relative_to(BASE)
                if p.name in ('family.py','weighted.py','priority.py','opriority.py'):continue
                require(old.is_file() and sha(old)==sha(p),p)
                files.append(dict(kind='preserved_source',path=ref(p),reference=ref(old),sha256=sha(p)))
    for p in (BASE/'study.py',BASE/'wg.py',BASE/'config.json'):
        require(sha(p)==sha(PREV/p.name),'core change')
        files.append(dict(kind='preserved_source',path=ref(p),reference=ref(PREV/p.name),sha256=sha(p)))
    for p in ['run_layer.py','project_xy.py','analyze_layer.py','diagnose_routes.py','check_layer.py','02_Router/weighted.py','02_Router/family.py']:
        files.append(dict(kind='new',path=p,sha256=sha(BASE/p)))
    for p in [base/'coldstart20/run_nonc4.py',base/'nonc4/assign_opt.py',base/'nonc4/run_nc.py',base/'layer2d.py',OLD/'selection.json',OLD/'screening_annealing.json',OLD/'E3_summary_seed11.json',OLD/'E3_family_pure_sa_seed11/optimization_history.csv',OLD/'E3_family_pure_sa_seed11/manual_frozen_check.json',OLD/'E3_family_pure_sa_seed11/assignment_1024.csv',OLD/'E3_family_pure_sa_seed11/routes_l3d.json',OLD/'E5_joint_repair_final/routes_l3d.json']:
        files.append(dict(kind='history',path=ref(p),sha256=sha(p)))
    require(sha(OLD/'E3_family_pure_sa_seed11/routes_l3d.json')==sha(OLD/'E5_joint_repair_final/routes_l3d.json'),'E3 E5')
    table(OUT/'source_manifest.csv',files)
    pilots=[]
    for arm in ('BC','X','G','K0','K'):
        d=RESULTS/'pilot'/'20270101'/arm
        v=read(d/'validation.json')
        s=read(d.parent/('labels_'+arm)/'assignment.json')
        require(v['passed'] and v['geometry_sha256']==sha(d/'routes.json'),'pilot')
        pilots.append(dict(arm=arm,seed=20270101,passed=v['passed'],routed=v['routed'],events=v['crossings'],length_m=v['length_m'],transitions=v['transitions'],chord=s['chord_contacts'],projected=s['projection_contacts']))
    table(OUT/'pilot.csv',pilots)
    for seed in CFG['seeds']:
        for arm in ('K','K0'):
            ld=RESULTS/str(seed)/('labels_'+arm)
            assigned=rows(ld/'labels.csv')
            require(all(int(assigned[i-1]['assigned_layer'])==v for i,v in fixed.items()),'U target')
            require(all(int(assigned[i]['assigned_layer']) in family.ALLOC[tag[i]] for i,t in enumerate(family_code) if t!='U'),'direction group')
    b=rows(OUT/'boards.csv');require(len(b)==93,'coverage')
    require(all(r['passed']=='True' and r['routed']=='1024' and r['violations']==r['unresolved']=='0'for r in b),'geometry failures')
if __name__=='__main__':
    audit_sources()
    checks=[];cv=[]
    for arm in ['B3','X','K']:
        for seed in CFG['seeds']:
            x,c=replay(seed,arm);checks.append(x);cv.extend(c)
        print(arm,'replayed',flush=True)
    table(OUT/'curve_audit.csv',checks)
    table(OUT/'curves_1k.csv',cv)
    table(OUT/'curves_1k_means.csv',summary(cv,['arm','iteration']))



