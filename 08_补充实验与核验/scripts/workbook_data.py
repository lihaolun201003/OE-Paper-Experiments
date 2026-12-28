"""Prepare typed source matrices for the Excel workbook. No Excel file is read or written here."""
from editorial import *
from unicodedata import east_asian_width
def n(x):
 if x is None or str(x).strip().lower() in ('','nan','na','none','null'):return None
 v=float(x)
 return int(v) if v==int(v) else v
def nums(d,columns):
 return [n(d.get(x)) for x in columns.split()]
def textflag(v):
 if str(v) in ('True','1'):return '是 / Yes'
 if str(v) in ('False','0'):return '否 / No'
 return None
def get(key):return c(source[key])
def order(fields):return lambda v:[v.get(k,'')for k in fields]
al=c(next(out.glob('03_*.csv')))
ev=c(next(out.glob('06_*.csv')))
paths={d['证据键']:d for d in ev if d['类型']in ('定义来源','词典补充')}
assert paths.keys()==source.keys(),(len(paths),source.keys()-paths.keys())
def rowdef(v,eng):
 keys=v['keys']
 return [v['id'],v['en' if eng else 'zh'],v['zh' if eng else 'en'],v['label' if eng else 'short'],v['short' if eng else 'label'],v['fig'],v['status'],v['progress_en' if eng else 'progress'],v['placement' if eng else 'role'],v['type'].split(' / ')[int(eng)],*[v[k+('_en' if eng else '')]for k in fields],'  '.join(keys),paths[keys[0]]['路径（前缀见 08 README）']]
book=dict(zh=[rowdef(v,0) for v in defs.values()],en=[rowdef(v,1) for v in defs.values()],panels=[order('slot zh en ids content sources'.split())(d)for d in panels],status=[[k,*v]for k,v in status.items()],figures=[[int(k),v['zh'],v['en'],v['question'],v['question_en'],v['placement']]for k,v in figures.items()])
book['aliases']=[order(['历史代号','上下文（同码须分辨）','Experiment ID','图内短标签（中）','Figure label (EN)','对应对象或实验臂','Arm or object','状态','处理结果','适用范围及纠偏','证据键'])(v)for v in al]
book['evidence']=[]
for key,d in sorted(paths.items(),key=lambda x:x[0].casefold()):
 assert d['路径（前缀见 08 README）']==ref(source[key])
 used='  '.join(dict.fromkeys(p['Experiment ID']for p in ev if p['证据键']==key))
 book['evidence'].append([key,used,source[key].name,d['路径（前缀见 08 README）'],d['版本核对'],d['文件 SHA-256'],n(d['字节数']),d['GitHub 仓库'],d['固定提交'],d['GitHub 原文件'],d['字段或定位提示']])
# Figures 7 and 8. Separate namespaces and a single receiver per row.
five=['V','Z8204','O0','O1','O2']
names=five+['G4','G5r','G6r','G7r','G5','G6','G7']
legends={v['历史代号']:v for v in al if v['历史代号']in names and not v['上下文（同码须分辨）'].startswith('21H')}
thresholds={(v['board'],v['scope']):n(v['count_ge'])for v in get('thresholds')if n(v['threshold_db'])==1}
book['boards']=[]
for scope in ('fund','guided'):
 for i,k in enumerate(names):
  v=next(z for z in get('modelBoards')if z['board']==k and z['scope']==scope)
  s=legends[k]
  assert layout_origin(k)==s['Experiment ID'],(k,s)
  rowscope=['主比较','角度对照','历史超限'][0 if i<5 else 1 if i<9 else 2]
  assert (i<9)==(n(v['over_450'])==0)
  book['boards'].append([k,s['对应对象或实验臂'] if i<5 else s['图内短标签（中）'],s['Figure label (EN)'],scope,rowscope,*nums(v,'same_height_events transitions mean_db median_db P95_db P99_db max_db worst_id'),thresholds[k,scope],*nums(v,'ge_1_4 ge_1_5 ge_2 below_45 mean_arm_mdb prop_db planar_db vertical_db spatial_db crossing_db length_mm max_step_um over_450 unpriced_routes unconverged unresolved'),s['Experiment ID']])
