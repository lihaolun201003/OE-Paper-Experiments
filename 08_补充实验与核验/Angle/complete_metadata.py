"""Add missing records for exactly the two rebuilt excursions. Geometry is required to remain identical."""
import sys,shutil,hashlib,json
from pathlib import Path
old,new=[Path(p).resolve() for p in sys.argv[1:]]
shutil.copytree(old,new,ignore=shutil.ignore_patterns('angle','xyz','angle.log','xyz.log','checks.json'))
def digest(d):return hashlib.sha256(json.dumps([x['parts'] for x in d['routes']],sort_keys=True,separators=(',',':')).encode()).hexdigest()
report={}
for n in ['G5','G6','G7']:
    path=new/n/'routes_l3d.json';d=json.loads(path.read_bytes());key=digest(d)
    for rs in d['routes']:
        if rs['route_id'] not in [986,995]:continue
        a,b,c=rs['parts'][2:5]
        rs['excursions']=[dict(up_part_index=3,middle_part_index=4,down_part_index=5,prefix_part_index=2,suffix_part_index=6,from_z=a['z_mm'],to_z=c['z_mm'],from_plane=a['layer_id'],to_plane=c['layer_id'],footprint_mm=b['footprint_mm'],middle_mm=c['length_mm'],contains_arc=True,kind='excursion')]
    path.write_text(json.dumps(d,separators=(',',':'),ensure_ascii=False,allow_nan=False),encoding='utf8')
    assert digest(json.loads(path.read_bytes()))==key
    report[n]=dict(geometry_before_after=key)
(new/'metadata_repair.json').write_text(json.dumps(dict(cmd=sys.argv,parts=report),indent=2))

