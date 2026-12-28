"""Source of the Chinese and English definitions used by the workbook, evidence map and field cards."""
from sources import *
reg=a/'registry'
fields=['question','mechanism','control','test','iv','fixed','budget','metric','result','conclusion','limit']
cn=['科学问题','机制及新增自由度','对照组','实验组','自变量','控制变量','计算预算','评价指标','实验结果','支持的科学结论','证据局限']
en=['Scientific question','Mechanism and design freedom','Control','Test arm','Independent variable','Controlled variables','Computational budget','Metrics','Results','Supported inference','Limitations']
status={'A':['已有，可直接使用','Direct use'],'B':['已有，重新分类或统计','Reclassify or recompute'],'C':['已有，需重设对照','Redesign controls'],'D':['原有证据不足，需补充','Evidence initially missing'],'E':['仅历史记录','Archive only']}
role={'主文':'Main text','补充':'Supplement','边界':'Limits only','排除':'Exclude'}
extra={
'OPT-02':'oldMode','OPT-03':'oldPlane','OPT-04':'oldVertical','TOP-04':'alignTable alignPairs',
'NET-01':'fig1 portView portRules localFiles algoData coldCsv firstAssign algoSources repos auditLocal topic archiveZip branches oldPaths',
'HIS-01':'nativeGit nativeGitReport nativeGit16 nativeVersions','NET-02':'fig2 zAudit lead741 raw741','TOP-01':'fig3 quartetFile caseCheck witnesses proxyDist','TOP-02':'initialFix saChoose saScreen','TOP-03':'stackTrace',
'GEO-01':'fig4 noteGeom fig4routes traces4 witnesses caseCheck','GEO-02':'fig5 oldPair arcTable arcVerify arcBase cutRule cutExec cutProof cutGeometry cutValid cutCheck cutMeta cutTable cutPairs cutSnapshot layerExact','GEO-03':'arcTable arcBase cutRule cutTable cutPairs cutCheck','GEO-05':'vArchive','ROU-01':'gTrace fig5rev fig5steps algoText routeCode','ROU-02':'warmRead','ROU-03':'coldCmd coldGen coldCsv replayCode','ROU-05':'replayCode','ROU-06':'oldWarm frozenBound legacyPaths oldZeroDP fig5rev','ROU-07':'warmOld warmRead warmPrice',
'TURN-01':'controlA logA oldRouter turnCode fig5rev rbPlan rbMethod rbDiff rbResults','TURN-02':'oldTurns outputA inclined fig4routes witnesses',
'LIB-03':'libRepeat libRepeatCode','LIB-01':'fig5inputs fig5rev libAll libInputs libReview masterRead','LIB-02':'fullProof distProof masterCheck masterSolve masterFast smallCases smallPass','BND-01':'fig5rev','TRF-01':'xTrace cadOne cadTwo cadLinks transMap transValid','TRF-02':'transferFirst',
'OPT-01':'fig6 allHashes optHashCode v4','OPT-05':'fig6 oldAngles oldSolvers','VAL-01':'oldFull','OPT-09':'scalarRun meshRun scalarVerify',
'ANG-01':'fig7 angleArchive countSteps angleBins orig4 policySeeds localHistory','ANG-02':'repairFix repairValCode','ANG-05':'oldAuditCode','ROU-08':'algoText nativeCode','OBJ-01':'oldOptCode allPreOpt','OBJ-02':'selVar','OBJ-03':'selAlt',
'SYS-01':'fig8 sysArchive note8 v3doc account priceScope v4','SYS-02':'varCost sourceSel','SYS-03':'libCost','SYS-05':'historicSel libraryCode','SYS-06':'profiles22 note8','SYS-07':'robustSelect','VAL-02':'note8 receiverArchive'}
types={
'准入核查 / Admission':'NET-01 OPT-01 ANG-01',
'几何诊断 / Geometry':'NET-02 TOP-01 GEO-01 BND-03',
'策略对照 / Policy comparison':'TOP-02 TOP-03 GEO-05 ANG-05 ROU-08 ROU-09',
'开关消融 / Toggle ablation':'GEO-02 GEO-03 GEO-04 TURN-02',
'配对消融 / Matched ablation':'TOP-04 ROU-02 ROU-05 ROU-07 OBJ-02 OBJ-03',
'独立构造 / Construction':'ROU-03 TRF-02',
'敏感性 / Sensitivity':'ROU-04 OPT-09 SYS-06 SYS-07 VAL-02',
'阶段核算 / Stage accounting':'ROU-01 ROU-06 TURN-01 LIB-01 TRF-01',
'条件检验 / Conditional test':'ROU-10 TURN-03 ANG-02 XT-01 XT-02 XT-03',
'事后删项证明 / Post hoc removal proof':'LIB-03',
'数学证明 / Proof':'BND-01 BND-02 LIB-02',
'器件数值 / Device simulation':'OPT-02 OPT-03 OPT-04 OPT-05 OPT-06 OPT-07 OPT-08',
'配对复算 / Paired replay':'ANG-03 ANG-04 OBJ-01 SYS-01 SYS-04 SYS-08 VAL-01',
'事后最小改动证明 / Post hoc minimum-change proof':'SYS-09',
'有限库优化 / Selection':'SYS-02 SYS-03 SYS-05',
'历史排除 / Exclusion':'HIS-01 HIS-02 HIS-03'}
bytype={k:t for t,ids in types.items() for k in ids.split()}
def disposition(s,id):
 if id=='ROU-04':return ('三种子九次全通','All nine runs complete across three seeds')
 if id=='SYS-08':return ('29 板双口径复核完成','29 layouts, both receivers checked')
 if id=='SYS-09':return ('185 项排除，三路解已验收','185 exclusions and a verified three-route witness')
 if id=='LIB-03':return ('交集和两端证书已核','Intersection and both bounds verified')
 if id in ('GEO-02','GEO-03'):return ('截止几何已复核','Cutoff geometry verified')
 if id=='XT-03':return ('覆盖已核，绝对值缺证','Coverage checked, absolute values missing')
 if id=='ROU-01':return ('不作消融，另见 ROU-05/07','Replaced by ROU-05/07 for attribution')
 if id=='ANG-01':return ('原板隔离，另见 ANG-02/OBJ-02','Use repaired and matched tests separately')
 if id=='TOP-04':return ('四对完成，各两次全通','Four pairs, two completions per arm')
 if id=='ROU-02':return ('补测完成，均为部分布通','Tested, all partial')
 if id=='ANG-02':return ('原协议失败，另案完成','Initial failure, follow-up complete')
 if id=='OBJ-03':return ('2 可行，2 不可行','Two feasible, two infeasible')
 if id=='OPT-09':return ('原筛查未过，细化完成','Initial screen missed, refinement complete')
 if id=='TRF-02':return ('驱动修正，3 次通过','Driver fixed, three passes')
 if id=='TURN-01':return ('阶段已核，含检查点重放','Stage audit with checkpoint replay')
 return {'A':('原证据复核通过','Checked'),'B':('重分类与核算完成','Reclassified and checked'),'D':('补测及核验完成','Run and verified'),'E':('保留档案，排除','Retained, excluded')}[s]