book['pairs']=[[v['before'],v['after'],v['scope'],*nums(v,'improved unchanged worse mean_delta_db median_delta_db delta_p95_db delta_p99_db delta_peak_db max_gain_db max_gain_id max_harm_db max_harm_id parts_changed full_hash_changed improved_gt_01 worse_gt_01 p05_delta_db p95_delta_db delta_prop_db delta_planar_db delta_vertical_db delta_spatial_db delta_crossing_db')]for v in get('pairSum')]
assert all(sum(row[3:6])==1024 for row in book['pairs'])
amounts={(n(v['route_id']),v['board']):n(v['total_db'])for v in get('repriced') if v['scope']=='fund'and v['board']in five}
assert len(amounts)==5120
book['channels']=[[i,*[amounts[i,k]for k in five]]for i in range(1,1025)]
sc={(v['profile'],v['board']):v for v in get('sensEx')}
book['sensitivity']=[]
for v in get('profiles22'):
 v0,v1,v2=[sc[v['profile'],k]for k in five[2:]]
 assert n(v0['peak_id'])==n(v['O0_limiting_channel']) and n(v2['peak_id'])==n(v['O2_limiting_channel'])
 assert abs(1000*n(v2['delta_peak_db_vs_O0'])-n(v['delta_max_mdB']))<1.e-4
 book['sensitivity'].append([n(v['position']),v['group'],v['tick_value'],v['model'],n(v['n_core']),*[n(u[metric])for metric in ('mean_db','peak_db','peak_id')for u in [v0,v1,v2]],v['profile']])
book['lib']=[]
for v in get('lib74'):
 if v['scope']!='fund':continue
 book['lib'].append([v['board'],v['objective'],*nums(v,'library lifts crossings mean_db P95_db P99_db peak_db worst_id ge_1_4 changed guarded_routes objective_lower objective_upper objective_scale'),v['verified_unit'],textflag(v['geometry_pass']),v['board_sha']])
book['optics']=[[v['family'],v['stage'],v['solver'],v['state'],v['process'],n(v['n']),v['source']]for v in get('optState')]

cmp=book['contrasts']=[]
def comparison(id,heights,seed,a1,a2,unit,before,after,meaning,key):
 assert id in defs and key in source
 cmp.append([id,heights,n(seed) if seed else None,a1,a2,unit,n(before),n(after),meaning,key])
for v in get('alignPairs'):
 for x,label in [('events','交叉 / Events'),('proxy','代理 / Score')]:
  comparison('TOP-04',20,v['seed'],'族内置乱','保留分配',label,v['shuffled_'+x],v['intact_'+x],f"共同布通 {v['n']} 路，代理分按分配计算",'alignPairs')
for v in get('arcPairs'):
 level=n(v['levels'])
 id='GEO-04' if level==21 else 'GEO-02' if v['group']=='primary' else 'GEO-03'
 what='名义候选额度，验收终板' if v['group']=='primary' else '名义限时，验收终板'
 for metric,unit in [('', '交叉 / Events'),('_length_mm','总长 / m')]:
  f=1 if not metric else 1000
  comparison(id,level,v['seed'],'原候选集','加短弯候选',unit,n(v['off'+metric])/f,n(v['on'+metric])/f,what,'arcPairs')
for v in get('cutPairs'):
 if v['seed']=='mean':continue
 for metric,unit in [('', '交叉 / Events'),('_m','总长 / m')]:
  comparison('GEO-02' if v['group']=='primary'else 'GEO-03',20,v['seed'],'原候选集','加短弯候选',unit,v['off'+metric],v['on'+metric],'D56 截止 24,000' if v['group']=='primary' else '截止 900 s','cutPairs')
for v in get('fpResult'):
 if v['arm']!='OneExcursion':continue
 other=next(z for z in get('fpResult')if z['arm']=='Multiple'and z['seed']==v['seed'])
 comparison('ROU-02',20,v['seed'],'升降最多 2 次','升降最多 12 次','布通 / Routes',v['routed'],other['routed'],'仅首次装入，分母 1,024，均未全通','fpResult')
