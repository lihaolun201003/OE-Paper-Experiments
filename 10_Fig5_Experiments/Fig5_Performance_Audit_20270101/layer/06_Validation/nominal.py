"""Post-lock supplementary re-export of a registered through-turn with exact end planes.
The controller never changes search settings or numerical acceptance thresholds.
"""
from wg import *
import catalogue,verify,model,math,continuous
OriginalReader=catalogue.Reader

def snap(r,changes=None):
    for j,part in enumerate(r['parts']):
        if part['kind']!='through_ramp':continue
        code,mode,*_=model.spatial_id(part)
        if mode!='rigid_frame':continue
        entry=r['parts'][j-1]['z_mm'];target=r['parts'][j+1]['z_mm']
        record=model.local()[code]
        require(abs((target-entry)*20-record['dz'])<1e-11,'device layer identity')
        last=part['pieces'][-1];pt=last['end'];c=last['center'];R=last['radius_mm']
        require(last['kind']=='vertical_arc' and R==15. and abs(target-pt[2])<continuous.GUARD and math.dist(pt[:2],c[:2])<continuous.GUARD,'end cap stress')
        if pt[2]==target and pt[:2]==c[:2]:continue
        # An R15 terminal vertical arc has a horizontal tangent and its
        # centre lies exactly on the normal through its final point.
        end=[pt[0],pt[1],target];center=end[:2]+[target+math.copysign(R,c[2]-pt[2])]
        old_id=key(part);ds=math.dist(pt,end);dc=math.dist(c,center)
        require(max(ds,dc)<continuous.GUARD,'excessive endpoint drift')
        last.update(end=end,center=center)
        check,how,length_err,k_err=model.spatial_id(part)
        require(check==code and how==mode,'not registered after restoration')
        if changes is not None:changes.append(dict(route_id=r['route_id'],part=j,device_id=code,old_z_mm=pt[2],prescribed_z_mm=target,endpoint_change_mm=ds,center_change_mm=dc,frame_error_um=length_err,frame_error_per_um=k_err,old_digest=old_id,new_digest=key(part)))
    return r

class NominalReader(OriginalReader):
    def routes(self,moves):return [snap(r) for r in super().routes(moves)]
def reexport(source,dest,flags=None,allow=False):
    dest=ensure(dest);v=read(source/'validation.json')
    changes=[];rs=read(source/'routes.json')['routes']
    board(dest/'routes.json',[snap(r,changes) for r in rs])
    table(dest/'changes.csv',changes)
    after=verify.check_file(dest/'routes.json',dest,allow,flags)
    original=rows(source/'channels.csv');updated=rows(dest/'channels.csv')
    price_diff=[];length_diff=[]
    for a,b in zip(original,updated,strict=True):
        require(all(a[k]==b[k] for k in ['route_id','devices','transitions','short_s','inclined','through','crossing_incidence']),'changed structure')
        if a['loss_db'] and b['loss_db']:price_diff.append(abs(float(a['loss_db'])-float(b['loss_db'])))
        length_diff.append(abs(float(a['length_mm'])-float(b['length_mm'])))
    q=dict(source=rel(source),source_sha256=v['geometry_sha256'],source_passed=v['passed'],source_unresolved=v['unresolved'],updates=len(changes),maximum_change_mm=max([0.]+[max(x['endpoint_change_mm'],x['center_change_mm'])for x in changes]),largest_price_difference_db=max(price_diff,default=None),largest_length_difference_mm=max(length_diff),sha256=after['geometry_sha256'],passed=after['passed'],unresolved=after['unresolved'],violations=after['violations'])
    write(dest/'comparison.json',q);return q
