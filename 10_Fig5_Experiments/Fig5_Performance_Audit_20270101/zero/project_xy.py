"""Build one label-independent projection per net from the traditional bank only."""
from study import *
import layers
import numpy as np
import math

def points(ps):
    coords=[ps[0]['p0']]
    for p in ps:
        if p['kind']=='arc':
            cx,cy=p['center']
            for k in range(1,33):
                a=p['start_angle']+p['sweep']*k/32
                coords.append((cx+p['radius']*math.cos(a),cy+p['radius']*math.sin(a)))
        else:coords.append(p['p1'])
    return np.round(np.asarray(coords),8)

def build():
    import shapely as sh
    t=time.perf_counter()
    root=ensure(RESULTS/'shared')
    if not (root/'T'/'catalog.json').exists():catalogue.generate(root/'T',flags('T'))
    reader=catalogue.Reader(root/'T',flags('T'))
    templates=[];forms=[]
    for i,r in enumerate(reader.rr):
        opts=json.loads(reader.raw[i])
        k=0
        if r['relation']=='same':
            # For projection only, model a nested U by monotonically increasing depth
            # across the first 9 mm of the 48 mm arm range. Choose a legal T template.
            target=.25+math.sqrt(.45*(60-.45))+9*math.dist(*netlist.ports(r))/150
            def err(j):
                p=opts[j][1][0]
                return abs(math.dist(p['p0'],p['p1'])-target)
            k=min(range(len(opts)),key=err)
        fam,ps=opts[k]
        require(fam==0,'unexpected geometry')
        templates.append(dict(route_id=i+1,projection_key=k,relation=r['relation']))
        forms.append(sh.LineString(points(ps)))
    table(root/'templates.csv',templates)
    L=np.array(forms,dtype=object)
    tree=sh.STRtree(L)
    A=np.zeros((len(L),len(L)),np.int16)
    # Count intersection components. Collinear overlaps score one proxy contact.
    for j in range(0,len(L),48):
        a,b=tree.query(L[j:j+48]);a+=j;ok=a<b;a,b=a[ok],b[ok]
        W=sh.get_num_geometries(sh.intersection(L[a],L[b]))
        A[a,b]=W;A[b,a]=W
    require(np.all(A>=0) and np.array_equal(A.T,A) and np.max(A)<30,'matrix')
    np.save(root/'projection.npy',A)
    meta=dict(shapely=sh.__version__,matrix_sha256=sha(root/'projection.npy'),catalog_sha256=reader.meta['sha256'],elapsed_s=time.perf_counter()-t,edges=int((A>0).sum()//2),weights=int(A.sum()//2),peak=int(A.max()),arcs_chords=32)
    write(root/'projection.json',meta)
    print(meta)
if __name__=='__main__':build()

