"""Create an auditable, topic-based index of project sources and examine paths removed or renamed since earlier Git commits. Never check out a repository."""
from oe_data import *
import zipfile,shutil
audit=a/'audit'
categories={
 'topology':r'拓扑|退火|冲突图|分层|non.?c4|assignment|topolog|anneal|manual_group',
 'projection':r'多圆弧|短.?S.?弯|multi.?arc|circular|bend.radius|曲率|变半径|组合圆弧|d56',
 'joint':r'让路|联合.*重布|动态规划|局部高度|三维重布|xyz.?joint|native.?3d|hybrid',
 'zero':r'zero.?cross|零交叉|零同层|升降次数|through.?ramp|inclined|skew|biarc|斜弯',
 'proof':r'理论下界|证书|最优性|milp|certificate|clique|bound|对偶|证明',
 'loss':r'损耗|衰减|loss|插损|throughput|insertion|sensitivity|传播|mode.?mismatch',
 'optics':r'仿真|rsoft|beamprop|fullwave|femsim|fdtd|bpm|mesh|导模|网格|收敛',
 'coupling':r'串扰|耦合|crosstalk|xtalk|proximity|coupling|干涉',
 'control':r'消融|对照|失败|验证|验收|ablation|benchmark|validation|experiment|comparison|失败|fail|negative',
 'transfer':r'512|迁移|CAD|通道数|scaling|层数|2.?5d|2d.?rout|1024|四边'}
cats={k:re.compile(v,re.I) for k,v in categories.items()}
def topics(s):return '|'.join(k for k,rx in cats.items() if rx.search(s))
def readmd(p):
 source=ref(p)
 try:txt=r(p)
 except OSError as err:return dict(source=source,exception=str(err))
 section=next((v.strip('# \t') for v in txt.splitlines() if v.startswith('#') and len(v)<180),p.stem)
 return dict(source=source,sha256=sha(p),bytes=p.stat().st_size,heading=section[:175],topics=topics(source+'\n'+txt),n_tables=txt.count('\n|---')+txt.count('\n| ---'),anchors='|'.join(k for k in ['1778','1618','8204','2177','1283','20H','21H','114337','94'+ '27','47.68','35.92','R15','512','loss','FullWAVE','BeamPROP','MILP'] if k in txt))
def local():
 files=r(w/'files').splitlines()
 stats=defaultdict(Counter);zips=[];candidates=[];notes=[]
 for name in files:
  top=name.split('/')[0];ext=name.lower().rsplit('.',1)[-1]
  stats[top]['files']+=1
  if ext in ['md','txt','pdf','docx','xlsx','json','csv','zip','cpp','py','log','npz','gz','ind','mon','fld']:
   stats[top][ext]+=1
  if ext in ['md','csv','pdf','xlsx','docx','cpp','npz','zip','gz','pptx'] or (ext in ['json','py','txt'] and re.search('final|valid|summary|comparison|report|stats|audit|certif|plan|proof|angle|benchmark|result|assign.*nc|evidence|log.txt|topolog|route.*3d|sensitivity',name.rsplit('/',1)[-1],re.I)):
   relevant=topics(name)
   if relevant:candidates.append(dict(path=name,topics=relevant))
  if ext=='md' and not any(x in name.lower() for x in ['site-packages','/vendor/','/node_modules/','/dist-info/','/zcache/']):
   notes.append(readmd(P(name)))
  if ext=='zip' and any(k in name.lower() for k in ('exp','route','rsoft','3d','1024','512','光','仿真')):
   try:
    with zipfile.ZipFile(name) as z:
     items=z.namelist()
     zips.append(dict(path=name,n=len(items),unpacked_bytes=sum(v.file_size for v in z.infolist()),reports=sum(i.endswith('.md') for i in items),counters=sum(i.endswith('.csv') for i in items),geometries=sum('routes' in i.rsplit('/',1)[-1] and i.endswith('.json') for i in items)))
   except Exception as err:zips.append(dict(path=name,exception=str(err)))
 for p0 in [R1,R3]:
  for p in p0.rglob('*.md'):notes.append(readmd(p))
 print('local files',len(files),'reports',len(notes),'unique text',len(set(x.get('sha256') for x in notes)),flush=True)
 table(audit/'local_counts.csv',[dict(directory=k,**v) for k,v in stats.items()])
 table(audit/'topic_candidates.csv.gz',candidates)
 table(audit/'report_index.csv.gz',notes)
 table(audit/'zip_catalogue.csv',zips)
def gitread(path,*args):
 return subprocess.check_output(['git','--no-lazy-fetch','-C',str(path),'-c','core.quotepath=false',*args])
def branches():
 d=c(audit/'repositories.csv')
 allrows=[];oldnames=[];score=[];seen=set()
 for rec in d:
  repo=rec['repository'];rev=rec['remote_sha'];branch=rec['ref']
  base=P(rec['local_source'])
  with gzip.open(audit/rec['manifest'],'rt',encoding='utf-8-sig') as fil:
   mapping={r0['path']:r0['git_object'] for r0 in csv.DictReader(fil,delimiter='\t')}
  hist=gitread(base,'log','--format=','--name-only','--full-history',rev).decode('utf8','replace').splitlines()
  dropped=sorted(set(hist)-set(mapping)-{''})
  for v in dropped:oldnames.append(dict(repo=repo,ref=branch,path=v,topics=topics(v)))
  stats=Counter();unique=0
  for v,h in mapping.items():
   if (repo,h) not in seen:unique+=1;seen.add((repo,h))
   for cat in topics(v).split('|'):
    if cat:stats[cat]+=1
  score.append(dict(repo=repo,ref=branch,commit=rev,commits=rec['commits'],files=len(mapping),distinct_in_history=len(set(hist)-{''}),not_at_tip=len(dropped),unique_objects_new=unique,**stats))
  if branch!='refs/heads/main':
   for path,h in mapping.items():
    if not path.lower().endswith('.md'):continue
    if any(x['blob']==h for x in allrows):continue
    try:s=gitread(base,'cat-file','blob',h).decode('utf-8-sig','replace')
    except subprocess.CalledProcessError:s=''
    allrows.append(dict(repo=repo,ref=branch,path=path,blob=h,read=bool(s),title=next((v.strip('# ') for v in s.splitlines() if v.startswith('#')),'')[:180],topics=topics(path+'\n'+s)))
 print('removed or renamed paths',len(oldnames),'branch reports',len(allrows),flush=True)
 table(audit/'branch_coverage.csv',score)
 table(audit/'branch_reports.csv.gz',allrows)
 table(audit/'historical_paths.csv.gz',oldnames)
if __name__=='__main__':
 run_log('archive_search')
 for p in list(w.glob('*.remote'))+[w/'scan.py',w/'snapshot.py',w/'pre.sha']:
  shutil.copyfile(p,audit/p.name)
 local();branches()
