"""Independent audit of exported curves. Does not load the C++ search, its moves, its collision index or any reference layout."""
import sys,csv,math,json,hashlib,itertools
from pathlib import Path
HERE=Path(__file__).resolve().parents[1]/'P0'
sys.path.insert(0,str(HERE/'code/optimize_1024/master'))
from solve import g,expand,profile
def ref(t):
    def p(tag):
        side=t[tag+'_side'];number=int(t[tag+'_connector'][1:])
        channel=int(t[tag+'_channel'])
        level,slot=divmod(channel-1,16)
        assert level+1==int(t[tag+'_row']) and slot+1==int(t[tag+'_column'])
        x=75.+(number-8.5)*9.+(slot-7.5)/4
        edge={'N':[x,150.],'S':[x,0.],'E':[150.,x],'W':[0.,x]}[side]
        core=[a+(.001 if a==0 else -.001 if a==150 else 0.) for a in edge]
        return t[tag+'_connector']+':%d:%d'%(level+1,slot+1),edge,core,.025+level/2
    s,p0,p1,z=p('source');d,q1,q0,y=p('target')
    def lead(u,v,h):return dict(kind='flat',z_mm=h,primitives=[dict(kind='line',p0=u,p1=v)])
    return dict(route_id=int(t['route_id']),source_side=t['source_side'],target_side=t['target_side'],start_z_mm=z,end_z_mm=y,plane='z'+t['source_row'],source_row=int(t['source_row']),target_row=int(t['target_row']),relation=t['relation'],source_endpoint=s,target_endpoint=d,manual_group='',parts=[lead(p0,p1,z),lead(q0,q1,y)])
def check(path,out,h=20,partial=False):
    csvpath=HERE/'input/connectivity_1024.csv'
    expected=json.loads((HERE/'protocol.json').read_text(encoding='utf8'))['sha256']
    assert hashlib.sha256(csvpath.read_bytes()).hexdigest()==expected
    src={int(x['route_id']):ref(x) for x in csv.DictReader(csvpath.open(encoding='utf-8-sig'))}
    # The main table defines all 11 physical identity fields. Also check the historical U-group metadata against its frozen source.
    import gzip
    wd=Path(__file__).resolve().parent
    original=gzip.open(wd/'original.json.gz').read()
    assert hashlib.sha256(original).hexdigest()==json.loads((wd/'protocol.json').read_bytes())['sha256']
    init=json.loads(original)['routes'];assert len(init)==1024
    for v in init:
        rid=v['route_id']
        assert all(src[rid][k]==v[k] for k in g.IDENTITY if k!='manual_group')
        assert bool(v['manual_group'])==(src[rid]['relation']=='same')
        src[rid]['manual_group']=v['manual_group']
    rs=json.loads(path.read_bytes())['routes']
    used={r['route_id'] for r in rs}
    assert len(used)==len(rs) and used<=set(src) and (partial or used==set(src))
    levels={(k*50-325)/1000 for k in range((20-h)//2,20-(20-h)//2)}
    spans=[];rows=[];seen=set()
    for r in rs:
        rid=r['route_id'];group=list(expand(r))
        stats=profile(r,group,src[rid])
        flats=[x['z_mm'] for x in r['parts'] if x['kind']=='flat']
        assert set(flats)<=levels and len(flats)==stats['lifts']+1
        seen.update(flats)
        stats['max_height_change_um']=round(max([abs(a-b)*1000 for a,b in zip(flats,flats[1:])]+[0]),6)
        rows.append(stats);spans.extend(group)
    with (out/'channel_metrics.csv').open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=list(rows[0]));wr.writeheader();wr.writerows(rows)
    c=g.clearance(spans)
    v=dict(passed=bool(c['pass_'] and len(rs)==1024),complete=len(rs)==1024,routed=len(rs),missing=len(src)-len(rs),missing_ids=sorted(set(src)-used),matched_port_poses=2*len(rs),allowed_levels=h,used_levels_um=sorted(round(x*1000) for x in seen),crossings=0 if c['pass_'] else None,violations=c['violations'],unresolved=c['unresolved'],min_3d_radius_mm=min(x.arc.radius for x in spans if x.arc.center),flat_routes=sum(x['lifts']==0 for x in rows),max_lifts=max(x['lifts'] for x in rows),**{k:sum(x[k] for x in rows) for k in ['length_mm','lifts','total_abs_dz_mm','turnbacks']},**{k:max(x[k] for x in rows) for k in ['max_height_change_um','max_position_error_mm','max_unit_tangent_error']},clearance=c,source_sha256=expected,geometry_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (out/'validation.json').write_text(json.dumps(v,indent=2),encoding='utf8')
    assert c['pass_'] and v['min_3d_radius_mm']>=15-1e-7 and v['max_height_change_um']<=450+1e-6
    return v
if __name__=='__main__':
    path=Path(sys.argv[1]);print(json.dumps(check(path,path.parent,int(sys.argv[2]),path.name=='partial.json')))

