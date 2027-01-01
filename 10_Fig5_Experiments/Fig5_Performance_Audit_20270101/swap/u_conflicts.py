"""Identify primary D56 blocker pairs, without counting downstream errors twice."""
from replay import *
from port_u import u_layers

def classify():
    rr=netlist.load()
    orig=u_layers(rr);dedicated=set(orig.values())
    pairs=[];migrations=[]
    for row in rows(BASE/'u_diagnostic.csv'):
        seed,arm=row['seed'],row['arm']
        targets=OUT/seed/arm
        d=BASE/'u_diagnostic'/seed/arm
        sel={int(r['route_id']):(int(r['assigned']),int(r['used'])) for r in rows(targets/'routes_choices.csv')}
        require(all((i in orig)==(h in dedicated) for i,(h,b) in sel.items()),'input not partitioned')
        v=read(d/'validation.json');issues=read(d/'issues.json') if not v['passed'] else []
        moved={i for i,(h,b) in sel.items() if h!=b}
        moved_in={i for i in moved if i not in orig and sel[i][1] in dedicated}
        u_moved={i for i in moved if i in orig}
        kept=set(orig)-moved
        reported=set()
        for item in issues:
            if not item.get('others') or 'route' not in item:continue
            rid=item['route']
            for other in item['others']:
                if not other:continue
                a,b=sorted([rid,other[0]])
                if (a,b) in reported:continue
                reported.add((a,b));ids={a,b}
                pairs.append(dict(order_seed=seed,arm=arm,reason=item['reason'],route_a=a,route_b=b,assigned_a=sel[a][0],used_a=sel[a][1],assigned_b=sel[b][0],used_b=sel[b][1],incident_to_replacement=int(bool(ids & kept)),incident_to_change=int(bool(ids & moved)),incident_to_U_reassignment=int(bool(ids & u_moved)),incident_to_non_U_entry=int(bool(ids & moved_in))))
        migrations.append(dict(order_seed=seed,arm=arm,passed=v['passed'],U_moved=len(u_moved),non_U_in_U_layers=len(moved_in),explicit_blocker_pairs=len(reported),blocker_pairs_touching_change=sum(bool({i,j}&moved) for i,j in reported),blocker_pairs_touching_replaced_U=sum(bool({i,j}&kept) for i,j in reported)))
    table(BASE/'u_d56_pairs.csv',pairs)
    table(BASE/'u_migrations.csv',migrations)
    return migrations,pairs
if __name__=='__main__':classify()
