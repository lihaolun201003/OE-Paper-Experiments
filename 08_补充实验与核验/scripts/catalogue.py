"""Compile the code dictionary and file/observation provenance, without modifying any source."""
from registry_data import *
from urllib.parse import quote
import zipfile,io,shutil
AUD=a/'audit'
BASES={'ROOT':root,'NEW':a,'GH119':R1,'GH1217':R3}
def resolve(v):
 b,tail=v.split('/',1)
 return BASES[b]/tail
label_zh={'Count baseline':'交叉计数参考','Local angle repair':'局部角度修复','Angle-aware joint search':'角度感知联合搜索','Fixed-profile count':'固定高度剖面计数优化','Variable-radius reference':'变半径参考','Legacy crossing-free':'继承投影零交叉','Library minimum':'库内最少升降','Minimum mean':'平均损耗最优','Peak first':'峰值优先'}
def short_arm(label,default):
 stem=label.rstrip('*')
 return label_zh.get(stem,default)+('*' if label.endswith('*')and stem in label_zh else '')
def topology_origin(height,name):
 if int(height)==21:return 'TOP-03'
 return 'TOP-01' if name=='C4' or name.startswith('E2_') else 'TOP-02'
def layout_origin(x):
 fixed={'G4':'ANG-03','G5':'ANG-01','G6':'ANG-01','G7':'ANG-01','G5r':'ANG-02','G6r':'ANG-03','G7r':'ANG-04','V':'GEO-05','Z8204':'ROU-06','O0':'LIB-02','O1':'SYS-02','O2':'SYS-03'}
 return fixed.get(x,'SYS-07' if x[0] in 'ER' else 'SYS-05')
def aliases():
 rows=[]
 for row in r(reg/'aliases.psv').splitlines():
  if not row.strip() or row.startswith('#'):continue
  old,context,id,armzh,armen,label,key,note=row.split('|')
  for name in old.split(','):rows.append([name.strip(),context,id,armzh,armen,label,key,note])
 for u in c(q/'library_74.csv'):
  name=u['board']
  if not re.fullmatch('[PHQ][0-9]{4}',name) or u['scope']!='fund':continue
  f=name[0]; cap=int(name[1:]); top={'H':'1.414457147','Q':'1.394420792'}.get(f)
  zh=f'升降上限 {cap} 下的最低均值' if not top else f'升降上限 {cap}、峰值上限 {top} dB 下的最低均值'
  eng=f'Minimum mean at a {cap}-transition cap'+(f' and {top} dB ceiling' if top else '')
  rows.append([name,'有限库约束前沿','SYS-05',zh,eng,'Mean at cap '+str(cap)+('' if not top else ' × peak'),'lib74' if not top else 'grid3',f"实际 {u['lifts']} 次，{float(u['mean_db']):.6f} dB"])
 res=[]
 for v,context,id,armzh,armen,label,key,note in rows:
  d=defs[id];assert key in source,(v,key)
  if context=='缺细档排除':
   o=next(u for u in rows if u[0]=='O'+v[-1])
   armzh='排除保护项后，'+o[3];armen=o[4]+' without guarded options';label=o[5]+' · screened'
  if v in ['ZF','ZU','XYZF','XYZU']:
   free=v.startswith('XY');unlock=v.endswith('U')
   armzh=('开放投影' if free else '固定投影')+('，允许回折换层' if unlock else '，冻结回折')
   armen=('Variable' if free else 'Fixed')+' projections with '+('released' if unlock else 'locked')+' returns'
   label=('Free XY' if free else 'Fixed XY')+' · '+('released' if unlock else 'locked')
  if v in ['ON','OFF']:
   armzh+=(' · 启用' if v=='ON' else ' · 禁用'); armen+=(' enabled' if v=='ON' else ' disabled');label+=' '+v.lower()
  res.append({'历史代号':v,'上下文（同码须分辨）':context,'Experiment ID':id,'实验中文正式名称':d['zh'],'Official experiment name':d['en'],'对应对象或实验臂':armzh,'Arm or object':armen,'图内短标签（中）':short_arm(label,armzh),'Figure label (EN)':label,'主图或补充':d['fig'],'状态':d['status'],'处理结果':d['progress'],'证据键':key,'原文件或结果表':ref(source[key]),'适用范围及纠偏':note})
 assert len(set((u['历史代号'],u['上下文（同码须分辨）'],u['Experiment ID'])for u in res))==len(res)
 return res
