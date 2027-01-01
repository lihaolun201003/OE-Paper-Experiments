"""Attribute the residual gap to observed opposite-route shape classes."""
from analyze_layer import *
from run_priority import REF
def audit():
    rec=[]
    for arm,seeds in [('E5_seed11',[11]),('US',CFG['seeds']),('Q',CFG['seeds'])]:
        for seed in seeds:
            d=HIST/'revalidation/E5_seed11' if arm=='E5_seed11' else (REF if arm=='US'else RESULTS)/str(seed)/arm
            cs=rows(d/'channels.csv')
            kinds={}
            for e in cs:
                i=int(e['route_id'])-1
                if family_code[i]!='O':continue
                kinds[i]={(0,0):'straight',(2,0):'Q2',(2,1):'single_S',(4,2):'double_S',(4,0):'Q4'}[int(e['arcs']),int(e['short_s'])]
            require(len(kinds)==256,'opposite')
            counts=Counter(kinds.values())
            x=Counter()
            for e in rows(d/'events.csv'):
                i,j=int(e['route_a'])-1,int(e['route_b'])-1
                if i in kinds and j in kinds:
                    x['OO']+=1
                    if 'Q4'in(kinds[i],kinds[j]):x['OO_Q4']+=1
                    elif 'double_S'in(kinds[i],kinds[j]):x['OO_double_S_no_Q4']+=1
                    else:x['OO_basic']+=1
            rec.append(dict(arm=arm,seed=seed,**{k:counts[k]for k in ('straight','Q2','single_S','double_S','Q4')},mean_mm=statistics.mean(float(cs[i]['length_mm'])for i in kinds),**{k:x[k] for k in ('OO','OO_Q4','OO_double_S_no_Q4','OO_basic')}))
    table(OUT/'opposite.csv',rec)
    table(OUT/'opposite_means.csv',summary(rec,['arm']))
if __name__=='__main__':audit()

