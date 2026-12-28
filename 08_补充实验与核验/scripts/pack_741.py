"""Freeze just the two historical domains and their original proof readers. Never modify source data."""
from oe_data import *
import zipfile
folder=a/'Library'
data=folder/'inputs.zip'
proto=j(folder/'protocol.json')
sources=set()
def include(x):
    assert P(x).resolve().is_relative_to(root)
    sources.add(x.resolve().relative_to(root))
for k in ['master/wide','result']:
    h=OPT/k
    for x in ['proof.json','validation.json','routes_ramp.json']:include(h/x)
    for s in j(h/'proof.json')['inputs']:
        d=h/s['directory']
        include(d/s['file'])
        include(d/'validation.json')
for k in ['master/check.py','master/solve.py']:include(OPT/k)
for k in ['ten_ideas_1024/ramp/ramp.py','elegant_3d_1024/spatial/audit.py','elegant_3d_1024/spatial/skew.py','zero_crossing_1024/certify.py','zero_crossing_1024/paths.py','zero_crossing_1024/result/routes_l3d.json']:
    include(P('experiments')/k)
for label,h in proto['inputs'].items():
    assert P(label[5:])in sources and sha(P(label[5:]))==h
manifest=[]
with zipfile.ZipFile(data,'x',zipfile.ZIP_DEFLATED,compresslevel=6)as z:
    for x in sorted(sources):
        z.write(x,x.as_posix())
        manifest.append(dict(file=x.as_posix(),sha256=sha(x),size=x.stat().st_size))
table(folder/'files.csv',manifest)
dump(folder/'archive.json',dict(input=sha(data),manifest=sha(folder/'files.csv'),script=sha(P(__file__)),command=[sys.executable,'-B',*sys.argv],cwd=str(root)))
print('Files',len(sources),'archive bytes',data.stat().st_size)