repo=c(source['repos'])
mapped={}
for t in repo:
 p=root/t['local_source']
 use=t['ref'].endswith('/main')
 if '512-import' in t['ref']:use=True
 if not use:continue
 mapped[p.resolve()]=t
 if t['repository'].startswith('11.9-'):mapped[R1.resolve()]=t
 if t['repository'].startswith('1217-') and t['ref'].endswith('/main'):mapped[R3.resolve()]=t
@lru_cache(None)
def tree(m):
 with gzip.open(AUD/m,'rt',encoding='utf-8-sig') as fp:return {d['path']:d['git_object']for d in csv.DictReader(fp,delimiter='\t')}
@lru_cache(None)
def facts(p):
 path=p.resolve()
 assert path.is_file(),str(path)
 label=ref(path)
 repo_name,sha_remote,url,match='','','','本地独立材料'
 z=path.read_bytes()
 h=hashlib.sha256(z).hexdigest()
 if label.startswith('NEW/audit/native_pinned/'):
  t=mapped[(root/'OpticalWaveguideRouterNative3D').resolve()]
  tail=label.split('native_pinned/',1)[1];repo_name=t['repository'];sha_remote=t['remote_sha'];url=t['url'].replace('/tree/','/blob/')+'/'+quote(tail,safe='/');match='Git 固定快照'
  assert hashlib.sha1(b'blob '+str(len(z)).encode()+b'\0'+z).hexdigest()==tree(t['manifest'])[tail]
 elif label.startswith('NEW/'):match='本轮保存'
 else:
  for folder,t in mapped.items():
   if not path.is_relative_to(folder):continue
   tail=path.relative_to(folder).as_posix()
   obj=tree(t['manifest']).get(tail)
   moved=False
   if not obj and t['repository']=='OE_Paper' and tail.startswith('00_当前论文/02_最新主图_新顺序/'):
    target=hashlib.sha1(b'blob '+str(len(z)).encode()+b'\0'+z).hexdigest()
    other=next((old for old,blob in tree(t['manifest']).items()if blob==target),None)
    if other:tail=other;obj=target;moved=True
   if obj:
    def gitsha(z):return hashlib.sha1(b'blob '+str(len(z)).encode()+b'\0'+z).hexdigest()
    test=gitsha(z)==obj or (b'\r\n' in z and gitsha(z.replace(b'\r\n',b'\n'))==obj)
    if test:
     repo_name=t['repository'];sha_remote=t['remote_sha'];url=t['url'].replace('/tree/','/blob/')+'/'+quote(tail,safe='/')
     match='新旧图号，字节一致' if moved else 'Git 字节一致' if gitsha(z)==obj else '仅换行符不同'
    else:match='本地同名版本，字节不同'
   else:match='仅本地路径'
   break
 locator=''
 ext=path.name.lower()
 if ext.endswith(('.csv','.csv.gz','.tsv.gz')):
  delimiter='\t' if '.tsv' in ext else ','
  line=(gzip.open(path,'rt',encoding='utf-8-sig',errors='replace') if ext.endswith('.gz') else path.open('rt',encoding='utf-8-sig',errors='replace'))
  with line: cols=next(csv.reader(line,delimiter=delimiter),[])
  locator='字段 / Columns　'+' · '.join(cols[:12])+(' …'if len(cols)>12 else '')
 elif ext.endswith(('.md','.txt','.log')):
  locator=next((l.strip().lstrip('# ').strip()[:165]for l in z[:4000].decode('utf-8-sig',errors='replace').splitlines() if l.strip()),'')
 elif ext.endswith('.json') and len(z)<2000000:
  try:
   raw=json.loads(z)
   if type(raw)==dict:locator='键 / Keys　'+' · '.join(list(raw)[:10])
   elif type(raw)==list:locator=str(len(raw))+' records'
  except Exception:pass
 if locator[:1] in ['-','=','+','@']:locator='原文　'+locator
 return {'路径（前缀见 08 README）':label,'文件 SHA-256':h,'字节数':len(z),'版本核对':match,'GitHub 仓库':repo_name,'固定提交':sha_remote,'GitHub 原文件':url,'字段或定位提示':locator}
