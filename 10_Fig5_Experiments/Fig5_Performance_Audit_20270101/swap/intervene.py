"""Post hoc diagnosis only. Replace nested return-arm lengths without rerouting."""
from replay import *
from port_u import u_layers,u_arms
from tangents import tangent
from permitted import schedule
import verify, catalogue, math
from collections import Counter

def compare_history():
    rr=netlist.load();idx=u_layers(rr);arms=u_arms(rr)
    data=[]
    for m in rows(PREV/'audit/historical_boards.csv'):
        if m['board'] not in OLD.values():continue
        raw=PROJ/m['file'];require(sha(raw)==m['sha256'],'historical file drift')
        routes=read(raw)['routes']
        for r in routes:
            if r['relation']!='same':continue
            i=r['route_id'];p,q=netlist.ports(r)
            require(idx[i]==decode(r),'layer')
            arc,last=[a for a in r['parts'][2]['primitives'] if a['kind']=='arc']
            a,b=math.dist(p,arc['p0']),math.dist(q,last['p1'])
            err=max(abs(arms[i]-a),abs(arms[i]-b))
            require(err<1e-7,'reconstruction mismatch')
            data.append(dict(board=m['board'],route_id=i,source=r['source_endpoint'],target=r['target_endpoint'],group=r['manual_group'],layer=idx[i],arm_port_mm=arms[i],old_arm_1_mm=a,old_arm_2_mm=b,max_error_mm=err))
    require(len(data)==3*368,'count')
    table(BASE/'port_u_reconstruction.csv',data)

def intervene(job):
    seed,arm=job; source=OUT/str(seed)/arm; target=ensure(BASE/'u_diagnostic'/str(seed)/arm)
    rr=netlist.load();idx=u_layers(rr);arms=u_arms(rr)
    v=read(source/'validation.json'); require(v['passed'] and v['geometry_sha256']==sha(source/'routes.json'),'source mismatch')
    before=read(source/'routes.json')['routes']
    after=[];changed=[]
    for r in before:
        i=r['route_id']
        if i not in idx or decode(r)!=idx[i]:
            after.append(r);continue
        route=rr[i-1]
        h=arms[i];ps=tangent(route,h,h);src=index(route['start_z_mm'])
        moves=schedule(ps,src,idx[i])
        require(moves is not None,'schedule failure')
        new=dict(route,parts=catalogue.lift(ps,src,moves))
        require(decode(new)==decode(r),'height change')
        for k in [1,3]:
            for j in ['start','end']:
                require(math.dist(new['parts'][k][j],r['parts'][k][j])<1e-7,'changed transition placement')
        changed.append(i);after.append(new)
    dest=target/'routes.json'
    board(dest,after)
    w=verify.check_file(dest,target,True,flags(ARMS[arm][1]))
    meta=dict(seed=seed,arm=arm,input_sha256=v['geometry_sha256'],output_sha256=sha(dest),labels_changed=0,replaced_U=len(changed),left_unchanged_U=368-len(changed),new_search_calls=0,before_crossings=v['crossings'],before_length_m=v['length_m'],before_transitions=v['transitions'],before_loss_db=v.get('mean_loss_db'),passed=w['passed'],violations=w.get('violations'),unresolved=w.get('unresolved'),after_crossings=w.get('crossings'),after_length_m=w.get('length_m'),after_transitions=w.get('transitions'),after_loss_db=w.get('mean_loss_db'))
    if w['passed']:
        require(v['transitions']==w['transitions'] and v['short_s']==w['short_s'],'shape leak')
        def counts_unaffected(d):
            return Counter((e['route_a'],e['route_b'],e['z_um'],e['x_mm'],e['y_mm']) for e in rows(d/'events.csv') if int(e['route_a']) not in idx and int(e['route_b']) not in idx)
        old=counts_unaffected(source);new=counts_unaffected(target)
        require(old==new,'unexpected change to non-U event')
        meta.update(events_removed=v['crossings']-w['crossings'],untouched_non_U_events=sum(old.values()),U_events_before=v['crossings']-sum(old.values()),U_events_after=w['crossings']-sum(new.values()))
    write(target/'diagnostic.json',meta)
    return meta

if __name__=='__main__':
    compare_history()
    with ProcessPoolExecutor(max_workers=2) as pool:
        data=[]
        for seeds in [[11],SEEDS[1:]]:
            for r in pool.map(intervene,[(s,a) for s in seeds for a in ARMS]):
                print(r['seed'],r['arm'],r['passed'],r.get('events_removed'),flush=True); data.append(r)
                table(BASE/'u_diagnostic.csv',data)
