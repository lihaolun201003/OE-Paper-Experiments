"""Build witnessed conflicts on original full paths and new stationary trials."""
from wg import *
from collections import defaultdict, Counter
import itertools, math
import numpy as np
import shapely
import catalogue, model, continuous as g, verify, select_routes as sr

def check_flags(scores,flags,locked=False):
    for a,b in [('short_s','short_s'),('inclined','inclined'),('through','through'),('vertical','ordinary'),('variable_radius','non_r15')]:
        if not flags[a] and not (locked and a=='variable_radius'):require(not scores[b],('disabled option',a,scores['route_id']))

def enumerate_options(dest,flags,paths,windows):
    # Map a geometric hash to every provenance, including duplicate rediscoveries.
    # The board IDs in 'paths' are from the same seed and a single routing lineage.
    dest=ensure(dest);pool=defaultdict(dict);source=[];trials=[]
    import netlist
    pinned=set(netlist.locks(netlist.load()))
    def add(r,label):
        i=r['route_id'];digest=key(r)
        if digest in pool[i]:
            v=pool[i][digest];v['origins'].add(label)
        else:
            v=dict(route=r,origins={label})
            pool[i][digest]=v
        return digest
    for stage,d in paths.items():
        v=read(d/'validation.json');p=d/'routes.json'
        require(v['passed'] and v['crossings']==0 and v['unpriced_routes']==0 and v['geometry_sha256']==sha(p),('unverified source',d))
        source.append(dict(board=stage,path=rel(p),sha256=sha(p),transitions=v['transitions']))
        for r in read(p)['routes']:add(r,stage)
    table(dest/'sources.csv',source)
    for prefix,d,reader in windows:
        signatures=defaultdict(dict)
        for idx,style,i,(k,jumps) in catalogue.proposals(d/'trials.moves'):
            lab=prefix+'_'+style
            sig=(k,tuple(jumps));cache=signatures[i]
            if sig not in cache:
                r=reader.routes({i:(k,jumps)})[0];cache[sig]=add(r,lab)
            else:pool[i][cache[sig]]['origins'].add(lab)
            trials.append(dict(pool=prefix,ticket=idx,style=style,route_id=i,projection=k,family=reader.get(i,k)[0],sha256=cache[sig]))
    table(dest/'trials.csv.gz',trials,['pool','ticket','style','route_id','projection','family','sha256'])
    require(set(pool)==set(range(1,1025)),'incomplete route set')
    cols=[];membership=[];evidence=[];max_diff=0.
    for i in range(1,1025):
        for j,(digest,entry) in enumerate(pool[i].items()):
            r=entry['route'];sources=entry['origins'];label='|'.join(sorted(sources))
            option=sr.make_option(r,j,label)
            require(option['sha256']==digest,'option hash')
            score,parts=verify.check_route(r);check_flags(score,flags,i in pinned)
            optical=model.evaluate(r,score['length_mm'])
            require(optical['loss_db'] is not None,'unpriced new path')
            max_diff=max(max_diff,abs(option['loss_db']-optical['loss_db']))
            require(max_diff<1e-9 and score['transitions']==option['transitions'],'new option cost')
            evidence.append(dict(column=len(cols),route_id=i,vertical_mm=score['vertical_mm'],short_s=score['short_s'],inclined=score['inclined'],through=score['through'],ordinary=score['ordinary'],min_radius_mm=score['min_radius_mm'],max_step_um=score['max_step_um'],loss_db=optical['loss_db'],guarded=optical['guarded'],unconverged=optical['unconverged']))
            cols.append(option)
            membership.append(sum(1<<k for k,x in enumerate(paths) if x in sources))
    table(dest/'evidence.csv.gz',evidence)
    write(dest/'prices.json',dict(sources=len(paths),stationary_feasible=len(trials),options=len(cols),maximum_difference_db=max_diff))
    return cols,np.asarray(membership,np.uint64),evidence

def conflict_graph(dest,cols,membership,relax=False):
    """All inter-net pairs. No same-board edge can exist after continuous clearance.
    Every retained incompatibility stores an actual witness, never a near miss.
    Geometry in the original order allows reconstruction from local span indices.
    """
    t=time.perf_counter();spans=[];ids=[];pos=[]
    for j,c in enumerate(cols):
        s=list(g.expand(c['route']));spans.extend(s);pos.extend(range(len(s)));ids.extend([j]*len(s))
    ix=g.Index(spans);idx=np.asarray(ids,dtype=np.int32)
    shared=membership[idx];seen=set();edges=[];unresolved=[];co=ix.counts
    for start in range(0,len(spans),512):
        rect=ix.box[start:start+512]+np.array([-.08,-.08,.08,.08])
        a,b=ix.tree.query(shapely.box(*rect.T));a+=start
        take=(a<b)&(ix.rid[a]!=ix.rid[b])&((shared[a]&shared[b])==0)&(np.maximum(ix.lo[a]-ix.hi[b],ix.lo[b]-ix.hi[a])<100)
        co['broad_phase_hits']+=len(a)
        for i,j in zip(a[take].tolist(),b[take].tolist()):
            u,v=ids[i],ids[j]
            if (u,v) in seen:continue
            s,t2=spans[i],spans[j]
            plane=s.lo==s.hi==t2.lo==t2.hi
            co['same_plane' if plane else 'other']+=1
            issue=g.compare(s.arc,t2.arc,.08 if plane else .05,co)
            if issue:
                if issue['status']=='violation':
                    edges.append((u,v,pos[i],pos[j]));seen.add((u,v))
                else:unresolved.append((u,v,pos[i],pos[j],issue))
    pending=[p for p in unresolved if p[:2] not in seen]
    edges.sort()
    stats=dict(spans=len(spans),options=len(cols),edges=len(edges),unresolved=len(pending),seconds=time.perf_counter()-t,tests=dict(co))
    write(dest/'conflicts.json',stats)
    if unresolved:write(dest/'indeterminate.json',unresolved)
    # A proved-only graph is a relaxation. Never call an indeterminate pair
    # an exclusion. A solution can only be released after a fresh exact board
    # check, so an undecided *selected* pair always stops the run.
    if pending:
        write(dest/'undecided_pairs.json',pending)
        require(relax,('undecided pairs',len(pending)))
    return edges