def provenance(codes):
 rows=[]; links=defaultdict(list)
 def put(id,key,p,category='定义来源',case='',what=None,check='',slot='',digest=''):
  d=defs[id];info=facts(p.resolve())
  if digest and digest!='nan' and len(digest)==64 and info['文件 SHA-256']!=digest:
   raise ValueError((id,key,ref(p),digest,info['文件 SHA-256']))
  if check and check.startswith(('ROOT/','NEW/','GH119/','GH1217/')):
   val=facts(resolve(check).resolve())
   proof=val['文件 SHA-256']
  else:proof=''
  row={'Experiment ID':id,'正式短标签':d['short'],'Short label':d['label'],'图号':d['fig'],'状态':d['status'],'证据键':key,'类型':category,'样本或条件':case,'结果或记录':what if what is not None else d['result'],'来源表及行号（含表头）':slot,**info,'核验记录':check,'核验记录 SHA-256':proof,'结论边界':d['limit']}
  rows.append(row)
 for u in codes:links[u['Experiment ID']].append(u['证据键'])
 for id,d in defs.items():
  for k in dict.fromkeys(d['keys']+links[id]):
   put(id,k,source[k],'定义来源' if k in d['keys'] else '词典补充')
 def board_id(x):
  # Use each layout's originating definition. Cross-board comparisons have their own summary keys.
  return layout_origin(x)
 spec=[
 ('sourceMeans',lambda t:'SYS-08','board name scope','routed events lifts mean_db P95_db P99_db max_db worst_id guarded_routes unconverged','geometry'),
 ('compBoard',lambda t:'SYS-09','arm variant610','lifts geometry_pass count_pass peak_pass eligible changed_ids conflict_witnesses fund_mean_db fund_max_db','geometry'),
 ('levelResults',lambda t:'ROU-04','run stage','seed levels used passed routed missing events lifts travel_mm length_mm max_step_um priced delta_lifts','geometry'),
 ('libAll',lambda t:'LIB-01','pool','boards options best_input lower upper selected savings witnesses domain_representative','geometry'),
 ('libInputs',lambda t:'LIB-01','pool source_index','lifts verified','geometry'),
 ('nativeVersions',lambda t:'HIS-01','run case is_superseded','n declared passed failed no_path status','source'),
 ('alignTable',lambda t:'TOP-04','seed arm','permutation_seed changes proxy routed failed_ids events common_n common_events eligible violations identical_to_archived','geometry'),
 ('top',lambda t:topology_origin(t['height'][1:],t['case']),'height case','proxy routed failed_ids events pairs max_delta_z_um whole_board_eligible','geometry'),
 ('arcRun',lambda t:'GEO-04' if t['levels']=='21' else 'GEO-02'if t['group']=='primary' else 'GEO-03','levels group arm seed','d56 spatial wall_s verified routed events length_mm','geometry'),
 ('cutTable',lambda t:'GEO-02' if t['group']=='primary' else 'GEO-03','group arm seed','cap used first_over commits terminal_commits events pairs length_mm entry','geometry'),
 ('turnAll',lambda t:'TURN-02','run seed arm','rebuilt candidates biarc through lifts length_mm events','geometry'),
 ('double',lambda t:'ROU-05' if t['branch']=='P1' else 'ROU-03' if t['levels']=='20' else 'ROU-04','branch run levels','routed same_height_events transitions length_mm validation_pass','geometry'),
 ('fpResult',lambda t:'ROU-02','run','calls routed missing crossings lifts length_mm geometry_valid','geometry'),
 ('warmRes',lambda t:'ROU-07','run','calls routed crossings lifts gain length_mm passed','geometry'),
 ('rbResults',lambda t:'TURN-01','run checkpoint','seed step routed crossings lifts max_step valid length_mm log_equal terminal_geometry_equal','geometry'),
 ('transCases',lambda t:'TRF-02' if t['stage'].startswith('H20')else 'TRF-01','stage','routed same_height_events transitions max_step_um length_mm native_checks','geometry'),
 ('selRes',lambda t:'OBJ-03' if t['arm']=='H'else 'OBJ-02','tag','feasible screened enabled same_height_events mean_db max_db below45 admissible reason','geometry'),
 ('modelBoards',lambda t:board_id(t['board']),'board scope','routed same_height_events transitions over_450 mean_db P95_db P99_db max_db max_step_um','geometry'),
 ('scalarCheck',lambda t:'OPT-09','tag tier','R_mm h_um L_mm dx_um ds_um fund_db guided_db','raw'),
 ('meshData',lambda t:'OPT-09','tag tier','R_mm h_um L_mm dx_um ds_um fund_db guided_db','raw'),
 ('nativeRecount',lambda t:'ROU-08','stack group arm','routed events length_mm original_count archived_validation','geometry'),
 ('policySeeds',lambda t:'ANG-05','policy stage arm seed','cycles moves accepted reported_bad reported_events scope','source'),
 ('histReroute',lambda t:'ROU-01','height group arm seed','start events pairs length_mm d56_candidate_evals wall_seconds','source'),
 ('objRows',lambda t:'OBJ-01','stage start mode seed run','eligible_v3 archived_events same_height_events over_450 unpriced_routes old_model_mean_db mean_db max_db','geometry'),
 ('lib74',lambda t:board_id(t['board']),'board scope objective','lifts crossings length_mm mean_db peak_db guarded_routes geometry_pass board_sha','table')]
 for key,which,title,names,col in spec:
  p=source[key]
  for i,t in enumerate(c(p),2):
   id=which(t); name=' · '.join(t[k]for k in title.split() if t[k] and t[k]!='nan')
   text=' · '.join(k+'='+t[k] for k in names.split() if t[k] and t[k]!='nan')
   v=t.get(col,'')
   if v in ['','nan']:v=''
   slot=ref(p)+' #'+str(i)
   if key=='libAll':put(id,f'{key}.{i}.proof',resolve(t['proof']),'整数证明',name,text,t['log'],slot,t['proof_sha'])
   if key=='cutTable':put(id,f'{key}.{i}.log',resolve(t['log']),'原始事务日志',name,text,'',slot,t['log_sha256'])
   if key=='alignTable':
    put(id,f'{key}.{i}.input',resolve(t['plan']),'配对输入',name,text,'',slot)
    put(id,f'{key}.{i}.assignment',resolve(t['assignment']),'高度分配',name,text,t['validation'],slot)
   if key=='top':
    put(id,f'{key}.{i}.assignment',resolve(t['assignment']),'高度分配',name,text,t['validation'],slot,t['assignment_hash'])
   check=t.get('validation','')
   if v:
    where=resolve(v)
    if not check:
     companions=['warmcheck.json'] if key=='warmRes' else ['validation.json','checks.json','xyz/validation.json','engineering/validation.json']
     if key=='transCases' and id=='TRF-01':check=ref(a/'Transfer'/(t['stage']+'_validation.json'))
     else:check=next((ref(where.parent/u) for u in companions if (where.parent/u).is_file()),'')
    kind={'geometry':'路径几何','source':'运行记录','raw':'光场数据'}[col]
    digest=t.get('sha256',t.get('geometry_sha256',''))
   else:where=p;kind='选路账本' if col=='table' else '未出图形';digest=''
   if key=='lib74':check=ref(source['fullReplay'])
   put(id,f'{key}.{i}',where,kind,name,text,check,slot,digest)
 rows=sorted(rows,key=lambda u:list(defs).index(u['Experiment ID']))
 return rows
def compile_files():
 codes=aliases();print('aliases',len(codes))
 evidence=provenance(codes);print('sources',len(evidence),Counter(v['版本核对'] for v in evidence))
 p3=table(out/'03_历史代号与正式名称映射.csv',codes)
 p6=table(out/'06_实验结果与证据索引.csv',evidence)
 return codes,evidence
if __name__=='__main__':compile_files()