levelRows={(n(v['levels']),n(v['seed'])):v for v in get('levelResults')}
for seed0 in (8854,1144,261):
 for levels0 in (18,16):
  left=levelRows[20,seed0];right=levelRows[levels0,seed0]
  for k,u,m in [('lifts','升降 / Count',1.),('travel_mm','垂向行程 / mm',1.),('length_mm','总长 / m',1e-3)]:
   comparison('ROU-04',levels0,seed0,'20 高度',str(levels0)+' 高度',u,n(left[k])*m,n(right[k])*m,('原始探索'if seed0==8854 else'配对补测')+'，保留接口，对称收窄，首次全通','levelResults')
for v in get('factor'):
 for k1,k2,note in [('Z1','ZG','固定投影，增加联合让路'),('XYZ1','XYZG','放开投影，增加联合让路'),('Z1','XYZ1','单线，增加投影选择'),('ZG','XYZG','允许让路，增加投影选择')]:
  comparison('ROU-05',20,v['replica'],k1,k2,'升降 / Count',n(v['baseline'])-n(v[k1]),n(v['baseline'])-n(v[k2]),'起点 '+v['seed']+'，'+note,'factor')
for v in get('warmEffects'):
 for k1,k2,note in [('ZF','ZU','固定投影，解冻回折'),('XYZF','XYZU','可变投影，解冻回折'),('ZF','XYZF','回折冻结，增加投影选择'),('ZU','XYZU','回折解冻，增加投影选择')]:
  comparison('ROU-07',20,v['seed'],k1,k2,'升降 / Count',v[k1],v[k2],'8,204 起点，'+note,'warmEffects')
for v in get('turnAll'):
 if v['arm']=='control':continue
 comparison('TURN-02',20,v['seed'],v['run']+' control',v['run']+' '+v['arm'],'升降 / Count',next(z['lifts']for z in get('turnAll')if z['arm']=='control'and z['run']==v['run']),v['lifts'],'目标停止臂，分开解释'if v['arm']=='target'else '同窗口，改变候选类型','turnAll')
book['pools']=[]
for v in sorted(get('libAll'),key=lambda t:(t['pool']!='result',t['reported_five']!='True',-int(t['boards']),t['pool'])):
 unique=v['pool']==v['domain_representative']
 book['pools'].append([v['pool'],'计入 / Include'if unique else '同发布库 / Duplicate',*nums(v,'boards options best_input lower selected relaxed witnesses output_length_mm shared_inputs shared_with_final unique_to_pool_vs_final final_not_in_this_pool'),textflag(v['reported_five']),v['domains_sha256'],v['proof_sha']])
 if unique:
  comparison('LIB-01',20,None,'同库最佳输入',v['pool'],'升降 / Count',v['best_input'],v['selected'],v['boards']+' 板 '+v['options']+' 个选项，库间共享来源','libAll')
ddrop=j(source['dropResult']);replay=j(source['repLib']);bound=j(source['local78'])
comparison('LIB-03',20,None,'保留该候选','删去 741 的一条走法','升降 / Count',ddrop['F_count'],ddrop['C_upper_from_witness'],'只禁一列，其他路线均可重选。事后检验','dropResult')
book['removal']=[]
for arm in ['F','C']:
 v=bound[arm];p=replay['arms'][arm];witness=ddrop['witnesses'][arm]
 book['removal'].append(['完整库 / Full'if arm=='F'else '删项库 / Removal',ddrop['F'if arm=='F'else'common'],ddrop['route741_options_before'if arm=='F'else'route741_options_after'],v['priced'],v['conflicts'],v['lower'],witness['lifts'],p['lifts'],p['lifts741'],textflag(p['verified'])])
