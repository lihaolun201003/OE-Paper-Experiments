"""Pin the earlier Native3D report even when the local working tree is more recent."""
from oe_data import *
tree=a/'audit'/'native_pinned';name='OpticalWaveguideRouterNative3D'
repo=next(t for t in c(a/'audit'/'repositories.csv') if t['repository']==name and t['ref'].endswith('/main'))
paths=['README.md','docs/reports/native3d_v02_multichannel_baseline_report.md','artifacts/v020/metrics/crosswall_16_channels_metrics.json']
for p in paths:
 z=subprocess.check_output(['git','-C',repo['local_source'],'show',repo['remote_sha']+':'+p])
 dest=tree/p;dest.parent.mkdir(parents=True,exist_ok=True)
 if dest.exists():assert dest.read_bytes()==z
 else:dest.write_bytes(z)
pre=P(name)/'artifacts/v100/continuation';checks=[]
for p in sorted(pre.glob('v100*/metrics/*_validation*.json')):
 d=j(p);v=d['counts']
 checks.append(dict(run=p.parent.parent.name,case=d['case_id'],is_superseded='superseded' in p.name,
  n=v['n_nets'],declared=v['declared_committed'],passed=v['n_pass'],failed=v['n_fail'],no_path=v['n_no_path'],status=d['status'],
  source=ref(p),sha256=sha(p)))
table('native_versions.csv',checks)
print([(d['run'][:5],d['case'],d['passed'],d['n']) for d in checks])
if (w/'files').is_file() and not (a/'audit'/'local_files.txt.gz').exists():
 with gzip.open(a/'audit'/'local_files.txt.gz','wb') as f:f.write((w/'files').read_bytes())

