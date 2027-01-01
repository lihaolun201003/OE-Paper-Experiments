"""Hash-backed remapping after the local paper directory was reorganized."""
from inspect_sources import *
files=rows(HERE/'protected_before.csv')
byhash=collections.defaultdict(list)
for r in files:byhash[r['sha256']].append(r['path'])
out=[]
for r in rows(HERE/'evidence_check.csv'):
 if r['status']=='match':continue
 ref=r['reference'];prefix,_,name=ref.partition('/')
 opts=[ROOT/v for v in byhash[r['expected']]]
 if prefix in ('GH119','GH1217'):opts.append((R.parent if prefix=='GH1217' else ROOT/'tmp/oe_audit_1228/119')/name)
 found=next((p for p in opts if p.is_file() and digest(p)==r['expected']),None)
 out.append(dict(reference=ref,id=r['id'],sha256=r['expected'],verified=bool(found),actual_path=rel(found) if found else ''))
save('remapped_evidence.csv',out)
print('Resolved',sum(x['verified'] for x in out),'of',len(out),[r['reference'] for r in out if not r['verified']][:10])
for x in rows(HERE/'git_blob_checks.csv'):
 if x['repo']=='OE_Paper':
  for r in files:
   if r['path'].endswith('/curves.py'):
    b=(ROOT/r['path']).read_bytes().replace(b'\r\n',b'\n')
    if hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==x['blob']:
     print('OE code equivalent',r['path']);break