# Complete inputs vs the reported representatives, plus the two feasible diagnostics.
pmap={(z['board'],z['scope']):z for z in get('sourceMeans')}
names8={'Input00':'原板最低次数与最低基模均值','Input01':'三次升降走法 · 741','Input12':'原板最低基模峰值','O0':'库内几何代表','O1':'固定次数最低均值','O2':'峰值优先，再优化均值','CountF':'仅最小化次数 · 完整库','CountC':'仅最小化次数 · 删项库'}
book['cohort']=[]
indexcost={z['route_hash']:z for z in get('libCost')}
for sc in ('fund','guided'):
 for key in ['Input00','Input12','O0','O1','O2','CountF','CountC']+[f'Input{i:02}'for i in range(24) if i not in (0,12)]:
  row=pmap[key,sc]
  book['cohort'].append([key,names8.get(key,'完整输入'),sc,*nums(row,'lifts mean_db P95_db P99_db max_db worst_id ge1_4 ge1_5 length_mm guarded_routes unconverged'),row['name'],'sourceMeans',row['sha256']])
 for key,title in [('Local05','只换 610 · 次数超出 1'),('Edit3_000','最少改线 · 610、614、615')]:
  z=next(t for t in get('compBoard')if t['arm']==key)
  assert z['geometry_pass']=='True'
  ss=[indexcost[hashlib.sha256(json.dumps(u,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()]for u in j(resolve(z['geometry']))['routes']]
  flags=[sum(int(u[k])>0 for u in ss)for k in ('guarded_blocks','unconverged')]
  fields0='mean_db P95_db P99_db max_db worst_id ge1_4 ge1_5'
  book['cohort'].append([key,title,sc,n(z['lifts']),*[n(z[sc+'_'+k])for k in fields0.split()],n(z['length_mm']),*flags,'SYS-09','compBoard',z['sha256']])
  pmap[key,sc]={**{k:z[sc+'_'+k]for k in fields0.split()},'lifts':z['lifts']}
for left,right,note in [('Input00','O0','最佳次数输入→发布几何'),('Input12','O2','原最低峰值→峰值优先，次数不同'),('O1','Local05','只改第 610 路，次数不同'),('O1','Edit3_000','同时约束次数与峰值，三路见证'),('O1','O2','固定次数，先优化峰值')]:
 for metric,unit in [('lifts','升降 / Count'),('mean_db','平均 / dB'),('max_db','峰值 / dB')]:
  comparison('SYS-08' if left.startswith('Input')else 'SYS-09',20,None,left,right,unit,pmap[left,'fund'][metric],pmap[right,'fund'][metric],note+'，基模','sourceMeans'if right in ['O0','O2']else 'compBoard')
sel={z['tag']:z for z in get('selRes')}
for v in get('selDelta'):
 for metric,unit in [('same_height_events','交叉 / Events'),('mean_db','平均 / dB'),('max_db','峰值 / dB')]:
  comparison('OBJ-03'if v['after'].endswith('_H')else 'OBJ-02',20,211,v['before'],v['after'],unit,sel[v['before']][metric],sel[v['after']][metric],v['options']+' 条可变线路，见运行与失败','selRes')
runs=book['runs']=[]
def run(id,h,arm,seed=None,den=1024,routed=None,events=None,lifts=None,flag=None,key='',path=None,remark='',proxy=None,failed=None):
 if not flag:flag='完整' if n(routed)==den else '部分' if n(routed)!=None else '缺几何'
 assert id in defs and key in source
 if path=='nan' or not path:path=None
 if path:assert resolve(path).is_file(),path
 runs.append([id,h,arm,n(seed),den,n(routed),n(events),n(lifts),flag,remark,key,path,n(proxy),failed])
for v in get('top'):
 h=int(v['height'][1:])
 run(topology_origin(h,v['case']),h,v['case'],v['seed'],routed=v['routed'],events=v['events'],lifts=v['transitions'],key='top',path=v['geometry'],remark=v['note'] or v['order'],proxy=v['proxy'],failed=v['failed_ids'])
for v in get('alignTable'):
 run('TOP-04',20,v['arm'],v['seed'],routed=v['routed'],events=v['events'],lifts=v['transitions'],key='alignTable',path=v['geometry'],remark='全板已布部分，共同子集见算法对照',proxy=v['proxy'],failed=v['failed_ids'])
for v in get('arcRun'):
 run('GEO-04'if v['levels']=='21' else 'GEO-02' if v['group']=='primary' else 'GEO-03',n(v['levels']),v['group']+' '+v['arm'],v['seed'],routed=v['routed'],events=v['events'],lifts=v['transitions'],key='arcRun',path=v['geometry'],remark='历史终板，D56 '+v['d56']+'，'+v['wall_s']+' s',failed=v['failed_ids'])
for key,id in [('fpResult','ROU-02'),('p0res','ROU-03'),('p1res','ROU-05'),('warmRes','ROU-07')]:
 for v in get(key):
  h=n(v.get('heights',20))
  path=v.get('geometry')or ref(source[key].parent/v['run']/'routes.json')
  note='起点 '+v['start_seed'] if key=='p1res' else '仅首轮，未布 '+v['missing'] if key=='fpResult' else '冷启动' if key=='p0res' else '8,204 起点'
  run(id if h==20 else 'ROU-04',h,v['run'],v.get('seed',v.get('search_seed')),routed=v['routed'],events=v['crossings'],lifts=v['lifts'],key=key,path=path,remark=note)
for v in get('turnAll'):
 run('TURN-02',20,v['run']+' '+v['arm'],v['seed'],routed=v['checked_channels'],events=v['events'],lifts=v['lifts'],key='turnAll',path=v['geometry'],remark='检查点重放' if v['rebuilt']=='True'else '保存的几何')
for v in get('levelResults'):
 if v['stage']!='matched_followup':continue
 run('ROU-04',n(v['levels']),v['run'],v['seed'],routed=v['routed'],events=v['events'],lifts=v['lifts'],key='levelResults',path=v['geometry'],remark='相同种子，另四次配对补齐')
for v in get('transCases'):
 new=v['stage'].startswith('H20')
 run('TRF-02'if new else 'TRF-01',2 if v['stage']=='E1'else 20,v['stage'],v['stage'].split('_s')[-1] if new else None,512,v['routed'],v['same_height_events'],v['transitions'],key='transCases',path=v['geometry'],remark='冷启动，驱动第二版'if new else '两接口'if v['stage']=='E1'else '独立双侧连接')
for v in get('transV1'):
 run('TRF-02',20,'初版驱动',v['seed'],512,flag='运行失败',key='transV1',remark='空锁定集，退出码 '+v['returncode'])
for v in get('selRes'):
 hard=v['arm']=='H'
 run('OBJ-03'if hard else 'OBJ-02',20,v['tag'],211,routed=v['routed'],events=v['same_height_events'],lifts=v['transitions'],flag='不可行'if v['feasible']=='False'else '完整',key='selRes',path=v['geometry'],remark=('45° 门槛，固定坏角 '+v['fixed_bad_angles'])if hard else '计数优先' if v['arm']=='N' else '损耗优先')
for label,arm,tag in [('整板见证','F','dropF'),('整板见证','C','dropC'),('独立 MILP','F','repF'),('独立 MILP','C','repC')]:
 vv=j(source[tag+'V'])
 run('LIB-03',20,label+(' · 完整'if arm=='F'else ' · 删项'),None,routed=vv['routed'],events=vv['crossings'],lifts=vv['lifts'],key=tag+'V',path=ref(source[tag]),remark='输入板只差 741 路'if tag.startswith('drop')else '均可重选，所得两板有 390 路不同')
for z in get('compBoard'):
 diag='第 610 路选项 '+z['variant610']+'，互斥 '+z['conflict_witnesses']+' 项' if z['geometry_pass']!='True'else '满足次数与峰值' if z['eligible']=='True' else '原板，未达最低峰值' if z['count_pass']=='True'else '达到峰值，次数超出 1'
 run('SYS-09',20,z['arm'],None,routed=1024,events=0 if z['geometry_pass']=='True'else None,lifts=z['lifts'],key='compBoard',path=z['geometry'],flag='完整'if z['geometry_pass']=='True'else '几何拒绝',remark=diag)
for k,matrix in book.items():
 assert len(set(len(x)for x in matrix))==1,k
 for i,x in enumerate(matrix):
  assert all(type(t)in (str,int,float,type(None))and not (type(t)in(int,float)and abs(t)>=1e15)for t in x),(k,i,x)
 print(k,len(matrix),len(matrix[0]))
dump(w/'book.json',book)

