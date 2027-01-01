"""Local analytic (unrestricted by RSoft availability) single-corner 2->1 study."""
from wg import *
import free_shapes as fs
import continuous as g, verify, math, random
from collections import Counter
from primitives import line
from functools import lru_cache

def windows(r):
    ps=r['parts']
    for i in range(2,len(ps)-2,2):
        a,b,c=ps[i-1:i+2]
        if a['kind']!='transition' or c['kind']!='transition':continue
        if ''.join(x['kind'][0]for x in b['primitives'])!='lal':continue
        if not 1e-7<abs(a['z0']-c['z1'])<.450000001:continue
        require(b['primitives'][1]['radius']==15.,'fixed projection radius')
        yield fs.Window.from_parts(r,i-1,i,i+1),fs.Bridge(r,i-1,i+1)

def ordinary(w,bridge,j):
    """An R15 vertical S fits on either leg of the original planar corner."""
    a,b=w.start,w.end;z0=a[2];z1=b[2];h=abs(z1-z0)
    theta=math.acos(1-h/30);span=30*math.sin(theta)
    on_left=j%2==0
    length=bridge.lines[0 if on_left else -1];room=length-span-.05
    if room<0:return
    # Nested deterministic locations. Preserve one positive straight on either side.
    off=.025+room*(((1+j//2)*.6180339887498949)%1.)
    origin=w.d if on_left else w.e
    v=g.add(a,bridge.lines[0],w.d) if on_left else g.add(b,-bridge.lines[-1],w.e)
    p=g.add(a if on_left else v,off,origin);q=g.add(p,span,origin)
    pa,pb=[list(x[:2]) for x in (p,q)]
    def L(x,y):return line(list(x[:2]),list(y[:2]))
    return [dict(kind='flat',z_mm=z0,primitives=([L(a,p)] if on_left else [L(a,g.add(a,bridge.lines[0],w.d)),None,L(v,p)])),
            dict(kind='transition',start=pa,end=pb,z0=z0,z1=z1,direction=list(origin[:2]),radius_mm=15.,theta_rad=theta,length_mm=30*theta,footprint_mm=span),
            dict(kind='flat',z_mm=z1,primitives=([L(q,v),None,L(g.add(b,-bridge.lines[-1],w.e),b)] if on_left else [L(q,b)]))]

def candidate(w,b,r,kind,j):
    if kind=='ordinary':
        parts=ordinary(w,b,j)
        if parts:
            sec=parts[0 if j%2 else 2]['primitives'];sec[1]=r['parts'][w.turn]['primitives'][1]
        return parts
    if kind=='inclined':
        fraction=(1.,.66,.4,.25,.16,.10,.08,.05)
        f=fraction[min(len(fraction)-1,(j+2)//3)];angle=w.turn_deg*f
        origin=(w.turn_deg-angle)*([.0,.5,1.][(j-1)%3] if j else 0.)
        if angle<1.:return
        x=w.make(origin,angle)
        if x:return [dict(kind='skew_turn',pieces=x)]
        return
    # Keep the setback of the existing projection. The true 3D radius is obtained
    # by solving the inclination, never by a tunable additional radius strategy.
    ratio=(1.,.5,2.,.25,4.,.125,8.)[j%7]
    a,c=[(0.,0.),(.025,0.),(0.,.025),(.05,.05),(.025,.05),(.05,.025)][min(j//7,5)]
    if a+c>=b.H:return
    rec=b.make(a,c) if ratio==1 else fs.make(b,a,c,ratio,None)
    if rec:return [dict(kind='through_ramp',pieces=rec['pieces'])]

def joined(r,w,parts):
    head=r['parts'][:w.lo];tail=r['parts'][w.hi+1:]
    if parts[0]['kind']=='flat':
        def join(a,b):
            require(a['z_mm']==b['z_mm'],'flat level')
            return dict(a,primitives=a['primitives']+b['primitives'])
        full=head[:-1]+[join(head[-1],parts[0]),parts[1],join(parts[-1],tail[0])]+tail[1:]
    else:full=head+parts+tail
    return dict(r,parts=full)

def experiment(start,dest,flags,seed,slots):
    dest=ensure(dest);t=time.perf_counter()
    require(slots%3==0 and not flags['short_s'] and flags['vertical'] and not flags['variable_radius'],'free-window domain')
    v=read(start/'validation.json')
    require(v['passed'] and v['crossings']==v['inclined']==v['through']==v['short_s']==0 and v['geometry_sha256']==sha(start/'routes.json'),'window origin')
    rr=read(start/'routes.json')['routes']
    index=g.Index(p for r in rr for p in g.expand(r));stats=Counter()
    timing=[];logs=[];accepted=[];invalid=[];alternatives=[]
    perm=list(rr);random.Random(seed+119).shuffle(perm)
    changed=[];taken=[];evidence=[]
    for r in perm:
        rid=r['route_id'];options=[]
        for w,b in windows(r):
            record=dict(route_id=rid,first=w.lo,last=w.hi,turn_deg=w.turn_deg,delta_um=round(1000*(w.end[2]-w.start[2])),slots=slots)
            counts=Counter();best=None
            for k in range(slots):
                kind=('ordinary','inclined','through')[k%3]
                if kind!='ordinary' and not flags[kind]:kind='ordinary'
                rank=counts[kind+'_tickets'];counts[kind+'_tickets']+=1
                parts=candidate(w,b,r,kind,rank)
                if not parts:continue
                counts[kind+'_constructed']+=1
                try:pieces=list(g.expand(dict(route_id=rid,parts=parts)))
                except ValueError as e:
                    counts[kind+'_invalid']+=1
                    invalid.append(dict(route_id=rid,window=w.lo,kind=kind,rank=rank,error=str(e)))
                    continue
                if index.clashes(pieces,.05):continue
                new=joined(r,w,parts)
                try:score,spans=verify.check_route(new)
                except ValueError as e:
                    counts[kind+'_invalid']+=1
                    invalid.append(dict(route_id=rid,window=w.lo,kind=kind,rank=rank,error=str(e)))
                    continue
                counts[kind+'_feasible']+=1
                digest=key(new)
                entry=dict(route_id=rid,window=w.lo,kind=kind,rank=rank,ticket=k,length_mm=score['length_mm'],transitions=score['transitions'],geometry_id=digest)
                alternatives.append(dict(**entry,parts=parts))
                if best is None or entry['length_mm']<best[0]['length_mm']-1e-8:best=(entry,new,pieces)
            stats.update(counts)
            for kind in ('ordinary','inclined','through'):
                for metric in ('tickets','constructed','invalid','feasible'):record[kind+'_'+metric]=counts[kind+'_'+metric]
            record['best_kind']=best[0]['kind'] if best else ''
            record['has_candidate']=int(bool(best));logs.append(record)
            if best:options.append(best)
        for entry,new,pieces in sorted(options,key=lambda x:x[0]['length_mm']):
            if taken and g.Index(taken).clashes(pieces,.05):continue
            taken.extend(pieces);changed.append(new)
            accepted.append(entry);break
        else:changed.append(r)
    elapsed=time.perf_counter()-t
    table(dest/'windows.csv',logs)
    table(dest/'accepted.csv',accepted,'route_id window kind rank ticket length_mm transitions geometry_id'.split())
    table(dest/'invalid.csv',invalid,'route_id window kind rank error'.split())
    write(dest/'feasible_windows.json.gz',alternatives,True)
    board(dest/'routes.json',changed)
    stats2=dict(seed=seed,start_sha256=v['geometry_sha256'],flags=flags,windows=len(logs),window_slots=slots,tickets=slots*len(logs),isolated_windows=sum(r['has_candidate'] for r in logs),accepted=len(accepted),elapsed_s=elapsed,by_kind=stats,inserted=Counter(x['kind']for x in accepted),start_transitions=v['transitions'])
    write(dest/'local.json',stats2)
    check=verify.check_file(dest/'routes.json',dest,False,flags)
    require(check['passed'] and check['transitions']==v['transitions']-len(accepted),'failed analytic local board')
    return stats2,check
