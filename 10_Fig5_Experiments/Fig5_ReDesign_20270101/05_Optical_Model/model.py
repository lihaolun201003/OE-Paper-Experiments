"""Fixed v3 device pricing. Unknown blocks stay unpriced. No settings are trained on routes."""
from wg import *
import itertools, math, bisect, collections
from functools import lru_cache

@lru_cache(None)
def db():
    cfg=read(INP/'physics.json')
    require([cfg[a] for a in ('wavelength_nm','core_um','n_core','n_clad','propagation_db_cm','receiver')]==[1310,[7,7],1.5065,1.5,.05,'fund'],'optical scope')
    devices={v['id']:v for v in rows(MODEL/'devices.csv.gz')}
    plane={tuple(tuple(s) for s in json.loads(v['sequence_mm'])):k for k,v in devices.items() if v['kind']=='planar_block'}
    nodes=sorted((float(r['angle_deg']),float(r['through_db'])) for r in rows(MODEL/'crossing_nodes.csv') if r['scope']=='fund')
    require(len(nodes)==75 and nodes[0][0]==5 and nodes[-1][0]==90 and len(plane)==13414 and len(devices)==13597,'optical library')
    return devices,plane,nodes
@lru_cache(None)
def local():return read(MODEL/'registered_local.json')
def crossing(a):
    knots=db()[2]
    require(5-1.e-7<=a<=90+1.e-7,('outside domain',a))
    a=max(5.,min(a,90.))
    i=min(max(1,bisect.bisect_left(knots,(a,))),len(knots)-1)
    (x,y),(s,t)=knots[i-1:i+1]
    return y+(a-x)/(s-x)*(t-y)
def blocks(prims):
    for arc,batch in itertools.groupby(prims,key=lambda p:p['kind']=='arc'):
        if not arc:continue
        out=[]
        for p in batch:
            l=abs(p['sweep'])*p['radius'];k=math.copysign(1/p['radius'],p['sweep'])
            if out and abs(out[-1][1]-k)<1e-13:out[-1][0]+=l
            else:out.append([l,k])
        sign=math.copysign(1.,out[0][1])
        yield tuple((round(l,9),round(k*sign,12)) for l,k in out)
def planar_cost(ps):
    d,angles,_=db()
    return math.fsum(float(d[angles[k]]['fund_db']) for k in blocks(ps))
def spatial_id(x):
    """Accept exact archived JSON, or a verified orientation-preserving rigid placement of an isolated element."""
    d=db()[0];h=key(x);name=h[:20]
    if name in d and d[name]['geometry_sha256']==h:
        return name,'digest',0.,0.
    name=x.get('device_id','')
    if name not in local():return None,'unsupported',None,None
    template=local()[name]
    if x['kind']!=template['kind'] or len(x['pieces'])!=len(template['pieces']):return None,'wrong structure',None,None
    import numpy as np
    from scipy.spatial.transform import Rotation
    def unit(a):return a/np.linalg.norm(a)
    seq=[];err=0
    for i,(a,b) in enumerate(zip(x['pieces'],template['pieces'])):
        if a['kind']!=b['kind']:return None,'wrong type',None,None
        p,q=(np.array(a[k])for k in ('start','end'))
        if 'center' in a:
            r=a['radius_mm'];u=unit(p-np.array(a['center']))
            axis=unit(np.cross(u,q-np.array(a['center'])))
            t=unit(np.cross(axis,u))
            rot=Rotation.from_rotvec(axis*a['sweep_rad']);l=r*a['sweep_rad'];cur=-u/r
            err=max(err,abs(a['sweep_rad']-b['sweep_rad']),abs(r-b['radius_mm']))
        else:t=unit(q-p);l=math.dist(q,p);rot=None;cur=np.zeros(3)
        if not i:
            X=unit(np.cross([0.,0.,1.],t));Y=np.cross(t,X)
            origin=p;basis=np.column_stack((t,X,[0.,0.,1.]))
        for k in ['start','end']+(['center'] if 'center' in a else []):
            err=max(err,math.dist(origin+basis@np.asarray(b[k]),a[k]))
        seq.append([1000*l,cur@X/1000,cur@Y/1000])
        if rot is not None:X,Y=rot.apply(X),rot.apply(Y)
    ds,dx,dy=np.max(np.abs(np.array(seq)-np.array(template['sequence'])),axis=0)
    if not(err<1e-8 and ds<1e-6 and max(dx,dy)<1e-12):return None,'frame mismatch',ds,max(dx,dy)
    return name,'rigid_frame',float(ds),float(max(dx,dy))
def terms(r):
    d,angles,_=db();items=[];missing=[];nframe=0;ds=dk=0.
    for j,x in enumerate(r['parts']):
        kind=x['kind']
        if kind=='flat':
            for a in blocks(x['primitives']):
                token=angles.get(a)
                if token:items.append(('planar',token))
                else:missing.append(('planar',str(a)))
        elif kind=='transition':
            h=abs(x['z1']-x['z0'])*1000
            token='V'+str(round(h))
            if abs(h-round(h))<1e-5 and abs(x['radius_mm']-15.)<=1e-8 and h<=450+1e-5 and token in d:items.append(('vertical',token))
            else:missing.append(('vertical',token))
        else:
            token,mode,a,b=spatial_id(x)
            if token:
                items.append(('spatial',token))
                if mode=='rigid_frame':nframe+=1;ds=max(a,ds);dk=max(b,dk)
            else:missing.append(('spatial',mode+':'+str(j)))
    return items,missing,nframe,ds,dk
def evaluate(r,length,charges=()):
    d=db()[0];items,missing,n,ds,dk=terms(r)
    lost=set(k for k,v in missing)
    rec=dict(propagation_db=length*.005,crossing_db=math.fsum(charges),rigid_devices=n,frame_length_error_um=ds,frame_k_error_per_um=dk)
    for code in ('planar','vertical','spatial'):
        subset=[d[t] for k,t in items if k==code]
        if any(not a['fund_db'] for a in subset):
            lost.add(code);missing.append((code,'no price'))
        rec[code+'_db']=None if code in lost else math.fsum(float(a['fund_db']) for a in subset)
    rec['unpriced']='|'.join(str(t) for t in missing)
    rec['devices']='|'.join(t for k,t in items)
    rec['guarded']=sum('guarded' in d[t]['tier'] for k,t in items)
    rec['unconverged']=sum(d[t]['fund_status']=='unconverged' for k,t in items)
    rec['unresolved_optical']=sum(d[t]['fund_status']=='unresolved' for k,t in items)
    rec['loss_db']=None if lost else math.fsum(rec[k+'_db'] for k in ('propagation','planar','vertical','spatial','crossing'))
    for k in ['lo','hi','same_M','same_F','s28w','h28w']:
        vals=[d[t].get('fund_'+k+'_db')for code,t in items]
        rec[k+'_db']=None if lost or not all(vals) else math.fsum([rec['propagation_db'],rec['crossing_db'],*map(float,vals)])
    return rec

