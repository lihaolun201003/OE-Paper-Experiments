"""Distinguish route shapes and locate surplus events on actual D56 curves."""
from analyze_layer import *
import gzip
def diagnose(b):
    d=(BASE/b['validation']).parent
    events=rows(d/'events.csv')
    cs=rows(d/'channels.csv')
    route_class={}; r=Counter(); raw=read(BASE/b['geometry'])['routes']
    require(len(raw)==len(cs)==1024,'board')
    depths=[]
    for c in cs:
        i=int(c['route_id'])-1
        arcs=int(c['arcs']);short=int(c['short_s'])>0
        if family_code[i]=='U':
            category='U'
            z=raw[i]
            require(z['route_id']==i+1,'unsorted')
            xy=[p['p0'] for part in z['parts'] if part['kind']=='flat' for p in part['primitives']]
            side=rr[i]['source_side']
            h=max(dict(N=150-y,S=y,E=150-x,W=x)[side]for x,y in xy);depths.append(h)
        elif family_code[i]=='A':
            category='A_L' if arcs==1 else 'A_other'
        else:category='O_straight' if arcs==0 else 'O_short' if short else 'O_Q2' if arcs==2 else 'O_other'
        route_class[i]=category;r[category]+=1
    names='U A_L A_other O_straight O_short O_Q2 O_other'.split()
    more='AA_same_corner AA_mixed_corner AA_direct_both AA_direct_both_same_corner AA_direct_both_mixed_corner AA_direct_both_mixed_corner_alternate AA_non_direct AA_non_direct_same_corner AA_non_direct_mixed_corner AA_non_direct_non_alternate UU_same_edge UU_mixed_edge U_total U_non_alternate'.split()
    for e in events:
        i,j=int(e['route_a'])-1,int(e['route_b'])-1
        k=group(i,j)
        if k=='AA':
            same=tag[i]==tag[j]
            r['AA_same_corner' if same else 'AA_mixed_corner']+=1
            direct=route_class[i]==route_class[j]=='A_L'
            t='AA_direct_both' if direct else 'AA_non_direct'
            r[t]+=1
            r[t+('_same_corner' if same else '_mixed_corner')]+=1
            if not direct and not A[i,j]:r['AA_non_direct_non_alternate']+=1
            if direct and not same and A[i,j]:r['AA_direct_both_mixed_corner_alternate']+=1
        elif 'U'in k:
            r['U_total']+=1
            if not A[i,j]:r['U_non_alternate']+=1
            if k=='UU':r['UU_same_edge' if rr[i]['source_side']==rr[j]['source_side'] else 'UU_mixed_edge']+=1
    require(r['AA_same_corner']+r['AA_mixed_corner']==float(b['AA']),'AA')
    require(sum(r[k]for k in names)==1024,'classes')
    require(r['U_total']==sum(int(b[k])for k in ('UU','AU','OU')),'U')
    trial={}
    if (d/'evaluations.csv').exists():
        first=[e for e in rows(d/'evaluations.csv') if e['stage']=='pack' and e['slot']=='0' and family_code[int(e['route_id'])-1]=='A']
        require(len(first)==400 and all(e['requested_key']=='0' for e in first),'L requested')
        trial=dict(L_actual_key_zero=sum(e['key']=='0'for e in first),L_first_feasible=sum(e['feasible']=='1'and e['key']=='0'for e in first))
    return dict(arm=b['arm'],seed=b['seed'],U_depth_mean_mm=statistics.mean(depths),**{k:r[k]for k in names+more},**trial)
if __name__=='__main__':
    out=[diagnose(b) for b in rows(OUT/'boards.csv')]
    table(OUT/'shapes.csv',out)
    table(OUT/'shape_means.csv',summary(out,['arm']))