def readdefs():
 codes={}
 for p in sorted(reg.glob('[0-9][0-9]_*.txt')):
  lines=[line.strip() for line in r(p).splitlines() if line.strip()]
  assert len(lines)%12==0,p
  for offset in range(0,len(lines),12):
   raw=lines[offset]
   assert raw.startswith('@'),raw
   id,zh,eng,short,label,s,place,fig,ks=raw[1:].split('|')
   assert id not in codes and id in bytype,id
   if id=='NET-02':ks+=' raw741'
   keys=list(dict.fromkeys((ks+' '+extra.get(id,'')).split()))
   for k in keys:assert k in source,k
   progress,progress_en=disposition(s,id)
   d=dict(id=id,zh=zh,en=eng,short=short,label=label,status=s,status_zh=status[s][0],status_en=status[s][1],role=place,placement=role[place],fig=fig,keys=keys,progress=progress,progress_en=progress_en,type=bytype[id])
   for i,k in enumerate(fields):
    words=lines[offset+1+i].split('|')
    assert len(words)==2 and all(t.strip() for t in words),(id,k,words)
    d[k],d[k+'_en']=words
   codes[id]=d
 assert set(codes)==set(bytype),(set(bytype)-set(codes))
 return {k:codes[k] for k in sorted(codes,key=lambda k:('NET TOP GEO ROU TURN LIB BND TRF OPT XT ANG OBJ SYS VAL HIS'.split().index(k.split('-')[0]),k))}
