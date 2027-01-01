from wg import *
import continuous as g
import numpy as np
import shapely
# Extracted verbatim from 09 04_Optimization/fresh.py.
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