def make(dest,flags,paths,windows,relax=False):
    t=time.perf_counter()
    cols,membership,details=enumerate_options(dest,flags,paths,windows)
    print('assembled',rel(dest),len(cols),'paths',round(time.perf_counter()-t,2),'s',flush=True)
    edges=conflict_graph(dest,cols,membership,relax)
    print('witnessed',len(edges),'edges',round(time.perf_counter()-t,2),'s',flush=True)
    return cols,edges,details

def local_select(dest,cols,edges,evidence,flags,seed):
    """For each window report its own best response, then commit a compatible subset.
    No re-search follows a commit. Neighbors were always fixed to the common start."""
    manifest=sr.serialize(dest,cols,edges)
    from random import Random
    conflict=defaultdict(set);index=defaultdict(list);blocked=set();original={}
    for j,c in enumerate(cols):
        if 'start' in c['sources'].split('|'):original[c['route_id']]=j
        index[c['route_id']].append(j)
    orig=set(original.values())
    require(len(orig)==1024,'starting paths')
    for a,b,_,_ in edges:
        conflict[a].add(b);conflict[b].add(a)
        if a in orig:blocked.add(b)
        if b in orig:blocked.add(a)
    require(not blocked&orig,'initial incompatibility')
    order=list(range(1,1025));Random(seed+52147).shuffle(order)
    chosen=set(orig);logs=[]
    def weight(j):
        v=cols[j]
        return (v['transitions'],.003*evidence[j]['vertical_mm']/.05+.008*v['length_mm'])
    for rank,i in enumerate(order):
        base=original[i]
        def best(candidates):
            x=min(candidates,key=weight)
            return x if weight(x)[0]<weight(base)[0] or weight(x)[1]<weight(base)[1]-1e-7 else base
        available=[j for j in index[i] if j not in blocked]
        trial=best(available)
        take=best([j for j in available if not conflict[j]&chosen])
        chosen.remove(base);chosen.add(take)
        row=dict(rank=rank,route_id=i,valid_options=len(available),blocked=len(index[i])-len(available))
        for field,j in [('base',base),('isolated',trial),('accepted',take)]:
            row.update({field+'_column':j,field+'_transitions':cols[j]['transitions'],field+'_length_mm':cols[j]['length_mm'],field+'_loss_db':cols[j]['loss_db']})
            row.update({field+'_'+k:evidence[j][k] for k in ('short_s','inclined','through')})
        logs.append(row)
    table(dest/'windows.csv',logs)
    require(all(not conflict[j]&chosen for j in chosen)and len(chosen)==1024,'commit')
    board(dest/'routes.json',[cols[j]['route'] for j in sorted(chosen)])
    table(dest/'chosen.csv',[dict(column=i,**sr.compact(cols[i])) for i in sorted(chosen)])
    stats=dict(**manifest,n_options=len(cols),n_conflicts=len(edges),stationary_blocked=len(blocked),accepted=len(chosen-orig),local_only=sum(r['isolated_column']!=r['base_column'] for r in logs),isolated_reduction=sum(r['base_transitions']-r['isolated_transitions'] for r in logs),committed_reduction=sum(r['base_transitions']-r['accepted_transitions'] for r in logs))
    write(dest/'library.json',stats)
    return verify.check_file(dest/'routes.json',dest,False,flags)

def reload(dest):
    """Recreate a solver problem solely from the published library."""
    m=read(dest/'library.json')
    require(all(m[tag]==sha(dest/f) for tag,f in [('options','options.csv.gz'),('edges','edges.csv.gz'),('geometries','geometries.json.gz')]),'library changed')
    cols=[]
    for j,(v,r) in enumerate(zip(rows(dest/'options.csv.gz'),read(dest/'geometries.json.gz'),strict=True)):
        c=sr.make_option(r,int(v['variant']),v['sources'])
        require(j==int(v['column']) and c['sha256']==v['sha256'] and abs(c['loss_db']-float(v['loss_db']))<1e-12,'reload price')
        cols.append(c)
    edges=[tuple(int(x[k]) for k in ('left','right','span_i','span_j')) for x in rows(dest/'edges.csv.gz')]
    return cols,edges