defs=readdefs()
def md_table(header,rows):
 clean=lambda s:str(s).replace('|','&#124;').replace('\n','<br>')
 return '\n'.join('| '+' | '.join(map(clean,u))+' |' for u in [header,['---']*len(header),*rows])+'\n'
def writecards():
 text=['# 实验定义与证据边界 / Experiment definitions and limits','', '按科学问题编号。字母记录重构前证据状态，完成情况单列。每个来源键可在上级目录的 [06 证据索引](../06_实验结果与证据索引.csv) 按实验编号和键定位到原文件与 SHA-256。图号为建议位置，S 指拟议补充模块。','', 'IDs identify scientific tests. The letter gives the initial evidence status. The disposition reports the work completed. Source keys map to files and hashes in the evidence index. Figure placements are proposed.','']
 for id,d in defs.items():
  text+=['## '+id+'　'+d['zh'],'', '**'+d['en']+'**','']
  rows=[['图内标签 / Figure label',d['short'],d['label']],['证据类型 / Evidence',*d['type'].split(' / ')],['分级 / Status',d['status']+' · '+d['status_zh'],d['status']+' · '+d['status_en']],['处置 / Disposition',d['progress'],d['progress_en']],['定位 / Placement',d['role']+' · '+d['fig'],d['placement']+' · '+d['fig']]]
  for i,k in enumerate(fields):rows.append([cn[i]+' / '+en[i],d[k],d[k+'_en']])
  text+=[md_table(['定义项 / Field','中文','English'],rows),'**原始数据与重算证据 / Sources and replay**　'+' · '.join('&#96;'+v+'&#96;' for v in d['keys']).replace('&#96;',chr(96)),'']
 (a/'实验定义明细_双语.md').write_text('\n'.join(text),encoding='utf8')
 dump(reg/'definitions.json',list(defs.values()))
if __name__=='__main__':
 writecards();print(len(defs),Counter(x['status'] for x in defs.values()),Counter(x['role'] for x in defs.values()))
 print('pending sources',[(k,ref(p))for k,p in source.items() if not p.is_file()])
def overview():
 heading=r(reg/'overview.md').replace('../../../../OpticalWaveguideRouter2D','../../../OpticalWaveguideRouter2D')
 counters=Counter(x['status'] for x in defs.values())
 heading+='\n共 '+str(len(defs))+' 条定义，分级为 '+'、'.join(z+' 类 '+str(counters[z])+' 条' for z in status)+'。一个定义可覆盖多臂和多个子图，条目数不等于独立试验数。\n\n'
 heading+=md_table(['ID','实验名称','Short label','证据类型','放置','状态','处置'],[[k,d['zh'],d['label'],d['type'].split(' / ')[0],d['role']+' '+d['fig'],d['status'],d['progress']] for k,d in defs.items()])
 (out/'01_全局实验体系.md').write_text(heading,encoding='utf-8')
if __name__=='__main__':overview()
