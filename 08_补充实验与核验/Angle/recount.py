"""Geometric repair of overheight fanouts, allowing new event counts. No loss model loaded."""
import sys,json,hashlib,csv,shutil,math,copy,gzip,itertools,time,datetime,zipfile
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[4]
tool=Path(sys.argv[1]).resolve()
if not tool.exists():
    with zipfile.ZipFile(here.parent/'Topology/frozen_backend.zip') as z:z.extractall(tool)
sys.path.insert(0,str(tool))
from four_side_1024.fanout1024.coldstart20 import bootstrap as B
B.assert_20_height_profile('geometry')
from four_side_1024.fanout1024.xyzrouter.g5 import model as m
from four_side_1024.fanout1024.native3d import common as NC
dest=Path(sys.argv[2]).resolve()
dest.mkdir(parents=True,exist_ok=False)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def wr(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2,default=str),encoding='utf8')
def save_table(p,rows):
    with p.open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def add(p,d,v):return [x+t*v for x,t in zip(p,d)]
def ramp(p,d,a,b,role):
    th=math.acos(1-abs(b-a)/30);w=30*math.sin(th)
    return dict(kind='transition',start=p,direction=d,z0=a,z1=b,dz_mm=b-a,radius_mm=15.,footprint_mm=w,theta_rad=th,end=add(p,d,w),length_mm=30*th,tag=role)
def flat(p,q,h):
    return dict(kind='flat',layer_id=NC.plane_of_z(h),z_mm=h,length_mm=math.dist(p,q),tag='body',primitives=[dict(kind='line',p0=p,p1=q,layer=0)])
def replace(r,delta,ell):
    route=copy.deepcopy(r)
    lead,first,body,last,end=route['parts']
    assert first['z0']==last['z1']==.525 and first['z1']==last['z0']==body['z_mm']==-.175
    A,B=.525,-.175;H=round(A-delta/1000,6)
    p=first['start'];d=first['direction'];u=ramp(p,d,A,H,'fanout')
    f=flat(u['end'],add(u['end'],d,ell),H);v=ramp(f['primitives'][0]['p1'],d,H,B,'mid')
    q=last['end'];d2=last['direction'];total=u['footprint_mm']+ell+v['footprint_mm']
    y=ramp(add(q,d2,-total),d2,B,H,'mid');z=flat(y['end'],add(y['end'],d2,ell),H)
    x=ramp(z['primitives'][0]['p1'],d2,H,A,'fanout')
    assert math.dist(x['end'],q)<1e-8
    ps=body['primitives'];assert ps[0]['kind']==ps[-1]['kind']=='line'
    ps[0]['p0']=v['end'];ps[-1]['p1']=y['start']
    body['length_mm']=NC.chain_length(ps)
    route['parts']=[lead,u,f,v,body,y,z,x,end]
    route=NC.rebuild_route_metadata(route,interface_z=A)
    assert max(abs(t['z1']-t['z0']) for t in route['parts'] if t['kind']=='transition')<=.45000001
    assert route['target_z_mm']==r['target_z_mm'] and abs(route['xy_length_mm']-r['xy_length_mm'])<1e-6
    return route
def sig(v):return sorted((i['route_b'],*[round(float(i[k]),6) for k in ['z','x','y','angle_deg']]) for i in v['crossings'])
folders={'G4':'COLD_START_20_HEIGHT_1024/10_best_valid','G5':'G5_ANGLE45_NATIVE3D_20H_1024/03_best_partial','G6':'G6_ANGLE45_MULTIARC_SA_20H_1024/03_best_feasible','G7':'G7_FIXED_LAYER_MULTIARC_CROSSING_OPT_1024/03_best_valid'}
source=root/'OE_Paper/Revision_03/03_Supplementary/Supporting_Data'
snap=root/'work/1130-report-materials/experiments'
world={};boards={};history=[];picks=[];meta=dict(time=datetime.datetime.now(datetime.timezone.utc).isoformat(),cmd=sys.argv,code=sha(Path(__file__)),definition=sha(here/'protocol_recount.json'),source={},seed=None)
for n,loc in folders.items():
    f=source/(n+'.json.gz');t=snap/loc
    d=json.loads(gzip.open(f,'rb').read())
    assert d['routes']==json.loads((t/'routes_l3d.json').read_bytes())['routes']
    meta['source'][n]=dict(gzip=sha(f),routes=sha(t/'routes_l3d.json'),parent=str(t))
    boards[n]=d
    if n!='G4':world[n]=m.World(d['routes'],min_angle_deg=5 if n=='G5' else 45)
    for file in ['assignment_1024.csv','layer_planes.json','physical_layer_stack.json','process_rules.json']:
        (dest/n).mkdir(exist_ok=True);shutil.copyfile(t/file,dest/n/file)
    if n=='G4':shutil.copyfile(t/'routes_l3d.json',dest/n/'routes_l3d.json')
wr(dest/'run.json',meta)
for rid in [986,995]:
    initial={n:sig(t.route_issues(rid,window_check=True)) for n,t in world.items()}
    choices={}
    for delta,ell in itertools.product([350,300,400,250,450],[.25,.50,1.,2.,4.,6.]+[k/4 for k in range(3,49) if k not in {4,8,16,24}]):
        success=[]
        for n,t in world.items():
            cand=replace(t.routes[rid],delta,ell);v=t.route_issues(rid,cand,window_check=True)
            same=sig(v)==initial[n]
            history.append(dict(board=n,route_id=rid,dz1_um=delta,dz2_um=700-delta,plateau_mm=ell,issues=len(v['issues']),same_events=same,count=len(v['crossings']),first_issue=str(v['issues'][:1])))
            if not v['issues']:
                success.append(n);choices.setdefault(n,(delta,ell,cand))
        save_table(dest/'attempts.csv',history)
        if len(success)==3:
            choices={n:(delta,ell,replace(t.routes[rid],delta,ell)) for n,t in world.items()};break
    if len(choices)<3:raise ValueError(f'no common legal repair and incomplete individual repairs, {rid}')
    for n,(delta,ell,cand) in choices.items():
        org=world[n].routes[rid]
        picks.append(dict(board=n,route_id=rid,dz1_um=delta,dz2_um=700-delta,plateau_mm=ell,old_length_mm=org['length_mm'],new_length_mm=cand['length_mm'],original_events=len(initial[n])))
        world[n].set_route(rid,cand)
save_table(dest/'selected.csv',picks)
for n,t in world.items():
    old=boards[n];d={k:v for k,v in old.items() if k in ['schema','topology','c4_binding','manual_geometry','process_mode','layer_model','route_count','routed','failed','layer_stack','process','native_3d','crossing_definition']}
    d.update(experiment='Matched 450 um '+n,parent_experiment=n,algorithm='Constrained geometric repair, see protocol.json',routes=[t.routes[i['route_id']] for i in old['routes']])
    assert [i['route_id'] for i,k in zip(old['routes'],d['routes']) if i!=k]==[986,995]
    (dest/n/'routes_l3d.json').write_text(json.dumps(d,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8')
print(picks)

