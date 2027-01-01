"""Check the distributed archive in an isolated workspace without input links."""
from wg import *
import zipfile, subprocess
test = """
from replay import *
from intervene import intervene
from analyze import evaluate
inputs()
run((11,'E5_S'))
p=OUT/'11/E5_S'
d,ch,l=evaluate('E5_S',11,p,p/'routes.json',p.parent/'E5/labels.in')
assert d['crossings']==5620 and len(ch)==1024
a=intervene((11,'E5_S'))
assert a['passed'] and a['after_crossings']==4334
for arm in ['B3','C1']:
    p=PRE/'11'/arm
    d,ch,l=evaluate(arm,11,p,p/'routes.json',p.parent/'sa/labels.in')
    assert d['passed'] and len(ch)==1024
"""
path=BASE/'portable_replay.zip'
with tempfile.TemporaryDirectory(prefix='check_',dir=BASE) as tmp:
    root=Path(tmp).resolve()
    require(root.parent==BASE and root.name.startswith('check_'),'temporary workspace')
    with zipfile.ZipFile(path) as z:
        require(all((root/f).resolve().is_relative_to(root) for f in z.namelist()),'entry escaped workspace')
        z.extractall(root)
    target=root/'audit/swap'
    subprocess.run([sys.executable,'-B','-c',test],cwd=target,check=True)
    evidence={'archive_sha256':sha(path),'trial':'E5_S','order_seed':11,'prior_reference_validation':['B3','C1'],'computed_utc':timestamp()}
    for case in ['results','u_diagnostic']:
        p=Path(case)/'11/E5_S'
        require(sha(BASE/p/'routes.json')==sha(target/p/'routes.json'),'nonrepeatable geometry')
        val=read(target/p/'validation.json')
        require(val['passed'] and val['routed']==1024,'verification')
        evidence[case]=dict(routed=val['routed'],crossings=val['crossings'],geometry_sha256=val['geometry_sha256'],matched=True)
    write(BASE/'archive_check.json',evidence)
    print(evidence)
