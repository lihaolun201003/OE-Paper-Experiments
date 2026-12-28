from pathlib import Path
import os,subprocess,json,collections,csv,sys,hashlib,zipfile,gzip
w=Path(__file__).resolve().parent
p=Path.cwd()
audit=p/'OE_Paper/00_当前论文/03_实验体系重构/08_补充实验与核验/audit'
audit.mkdir(parents=True,exist_ok=True)
repos={'AutoRouter-decompiled':'work/autorouter-upload-20261019','OpticalWaveguideRouterNative3D':'OpticalWaveguideRouterNative3D','11.9-second-report-all-work':'work/11.9-second-report-all-work','1130-report-materials':'work/1130-report-materials','1217-report-materials':'1217-report-materials','OE_Paper':'OE_Paper'}
def run(*a): return subprocess.check_output(list(a)).decode('utf8','replace')
rows=[]
for name,loc in repos.items():
 raw=(w/(name+'.remote')).read_text('utf8').splitlines()
 for line in raw[2:]:
  sha,ref=line.split()
  if ref.endswith('^{}'):continue
  def git(*a): return run('git','-C',loc,'-c','core.quotepath=false',*a)
  if subprocess.run(['git','--no-lazy-fetch','-C',loc,'cat-file','-e',sha+'^{commit}'],capture_output=True).returncode:
   alt='work/1217-real-engineering-512' if '512' in ref else str(w/(name+'.git'))
   if alt.endswith('.git') and not Path(alt).exists():
    subprocess.run(['git','clone','--bare','--filter=blob:none','https://github.com/lihaolun201003/'+name+'.git',alt],timeout=300,check=True)
   old=loc;loc=alt
  else: old=loc
  tip=git('rev-parse','HEAD').strip()
  log=git('log',sha,'--format=%H%x09%cs%x09%s')
  slug=name+'_'+ref.split('/')[-1]
  (audit/(slug+'.log')).write_text(log,'utf8')
  tree=git('ls-tree','-r',sha)
  with gzip.open(audit/(slug+'.tsv.gz'),'wt',encoding='utf-8-sig') as f:
   f.write('mode\ttype\tgit_object\tpath\n')
   for i in tree.splitlines():
    attrs,path=i.split('\t',1);f.write('\t'.join(attrs.split())+'\t'+path+'\n')
  rows.append([name,ref,sha,tip,len(log.splitlines()),len(tree.splitlines()),os.path.relpath(loc),f'https://github.com/lihaolun201003/{name}/tree/{sha}',slug+'.tsv.gz'])
  print(rows[-1][:6],flush=True)
  if name in ('11.9-second-report-all-work','1217-report-materials') and ref=='refs/heads/main':
   dest=w/('119' if '11.9' in name else '1217')
   if not dest.exists() or dest.name=="1217":
    target=w/(dest.name+'.zip')
    subprocess.check_call(['git','-C',loc,'archive','--format=zip','-0','--output',str(target),sha,'--',*(['experiments','g4_xyz_joint_1024','README.md','docs'] if dest.name=='119' else ['experiments','REAL512_TOPOLOGY_MIGRATION_20H_R15','README.md'])])
    with zipfile.ZipFile(target) as z: z.extractall("\\\\?\\"+str(dest))
  loc=old
with open(audit/'repositories.csv','w',encoding='utf-8-sig',newline='') as f:
 wr=csv.writer(f);wr.writerow(['repository','ref','remote_sha','local_head','commits','files','local_source','url','manifest']);wr.writerows(rows)


