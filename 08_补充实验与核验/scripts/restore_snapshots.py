"""Verify or restore the pinned evidence. Standard library, no Git checkout, no network writes."""
import argparse, csv, hashlib, sys, subprocess, shutil, zipfile
from pathlib import Path, PurePosixPath
A=Path(__file__).resolve().parents[1]
O=A.parent
ROOT=O.parents[2]
W=ROOT/'tmp/oe_audit_1228'
ARCH=A/'audit/quoted_paths.zip'
META={'GH119':('11.9-second-report-all-work','119',['experiments','g4_xyz_joint_1024','README.md','docs']),
      'GH1217':('1217-report-materials','1217',['experiments','REAL512_TOPOLOGY_MIGRATION_20H_R15','README.md'])}
def records(p):
    with p.open('r',encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def citations():
    out={}
    for v in records(next(O.glob('06_*.csv'))):
        for field,digest in [('路径（前缀见 08 README）','文件 SHA-256'),('核验记录','核验记录 SHA-256')]:
            p=v[field]
            if p.partition('/')[0] in META:
                if out.setdefault(p,v[digest])!=v[digest]:raise RuntimeError('inconsistent digest '+p)
    return out
def local(label):
    key,rel=label.split('/',1)
    return W/META[key][1]/rel
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1<<20),b''):h.update(block)
    return h.hexdigest()
def unpack(z,base):
    base=base.resolve()
    if base.exists() and any(base.iterdir()):raise FileExistsError('Choose a new empty directory: '+str(base))
    base.mkdir(exist_ok=True,parents=True)
    for m in z.infolist():
        rel=PurePosixPath(m.filename)
        target=(base/rel).resolve()
        if rel.is_absolute() or '..' in rel.parts or not target.is_relative_to(base) or '\\' in m.filename or ':' in m.filename or (m.external_attr>>16)&0o170000==0o120000:raise ValueError(m.filename)
        if m.is_dir():target.mkdir(exist_ok=True,parents=True);continue
        target.parent.mkdir(exist_ok=True,parents=True)
        with z.open(m) as f,target.open('xb') as g:shutil.copyfileobj(f,g)
def pack(paths):
    for label,expected in paths.items():
        if digest(local(label))!=expected:raise ValueError(label)
    with zipfile.ZipFile(ARCH,'x',zipfile.ZIP_DEFLATED,compresslevel=6)as z:
        for label in sorted(paths):z.write(local(label),label)
def check(paths,destination=None):
    with zipfile.ZipFile(ARCH) as z:
        if set(z.namelist())!=paths.keys() or len(z.namelist())!=len(paths):raise ValueError('archive inventory')
        for k,expected in paths.items():
            if hashlib.sha256(z.read(k)).hexdigest()!=expected:raise ValueError(k)
        if destination:unpack(z,destination)
    print('Quoted files verified:',len(paths),'including original validation records.')
def restore(paths):
    repos={v['repository']:v for v in records(A/'audit/repositories.csv')if v['ref']=='refs/heads/main'}
    W.mkdir(parents=True,exist_ok=True)
    for key,(name,folder,subset) in META.items():
        repo=repos[name]
        sha=repo['remote_sha']
        dst=W/folder
        ref=ROOT/Path(repo['local_source'].replace('\\','/'))
        zpath=W/(folder+'.zip')
        if not dst.is_dir() or not any(dst.iterdir()):
            if not zpath.is_file():
                git=['git','-C',str(ref)]
                subprocess.run(git+['cat-file','-e',sha+'^{commit}'],check=True)
                temp=W/(folder+'_restore_in_progress.zip')
                if temp.exists():raise FileExistsError(temp)
                subprocess.run(git+['archive','--format=zip','-0','--output',str(temp),sha,'--',*subset],check=True)
                temp.rename(zpath)
            with zipfile.ZipFile(zpath)as z:
                if z.comment.decode()!=sha:raise ValueError('archive / commit mismatch')
                unpack(z,dst)
        for label,expected in paths.items():
            if label.startswith(key+'/')and digest(local(label))!=expected:raise ValueError('Check existing snapshot at '+str(dst)+', no overwriting: '+label)
        print(key,sha,'cited paths OK:',dst)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group()
    g.add_argument('--pack',action='store_true',help='Create quoted_paths.zip only if absent, using materialized snapshots')
    g.add_argument('--extract',type=Path,help='Extract the small citation package into a new destination')
    g.add_argument('--restore',action='store_true',help='Restore the source subsets used for research into tmp/oe_audit_1228')
    g.add_argument('--backend',type=Path,help='Expand frozen backend into an empty folder')
    args=p.parse_args()
    paths=citations()
    if args.pack:pack(paths)
    check(paths,args.extract)
    if args.restore:restore(paths)
    if args.backend:
        with zipfile.ZipFile(A/'Topology/frozen_backend.zip')as z:unpack(z,args.backend)
        print('Backend:',args.backend)

