// Rebuild the bilingual audit workbook. Run this file next to book.json in a private working copy.
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {Workbook,SpreadsheetFile,FileBlob} from '@oai/artifact-tool';
const dir=path.dirname(fileURLToPath(import.meta.url));
const data=JSON.parse(await fs.readFile(path.join(dir,'book.json'),'utf8'));
const dest=path.join(process.argv[2],'02_实验映射总表.xlsx');
const previews=path.join(dir,'renders');
await fs.mkdir(previews,{recursive:true});
const navy='#173654',teal='#00695F',ink='#203D52',pale='#E8F4F2',mist='#F0F5F9',gray='#46627B',white='#FFFFFF',fontName='Helvetica Neue';
const INT='#,##0',ID='0',DB='0.000000',MM='#,##0.000',PCT='+0.00%;-0.00%;0.00%',SIGNED='+0.000000;-0.000000;0.000000',DIFF='+0.000;-0.000;0.000';
const home='实验总览',card='双语阅读卡',zh='中文定义',en='Definitions',panel='图版对应',guide='数据索引',contr='算法对照',run='运行与失败',bd='系统布局',pairs='通道配对',sen='参数敏感性',ch='逐路预测',pool='候选库核对',lib='库内解与证书',cohort='输入与光学选路',opt='光学记录',alias='历史代号',ev='证据来源';
const names=[home,card,zh,en,panel,guide,contr,run,bd,pairs,sen,ch,pool,lib,cohort,opt,alias,ev];
const pos=k=>names.indexOf(k)+1, col=n=>n>26?col(Math.floor((n-1)/26))+String.fromCharCode(65+(n-1)%26):String.fromCharCode(64+n);
const letters=(s)=>s.split(' '), codes=data.zh.map(x=>x[0]), region=(s,c,last)=>s.getRange(c+'6:'+c+last);
const end=5+codes.length;
const sourceHash={zh:'ChineseDefinitions',en:'EnglishDefinitions',panels:'FigurePanels',contrasts:'MatchedContrasts',runs:'RoutingRuns',boards:'BoardSummaries',pairs:'MatchedChannels',sensitivity:'ModelProfiles',channels:'ChannelPredictions',pools:'CandidateDomains',lib:'CertifiedSelections',cohort:'SourcePricing',optics:'OpticalRecords',aliases:'HistoricAliases',evidence:'EvidenceKeys'};
const f=(size=10,color=ink,bold=false)=>({name:fontName,size,color,bold});
const val=(s,cell,v)=>s.getRange(cell).values=[[v]], formula=(s,cell,v)=>s.getRange(cell).formulas=[[v]];
const bold=(s,addr,color=ink,size=10)=>s.getRange(addr).format.font=f(size,color,true);
const fill=(s,addr,color)=>s.getRange(addr).format.fill=color;
const height=(s,i,h)=>s.getRange('B'+i).format.rowHeightPx=h;
const cf=(rng,expr,color,bg)=>rng.conditionalFormats.addCustom(expr,{fill:bg,font:{bold:true,color}});
const underline=(s,addr)=>s.getRange(addr).format.borders={bottom:{style:'thin',color:navy}};
const x=(s,r)=>{val(s,'A'+r,'x');s.getRange('A'+r).format={font:f(8,'#A9B9C7'),horizontalAlignment:'center',verticalAlignment:'center'}};
const rule=(s,r,stop)=>{underline(s,'B'+r+':'+stop+r);x(s,r)};
function title(s,msg,widths,freeze=0) {
 s.showGridLines=false;
 const last=col(widths.length+1);
 s.getRange('A1:A5').format.columnWidth=2;
 widths.forEach((px,i)=>s.getRange(col(i+2)+'1').format.columnWidthPx=px);
 height(s,1,12);height(s,2,34);height(s,3,24);height(s,4,10);
 val(s,'B2',msg);val(s,'B3',s.name);
 s.getRange('B2:'+last+'3').format={font:f(10,gray),horizontalAlignment:'left',verticalAlignment:'center',wrapText:false};
 bold(s,'B2',navy,14);bold(s,'B3',teal,10);rule(s,2,last);
 if(freeze){s.freezePanes.freezeColumns(freeze);s.freezePanes.freezeRows(5)}
 if(s.name===home || s.name===card)s.tabColor=navy;
 if(s.name===guide)s.tabColor=teal;
}
function header(s,addr,label,h=55,color=navy){
 const rr=s.getRange(addr);
 if(label)rr.values=[label];
 rr.format={fill:color,font:f(10,white,true),wrapText:true,horizontalAlignment:'center',verticalAlignment:'center',rowHeightPx:h};
 rr.format.borders={insideVertical:{style:'thin',color:white}};
}
function styleBody(rg,base=ink,wrap=true){
 rg.format={font:f(10,base),wrapText:wrap,verticalAlignment:'center',horizontalAlignment:'left'};
}
function num(s,address,fmt){
 const r=s.getRange(address);
 r.setNumberFormat(fmt);r.format.horizontalAlignment='right';r.format.wrapText=false;
}
function styles(s,tags,last){
 for(const [fmt,cols]of tags)for(const l of letters(cols))num(s,l+'6:'+l+last,fmt);
}
function status(s,c,last){
 const r=region(s,c,last);
 for(const [code,color,shade] of [['A','#135B40','#E0F4EB'],['B','#1E4B79','#E3EFFA'],['C','#9B3916','#FFE8D8'],['D','#835000','#FFF0C9'],['E','#4D5D6C','#E5EBF0']])cf(r,'=$'+c+'6="'+code+'"',color,shade);
 r.format.horizontalAlignment='center';
}
function countLines(text,width){
 const cap=Math.max(40,width-18);
 let lines=0;
 for(const ln of String(text).split('\n')){
  let weight=0;
  for(const l of ln)weight+=l.charCodeAt(0)>255?14.4:/[ijl,. \-]/.test(l)?4.3:/[A-ZMW]/.test(l)?9.7:7.65;
  lines+=Math.max(1,Math.ceil(weight*1.12/cap));
 }
 return lines;
}
function heights(s,rows,widths,min=37,start=6){
 let current=0,prev=0;
 const commit=(to)=>{if(to>=current)s.getRange('B'+(current+start)+':B'+(to+start)).format.rowHeightPx=prev};
 rows.forEach((v,i)=>{
   const lines=Math.max(1,...v.map((t,j)=>typeof t==='string'?countLines(t,widths[j]):1));
   const hh=Math.max(min,Math.min(460,lines*20+14));
   if(i && hh!==prev){commit(i-1);current=i}
   prev=hh;
 });
 commit(rows.length-1);
}
function table(s,key,msg,headers,widths,opts={}){
 const rows=opts.rows??data[key],last=5+rows.length,stop=col(headers.length+1);
 if(headers.length!==widths.length || headers.length!==rows[0].length || new Set(headers).size!==headers.length)throw new Error('header mismatch '+key+' '+[headers.length,widths.length,rows[0].length]);
 title(s,msg,widths,opts.freeze??2);
 const addr='B5:'+stop+last, main=s.getRange(addr);
 main.values=[headers,...rows];
 const tb=s.tables.add(addr,true,sourceHash[key]);
 tb.style='TableStyleLight1';tb.styleOptions={showHeaders:true,showTotals:false,bandedRows:false,bandedColumns:false,firstColumn:false,lastColumn:false};tb.showFilterButton=true;
 const body=s.getRange('B6:'+stop+last);
 styleBody(body);
 for(let r=6;r<=last;r+=2)fill(s,'B'+r+':'+stop+r,'#F0F5F9');
 body.format.borders={insideVertical:{style:'thin',color:'#E1EAF0'}};
 header(s,'B5:'+stop+'5',null,opts.hh??58);
 if(opts.secondary)for(const addr of opts.secondary)header(s,addr,null,opts.hh??58,teal);
 if(opts.number)styles(s,opts.number,last);
 if(opts.tint)for(const start of opts.tint)fill(s,start+'6:'+start+last,pale);
 if(opts.status)status(s,opts.status,last);
 if(!opts.number?.some(x=>letters(x[1]).includes('B')))bold(s,'B6:B'+last,navy);
 if(opts.fixed)body.format.rowHeightPx=opts.fixed;else heights(s,rows,widths,opts.min??38);
 underline(s,'B'+last+':'+stop+last);
 s.getRange('A1:A5').format.columnWidth=2;
 console.log(s.name,key,rows.length);
 return last;
}
const zheaders=['实验编号','中文正式名称','英文正式名称','中文图签','英文图签','建议图位','初审状态','处理结果','论文用途','证据类别','科学问题','机制与新增自由度','对照组','实验组','自变量','控制变量','计算预算','评价指标','实验结果','支持的科学结论','证据局限','来源键（见证据来源）','首项原始来源或审计表'];
const eheaders=['Experiment ID','Official English name','Official Chinese name','Short label','Chinese label','Proposed panels','Initial status','Disposition','Placement','Evidence type','Scientific question','Mechanism and design freedom','Control','Test arm','Independent variable','Controlled variables','Computational budget','Metrics','Results','Supported inference','Limitations','Evidence keys','First source or audit table'];
const views=['A1:J22','A1:D13','A1:F9','A1:F9','A1:G10','A1:F20','A1:K13','A1:J14','A1:N11','A1:M11','A1:L11','A1:J14','A1:K22','A1:K11','A1:L14','A1:G11','A1:G11','A1:F10'];
const sh=(w,id)=>w.worksheets.getItem(id);
async function build(){
 const wb=Workbook.create({defaultFont:fontName});
 names.forEach(k=>wb.worksheets.add(k));
 const page=k=>sh(wb,k);
 for(const [id,key,headers,widths,msg]of [
  [zh,'zh',zheaders,[130,242,340,158,210,120,99,196,98,142,310,312,269,265,232,324,300,248,424,320,335,408,476],'实验定义 | 中文'],
  [en,'en',eheaders,[143,352,237,211,160,128,115,235,136,165,351,377,325,319,241,360,355,319,490,365,386,425,476],'Experiment definitions | English']]){
  table(page(id),key,msg,headers,widths,{secondary:['L5:S5','W5:X5'],tint:['T'],status:'H',min:87});
 }
 wb.names.addRange('ExperimentIDs',"'中文定义'!$B$6:$B$"+end,{description:'Bilingual audit registry'});
 table(page(panel),'panels','八图方案 | Panels',['图位\nPanel','图内短标签','Figure label','实验编号\nExperiment IDs','展示内容与结论限制','证据键\nEvidence keys'],[132,190,245,235,418,240],{secondary:['F5:G5'],min:56});

 {
  const s=page(contr);
  const last=table(s,'contrasts','配对与阶段差值 | Contrasts',['实验编号\nExperiment ID','高度数\nLevels','种子\nSeed','对照\nControl','实验\nTest','指标与单位\nMetric','对照值\nBaseline','实验值\nTest value','差值\nTest − base','相对变化\nΔ / base','条件与比较范围','证据键\nSource'],[132,107,115,143,177,140,125,125,126,121,278,128],{rows:data.contrasts.map(u=>[...u.slice(0,8),null,null,...u.slice(8)]),secondary:['J5:K5'],number:[[ID,'C D'],[DB,'H I'],[SIGNED,'J'],[PCT,'K']],min:44,tint:['J','K']});
  const fx=data.contrasts.map((u,i)=>{const r=6+i;return ['=IF(COUNT(H'+r+':I'+r+')=2,I'+r+'-H'+r+',"n.a.")','=IF(COUNT(H'+r+':I'+r+')<>2,"n.a.",IF(H'+r+'=0,"n.a.",J'+r+'/H'+r+'))']});
  s.getRange('J6:K'+last).formulas=fx;
  const shape=u=>u[5].includes('dB')?0:u[5].includes(' / m')?1:2;
  let j=0;
  for(let i=1;i<=data.contrasts.length;i++){
   if(i===data.contrasts.length||shape(data.contrasts[i])!==shape(data.contrasts[i-1])){
    const kind=shape(data.contrasts[j]);
    if(kind>0){num(s,'H'+(j+6)+':I'+(i+5),kind===1?MM:INT);num(s,'J'+(j+6)+':J'+(i+5),kind===1?DIFF:'+#,##0;-#,##0;0')}
    j=i;
   }
  }
 }
 {
  const s=page(run);
  const last=table(s,'runs','运行与失败 | Run outcomes',['实验编号\nExperiment ID','高度数\nLevels','分支或实验臂\nRun or arm','种子\nSeed','目标线路\nRequired','已布通\nRouted','交叉事件\nEvents','升降次数\nTransitions','状态\nOutcome','条件与异常记录','证据键\nSource','完整或部分几何路径','拓扑分数\nProxy','未布通 ID\nMissing IDs'],[141,101,228,116,113,106,112,120,117,261,118,455,114,151],{secondary:['J5:K5'],number:[[ID,'C E'],[INT,'F G H I N']],min:55});
  cf(region(s,'J',last),'=$J6="部分"','#834B10','#FFF1CC');
  cf(region(s,'J',last),'=OR($J6="缺几何",$J6="运行失败",$J6="不可行",$J6="几何拒绝")','#99312A','#FFE3DD');
 }
 {
  const s=page(bd);
  const last=table(s,'boards','预测损耗与几何 | Layouts',['旧代号\nLayout','布局名称','Figure label','接收\nReceiver','使用范围','同层交叉\nEvents','升降\nTransitions','均值\nMean (dB)','中位数\nMedian (dB)','P95 (dB)','P99 (dB)','最大值\nMax (dB)','峰值通道\nWorst ID','≥1 dB\nRoutes','≥1.4 dB\nRoutes','≥1.5 dB\nRoutes','≥2 dB\nRoutes','小于 45°\nEvents','每臂均值\nmdB / arm','传播\nMean (dB)','平面弯\nMean (dB)','普通升降\nMean (dB)','空间弯\nMean (dB)','交叉\nMean (dB)','总长度\nmm','最大单步\nµm','超 450 µm\nSteps','缺价线路\nRoutes','未收敛标记\nUnconverged','未解析\nUnresolved','关联实验\nExperiment ID'],[124,235,218,115,133,114,128,120,121,112,112,118,121,103,105,105,106,117,129,120,120,120,120,120,145,125,131,128,146,135,150],{secondary:['I5:M5','U5:Y5'],number:[[INT,'G H O P Q R S AB AC AD AE'],[ID,'N'],[DB,'I J K L M T U V W X Y'],[MM,'Z'],['0.0','AA']],tint:['I','M'],min:52});
  cf(region(s,'F',last),'=$F6="历史超限"','#8A2523','#FFE5E1');
  cf(region(s,'AB',last),'=$AB6>0','#8A2523','#FFE5E1');
 }
 table(page(pairs),'pairs','同编号通道配对 | Paired routes',['起点\nFrom','终点\nTo','接收\nReceiver','改善\nLower','持平\nTie','变差\nHigher','平均差\nΔ mean (dB)','中位差\nMedian Δ','P95 变化\nΔ P95','P99 变化\nΔ P99','最大值变化\nΔ max','最大收益\nGain (dB)','收益通道\nGain ID','最大恶化\nHarm (dB)','恶化通道\nHarm ID','形状变化\nParts','完整哈希变化\nHashes','改善 >0.01 dB','恶化 >0.01 dB','差值 P05\nP05 of Δ','差值 P95\nP95 of Δ','传播差\nΔ prop.','平面弯差\nΔ planar','升降差\nΔ vertical','空间弯差\nΔ spatial','交叉差\nΔ crossing'],[122,111,119,108,101,103,133,126,126,126,133,123,116,126,114,119,142,136,138,129,129,125,125,125,125,125],{secondary:['E5:G5','H5:L5','W5:AA5'],number:[[INT,'E F G Q R S T'],[ID,'N P'],[DB,'M O'],[SIGNED,'H I J K L U V W X Y Z AA']],fixed:38,tint:['H','L'],freeze:3});
 {
  const s=page(sen);
  const rows=data.sensitivity.map(r=>[...r.slice(0,5),null,null,...r.slice(5)]);
  const last=table(s,'sensitivity','参数条件与限制通道 | Sensitivity',['情景号\nScenario','参数组\nParameter','取值\nSetting','模型\nModel','芯层折射率\nCore index','均值差\nO2−O0 (mdB)','峰值差\nO2−O0 (mdB)','O0 均值\ndB','O1 均值\ndB','O2 均值\ndB','O0 峰值\ndB','O1 峰值\ndB','O2 峰值\ndB','O0 通道\nPeak ID','O1 通道\nPeak ID','O2 通道\nPeak ID','原设定名\nSource profile'],[130,201,126,122,147,159,159,125,125,125,125,125,125,121,121,121,237],{rows,secondary:['G5:H5','O5:Q5'],number:[[ID,'B O P Q'],[DB,'F I J K L M N'],[DIFF,'G H']],min:39,tint:['G','H']});
  s.getRange('G6:H'+last).formulas=rows.map((u,i)=>{let r=6+i;return ['=(K'+r+'-I'+r+')*1000','=(N'+r+'-L'+r+')*1000']});
  cf(region(s,'H',last),'=$H6>0','#913A13','#FFF0D1');
  cf(region(s,'H',last),'=$H6<0','#175842','#E1F4E8');
 }
 {
  const s=page(ch);
  const last=table(s,'channels','逐通道基模损耗 | Fundamental mode',['通道号\nRoute ID','变半径参考\nV (dB)','早期零交叉\nZ8204 (dB)','库内最少升降\nO0 (dB)','均值最优\nO1 (dB)','峰值优先\nO2 (dB)','均值策略变化\nO1−O0 (dB)','峰值策略变化\nO2−O0 (dB)','两策略差\nO2−O1 (dB)'],[128,140,148,151,145,144,153,153,151],{rows:data.channels.map(u=>[...u,null,null,null]),number:[[ID,'B'],[DB,'C D E F G'],[SIGNED,'H I J']],secondary:['H5:J5'],fixed:28});
  s.getRange('H6:J'+last).formulas=data.channels.map((u,i)=>{let r=6+i;return ['=F'+r+'-E'+r,'=G'+r+'-E'+r,'=G'+r+'-F'+r]});
  cf(region(s,'I',last),'=$I6>0.01','#923919','#FFEBD6');
  cf(region(s,'I',last),'=$I6<-0.01','#185840','#E0F4E8');
 }
 {
  const s=page(pool);
  const rows=data.pools.map(v=>[...v.slice(0,7),null,null,...v.slice(7)]);
  const last=table(s,'pools','同库比较 | Whole-route libraries',['来源库\nPool','去重口径\nInclusion','输入板\nBoards','整路选项\nOptions','最佳输入\nBest input','整数下界\nLower bound','选解升降\nSelected','选解减输入\nΔ count','库内差距\nGap','逐路下界\nUncoupled','互斥见证\nWitnesses','选解总长\nmm','共享输入板\nShared boards','共同选项\nShared options','本库独有\nPool only','发布库独有\nFinal only','原五例\nIllustrated','候选集合 SHA-256','证书 SHA-256'],[204,158,103,115,119,123,124,122,110,120,123,156,139,143,129,126,127,501,501],{rows,secondary:['F5:J5','N5:Q5'],number:[[INT,'D E F G H J K L N O P Q'],[MM,'M'],['+#,##0;-#,##0;0','I']],min:44,tint:['I']});
  s.getRange('I6:J'+last).formulas=rows.map((v,i)=>{const r=i+6;return ['=H'+r+'-F'+r,'=H'+r+'-G'+r]});
  cf(region(s,'J',last),'=$J6<>0','#8A2523','#FFE5E1');
  cf(region(s,'C',last),'=$C6="同发布库 / Duplicate"','#834B10','#FFF1CC');
  height(s,last+1,14);
  val(s,'B24','只禁用一条候选 | Removal of one option on route 741 (LIB-03)');
  bold(s,'B24',navy,12);height(s,24,35);rule(s,24,'K');
  header(s,'B25:K25',['试验臂\nArm','有效候选总数\nAll options','741 选项\nOptions','有价团\nCliques','证明用边\nExclusions','整数下界\nLower bound','整板见证\nFeasible','重求升降\nMILP','741 升降\nRoute 741','重求验收\nVerified'],56,teal);
  const ar=s.getRange('B26:K27');ar.values=data.removal;styleBody(ar);
  fill(s,'B26:K26',mist);num(s,'C26:J27',INT);bold(s,'B26:B27',navy);bold(s,'I26:I27',teal);
  ar.format.rowHeightPx=46;s.getRange('K26:K27').format.horizontalAlignment='center';underline(s,'B27:K27');
  const notes=['两臂共用 1,024 个等式和 62,871 组不相容约束。各限 18 秒。输入见证只差一条路线，自由重选的两板有 390 条路线不同。','在 +375 µm，713 与 741 的 7 × 4 对两次升降候选均相交。删项后，新增的互斥团令证书下界提高一次。','Shared inputs refer to the 24-board final library. The removal result applies only to this library. See libAll, hits28, local78 and repLib.'];
  notes.forEach((note,i)=>{val(s,'B'+(29+i),note);s.getRange('B'+(29+i)).format={font:f(10,gray),wrapText:false,verticalAlignment:'center'};height(s,29+i,32)});
 }
 table(page(lib),'lib','固定库目标与证书 | Certificates',['解代号\nSolution','存档优化目标\nObjective','候选量\nOptions','升降数\nLifts','同层交叉\nEvents','均值\ndB','P95\ndB','P99\ndB','峰值\ndB','峰值通道\nID','≥1.4 dB\nRoutes','换路数\nChanged','保守计价\nGuarded','目标下界（整数）\nLower bound','目标上界（整数）\nUpper bound','缩放分母\nScale','还原单位\nUnit','几何复核\nGeometry','所选几何或布局 SHA-256'],[123,276,115,114,119,122,122,122,122,123,112,116,122,180,180,172,118,126,489],{number:[[INT,'D E F L M N'],[DB,'G H I J'],[ID,'K O P Q']],secondary:['O5:R5'],min:48,tint:['J']});
 {
  const s=page(cohort);
  const last=table(s,'cohort','输入与光学选路 | Source and selected layouts',['索引\nRecord','布局与条件','接收\nReceiver','升降数\nTransitions','平均预测\ndB','P95\ndB','P99\ndB','峰值预测\ndB','限制通道\nPeak ID','≥1.4 dB\nRoutes','≥1.5 dB\nRoutes','总长\nmm','保守计价\nGuarded','未收敛\nFlagged','原布局或关联试验','结果键\nSource key','几何 SHA-256'],[148,250,115,110,132,127,129,132,112,121,114,147,131,121,212,180,504],{secondary:['F5:J5','N5:O5'],number:[[INT,'E K L N O'],[ID,'J'],[DB,'F G H I'],[MM,'M']],min:47,tint:['F','I']});
  cf(region(s,'C',last),'=$B6="Local05"','#934300','#FFF0D1');
  cf(region(s,'C',last),'=$B6="Edit3_000"','#175842','#E1F4E8');
 }
 table(page(opt),'optics','光学原生记录与重叠索引 | Simulation records',['资料族\nCampaign','分支\nStage','求解器\nSolver','状态原文\nRecorded state','过程字段\nProcess','记录数\nRows','原始账本或调度清单（重叠组不可相加）'],[225,218,155,254,129,107,390],{number:[[INT,'G']],secondary:['E5:G5'],min:48});
 table(page(alias),'aliases','内部代码按来源解读 | Historical aliases',['原代号\nLegacy code','上下文\nContext','实验编号\nExperiment ID','中文图签','Figure label','试验臂或对象','Arm or object','初审状态','处理结果','适用范围及纠偏','证据键'],[176,160,146,249,227,242,312,109,211,306,143],{secondary:['E5:H5'],status:'I',min:55,freeze:3});
 {
  const s=page(ev);
  const rows=data.evidence.map(u=>[...u.slice(0,9),null,u[10]]);
  const last=table(s,'evidence','证据键与文件定位 | Sources',['证据键\nKey','关联实验\nExperiment IDs','文件名\nFile','路径（前缀见数据索引）','版本关系\nVersion','文件 SHA-256','字节数\nBytes','远端仓库\nRepository','固定提交\nCommit','远端文件链接\nSource link','字段或定位提示'],[169,242,252,440,180,505,137,224,342,248,395],{rows,secondary:['E5:G5'],number:[[INT,'H']],min:55});
  for(const [i,u] of data.evidence.entries())if(u[9]){
   const addr='K'+(i+6);
   formula(s,addr,'=HYPERLINK("'+u[9]+'","'+u[2].replaceAll('"','""')+'")');
   s.getRange(addr).format.font={...f(10,'#165785'),underline:'single'};
  }
 }

 {
  const s=page(card);
  const widths=[246,435,516];title(s,'查阅实验 | Bilingual record',widths);
  header(s,'B5:D5',['选择实验编号\nSelect an experiment','中文定义序号','English record number'],51);
  val(s,'B6','TOP-04');
  const sel=s.getRange('B6');
  sel.dataValidation={rule:{type:'list',formula1:'ExperimentIDs'},ignoreBlanks:false,inCellDropDown:true,prompt:{title:'选择实验编号',message:'在下拉清单中选择编号。Select a registered ID.',show:true},errorAlert:{title:'未知编号',message:'请从清单选择。Select a listed ID.',show:true,style:'stop'}};
  sel.format={fill:'#FFF0C9',font:f(13,'#164E83',true),horizontalAlignment:'center',verticalAlignment:'center'};
  const src=(id,l)=>"'"+id+"'!$"+l+"$6:$"+l+"$"+end;
  for(const [out,id]of [['C',zh],['D',en]]){
   const range=src(id,'B');formula(s,out+'6','=IF(COUNTIF('+range+',$B$6)=1,MATCH($B$6,'+range+',0),0)');
   const c=s.getRange(out+'6');c.format={fill:mist,font:f(11,ink,true),horizontalAlignment:'center',verticalAlignment:'center'};
  }
  height(s,6,42);height(s,7,10);
  header(s,'B8:D8',['字段 / Field','中文','English'],34,teal);x(s,8);
  const tags=[['C','正式名称','Official name'],['E','图内标签','Figure label'],['G','建议图位','Proposed panels'],['H','初审状态','Initial status'],['I','处理结果','Disposition'],['J','论文用途','Placement'],['K','证据类别','Evidence type'],['L','科学问题','Question'],['M','新增自由度','Mechanism'],['N','对照组','Control'],['O','实验组','Test'],['P','自变量','Independent variable'],['Q','控制变量','Controls'],['R','预算','Budget'],['S','评价指标','Metrics'],['T','实验结果','Results'],['U','可支持结论','Supported inference'],['V','证据局限','Limitations'],['W','证据键','Evidence keys'],['X','首项来源','First source']];
  const rend=8+tags.length;
  const rr=s.getRange('B9:D'+rend);styleBody(rr);
  s.getRange('B9:B'+rend).values=tags.map(t=>[t[1]+' / '+t[2]]);
  for(const [out,id]of [['C',zh],['D',en]]){
   s.getRange(out+'9:'+out+rend).formulas=tags.map(([l])=>['=IF($'+out+'$6=0,"'+(out==='C'?'请选择有效编号':'Select a valid ID')+'",INDEX('+src(id,l)+',$'+out+'$6))']);
  }
  tags.forEach(([l],i)=>{
   const row=i+9,ix=l.charCodeAt(0)-66;
   let lines=Math.max(...data.zh.map(u=>countLines(u[ix],widths[1])),...data.en.map(u=>countLines(u[ix],widths[2])));
   const fieldLong=countLines(tags[i][1]+' / '+tags[i][2],widths[0]);
   height(s,row,Math.max(37,Math.max(lines,fieldLong)*20+17));
   fill(s,'B'+row+':D'+row, l==='T'?pale:l==='V'?'#FFF4DB':i%2===0?mist:white);
   if(['C','T','U'].includes(l))bold(s,'C'+row+':D'+row,l==='T'?teal:navy,10);
  });
  bold(s,'B9:B'+rend,navy);underline(s,'B'+rend+':D'+rend);
  s.freezePanes.freezeRows(6);
 }
 {
  const s=page(guide);
  const defs=[
   [zh,'zh','一个 ID 一行，初审状态与处理结果分列。用阅读卡并排查看英文。','registry / definitions.json','中文正式名称、短标签、控制变量、结果、推论和局限均可筛选。'],
   [en,'en','Each ID defines a question, test, control, fixed inputs, budget, metrics, findings and limits.','registry / definitions.json','Both language tables are keyed independently. Sorting one table does not change the other.'],
   [panel,'panels','建议图位，含补充 S1–S8。当前图像保持原样。','figure_panels.csv','图号对应本地新顺序。阶段号、实验 ID 和图号三者分开。'],
   [contr,'contrasts','一个起点、一项指标和一对处理。差值为实验减对照，比例以对照为分母。','见每行证据键','终板和截止点分开。候选入库是阶段核算。三种子合并降幅按均值之比计算。'],
   [run,'runs','算法运行选集，含失败和缺几何。完整指达到该组布通数，交叉单列。','见每行证据键','未生成几何或未报告的数值留空。采样种子与求解种子见完整定义。'],
   [bd,'boards','每种布局按两种接收口径单列，均为预测值。星号表示限幅后重算。','modelBoards / thresholds','fund 为基模，guided 为三导模。原档超限行只作诊断。无交叉时每臂均值留空。'],
   [pairs,'pairs','按同一通道号相减，单位 dB。差为终点减起点，最大收益列记正幅度。','pairSum / pairs','持平阈值为 10⁻⁹ dB。分位数变化与差值分位数分列。每行 1,024 路。'],
   [sen,'sensitivity','一个模型设定一行。均值差和峰值差比较峰值优先与库内几何板。','profiles22 / sensEx','降幅为负，单位 mdB。通道列是每板限制峰值的编号。未指定芯层折射率时留空。'],
   [ch,'channels','主布局基模预测损耗，逐通道呈现。差为后者减前者。','repriced','O2 相对 O0 的差值列中，降低超过 0.01 dB 为绿，升高超过 0.01 dB 为橙。'],
   [pool,'pools','按完整候选集合去重。上表每份证书一行，下表为只禁一个选项的事后检验。','libAll / dropResult / local78 / repLib','升降差为选解减最佳输入。共享与独有均相对发布库 result。库内差距为选解减整数下界。'],
   [lib,'lib','每个固定库选解一行，仅展示基模。上下界适用各自的整数目标。','lib74 / libMap','换路数相对 O0。原生目标除以缩放分母还原。不同目标、单位或可行域不直接比较。'],
   [cohort,'cohort','24 张输入、三张代表板、两次计数重求、两张诊断板，按两种接收分列。','sourceMeans / compBoard','Input 编号从 00 开始。Local05 只换 610，超一次升降。Edit3_000 是固定次数的三路见证。标记按线路计。'],
   [opt,'optics','按原始台账的资料族、阶段、求解器、状态和过程聚合。','optState / optLedger','overlap 与 subset 为重复视图。状态完成不等于细网格收敛或经过物理验证。'],
   [alias,'aliases','按旧代号和上下文共同查找，再按实验 ID 查定义。','03 映射表','同号跨研究可能含义不同，严禁只按旧码合并。'],
   [ev,'evidence','每个来源键一行，路径和哈希用于核验。逐运行文件索引见 06。','06 证据索引','ROOT 从项目根目录定位，NEW 从 08 定位。GH119、GH1217 使用固定提交。']
  ];
  title(s,'基表说明 | Field guide',[156,100,395,215,421],2);
  header(s,'B5:F5',['工作表\nSheet','行数\nRows','记录单位与符号','来源键或文件','解释与限制'],48,teal);
  const rr=s.getRange('B6:F'+(5+defs.length));styleBody(rr);
  rr.values=defs.map(([id,key,txt,file,note])=>[id,null,txt,file,note]);
  s.getRange('C6:C'+(5+defs.length)).formulas=defs.map(([id,key])=>["=COUNTA('"+id+"'!$B$6:$B$"+(5+data[key].length)+")"]);
  num(s,'C6:C'+(5+defs.length),INT);s.getRange('C6:C'+(5+defs.length)).format.horizontalAlignment='center';
  bold(s,'B6:B'+(5+defs.length),navy);
  defs.forEach((o,i)=>{if(i%2===0)fill(s,'B'+(6+i)+':F'+(6+i),mist);height(s,6+i,81)});
  underline(s,'B'+(5+defs.length)+':F'+(5+defs.length));
 }
 {
  const s=page(home);
  title(s,'三维光波导布线实验 | Routing evidence',[161,240,194,111,124,127,130,116,121]);
  header(s,'B5:J5',['主布局\nLayout','中文名称','Figure label','同层交叉\nEvents','升降次数\nTransitions','均值\nMean (dB)','峰值\nMax (dB)','≥1.4 dB\nRoutes','通道数\nRoutes'],56);
  const area=s.getRange('B6:J10');styleBody(area);
  s.getRange('B6:D10').values=data.boards.slice(0,5).map(e=>e.slice(0,3));
  const group='系统布局',ranges=k=>"'"+group+"'!$"+k+"$6:$"+k+"$"+(5+data.boards.length);
  s.getRange('E6:F10').formulas=data.boards.slice(0,5).map((t,i)=>['G','H'].map(k=>{
   const where=ranges('B')+',$B'+(6+i)+','+ranges('E')+',"fund"';
   return '=IF(COUNTIFS('+where+')=1,SUMIFS('+ranges(k)+','+where+'),"n.a.")';
  }));
  const chan=k=>"'逐路预测'!$"+k+"$6:$"+k+"$"+(5+data.channels.length);
  s.getRange('G6:J10').formulas=['C','D','E','F','G'].map((k,i)=>{
   const have='J'+(6+i)+'=$C$13',range=chan(k);
   return ['=IF('+have+',AVERAGE('+range+'),"n.a.")','=IF('+have+',MAX('+range+'),"n.a.")','=IF('+have+',COUNTIF('+range+',">="&$E$13),"n.a.")','=COUNT('+range+')'];
  });
  num(s,'E6:F10',INT);num(s,'G6:H10',DB);num(s,'I6:J10',INT);
  area.format.rowHeightPx=53;bold(s,'B6:B10',navy);
  for(const i of [6,8])fill(s,'B'+i+':J'+i,mist);
  fill(s,'B10:J10',pale);bold(s,'G9',teal,11);bold(s,'H10',teal,11);underline(s,'B10:J10');
  height(s,11,12);
  header(s,'B12:F12',['接收口径','应有通道数','比较方式','阈值 (dB)','范围'],33,teal);
  header(s,'H12:J12',['O2 < O0','O2 > O0','峰值情景数'],33,teal);
  s.getRange('B13:F13').values=[['预测基模损耗',1024,'同一通道配对',1.4,'名义参数']];
  s.getRange('H13:J13').formulas=[["=COUNTIF('参数敏感性'!$H$6:$H$27,\"<0\")","=COUNTIF('参数敏感性'!$H$6:$H$27,\">0\")","=COUNT('参数敏感性'!$H$6:$H$27)"]];
  for(const a of ['B13:F13','H13:J13']){styleBody(s.getRange(a));fill(s,a,mist)}
  s.getRange('D13').format.horizontalAlignment='center';s.getRange('F13').format.horizontalAlignment='center';num(s,'C13',INT);num(s,'E13','0.0');num(s,'H13:J13',INT);height(s,13,36);height(s,14,10);
  header(s,'B15:E15',['初审代码','中文含义','Initial assessment','实验数'],36);x(s,15);
  header(s,'G15:J15',['实验卡','图版','数据口径','证据检索'],36);
  const statusRows=s.getRange('B16:E20');styleBody(statusRows);s.getRange('B16:D20').values=data.status;
  s.getRange('E16:E20').formulas=data.status.map((u,i)=>["=COUNTIF('中文定义'!$H$6:$H$"+end+",B"+(16+i)+")"]);
  s.getRange('G16:J20').values=[
   [card,panel,guide,alias],['在 B6 选择编号','筛选图位','先读单位','先辨上下文'],[zh,'主图 1–8',bd,ev],[en,'补充 S1–S8',pairs,'按证据键查'],['初审与处理分列','均为建议图位',sen,'逐项见 06']];
  styleBody(s.getRange('G16:J20'));bold(s,'G16:J16',teal);
  for(const i of [16,18,20]){fill(s,'B'+i+':E'+i,mist);fill(s,'G'+i+':J'+i,mist)}
  for(let i=16;i<=20;i++)height(s,i,43);
  bold(s,'B16:B20',navy);num(s,'E16:E20',ID);
  s.getRange('B21:D21').values=[['合计','全局实验定义','Experiments']];
  formula(s,'E21','=SUM(E16:E20)');styleBody(s.getRange('B21:E21'));bold(s,'B21:E21',teal,11);num(s,'E21',ID);height(s,21,37);
  underline(s,'B21:E21');underline(s,'G20:J20');height(s,22,12);
  header(s,'B23:E23',['新图号','科学任务','Figure objective','子图数'],37,teal);x(s,23);
  const scope=s.getRange('B24:E31');styleBody(scope);
  s.getRange('B24:D31').values=data.figures.map(u=>['Fig. '+u[0],u[1],u[2]]);
  s.getRange('E24:E31').formulas=data.figures.map((u,i)=>["=COUNTIF('图版对应'!$B$6:$B$"+(5+data.panels.length)+',"'+u[0]+'*")']);
  num(s,'E24:E31',ID);bold(s,'B24:B31',navy);
  for(const i of [24,26,28,30])fill(s,'B'+i+':E'+i,mist);
  heights(s,data.figures.map(u=>[String(u[0]),u[1],u[2]]),[161,240,194],58,24);underline(s,'B31:E31');
  header(s,'G23:J23',['比较对象','基准','处理','差值方向'],37,teal);
  const info=s.getRange('G24:J27');styleBody(info);
  info.values=[['情景峰值','O0','O2','后减前'],['预测损耗','基模','三导模','分列报告'],['适用域','有限候选库','整数最优','不外推'],['证据标记','历史超限','演算保留','不入主比较']];
  fill(s,'G24:J24',pale);fill(s,'G26:J26',mist);underline(s,'G27:J27');
 }

 console.log('recalculating');
 wb.recalculate();
 console.log('overview',JSON.stringify(page(home).getRange('E6:J10').values));
 console.log('card',JSON.stringify(page(card).getRange('C9:D9').values));
 console.log('sample',JSON.stringify(page(contr).getRange('H6:K6').values));
 console.log('inspect',(await wb.inspect({kind:'region',sheetId:home,range:'B6:J10',maxChars:380})).ndjson);
 console.log('formula inspection',(await wb.inspect({kind:'formula',sheetId:card,range:'C9:D10',maxChars:370})).ndjson);
 const out=await SpreadsheetFile.exportXlsx(wb);
 await out.save(path.join(dir,'audit_output.xlsx'));await fs.copyFile(path.join(dir,'audit_output.xlsx'),dest);console.log('saved',dest);
}
async function verify(){
 const wb=await SpreadsheetFile.importXlsx(await FileBlob.load(dest));
 const p=id=>sh(wb,id), read=(id,addr)=>p(id).getRange(addr).values;
 const ok=(v,msg)=>{if(!v)throw Error('VERIFY '+msg)};
 const eq=(x,y,tol=1e-8)=>typeof y==='number'?typeof x==='number' && Math.abs(x-y)<tol:JSON.stringify(x)===JSON.stringify(y);
 ok(JSON.stringify(wb.worksheets.items.map(x=>x.name))===JSON.stringify(names),'tab order');
 console.log('saved checks',JSON.stringify(read(home,'E6:J10')),JSON.stringify(read(card,'C9:D9')),JSON.stringify(read(home,'E24:E31')));
 const grid=read(home,'E6:J10');
 for(const [i,v] of data.boards.slice(0,5).entries()){
  const goals=[v[5],v[6],v[7],v[11],v[14],1024];
  goals.forEach((y,z)=>ok(eq(grid[i][z],y),'overview '+i+' '+z+' '+grid[i][z]+' '+y));
 }
 ok(eq(read(home,'E21')[0][0],data.zh.length),'total registry');
 ok(eq(read(home,'H13:J13')[0],[11,11,22]),'cases');
 const nf=read(home,'E24:E31').flat();
 nf.forEach((v,i)=>ok(eq(v,data.panels.filter(d=>d[0].startsWith(String(i+1))).length),'panel '+i));
 for(const [i,item]of data.contrasts.entries()){
  const [d,pct]=read(contr,'J'+(i+6)+':K'+(i+6))[0];
  ok(eq(d,item[7]-item[6])&&eq(pct,item[6]?(item[7]-item[6])/item[6]:'n.a.'),'contrast '+i);
 }
 const diffs=read(ch,'H6:J1029');
 data.channels.forEach((v,i)=>{const [r1,r2,r3]=diffs[i];ok(eq(r1,v[4]-v[3])&&eq(r2,v[5]-v[3])&&eq(r3,v[5]-v[4]),'channel '+i)});
 for(const [idx,item]of data.sensitivity.entries()){
  const r=idx+6, [m,h]=read(sen,'G'+r+':H'+r)[0];
  ok(eq(m,(item[7]-item[5])*1000)&&eq(h,(item[10]-item[8])*1000),'condition '+idx);
 }
 data.pools.forEach((item,i)=>{const [d,g]=read(pool,'I'+(i+6)+':J'+(i+6))[0];ok(eq(d,item[6]-item[4])&&eq(g,0),'pool '+i)});
 ok(eq(read(pool,'B26:K27'),data.removal),'removal table');
 const p8=read(cohort,'B6:R'+(5+data.cohort.length));
 data.cohort.forEach((row,i)=>row.forEach((field,j)=>ok(eq(p8[i][j],field),'source row '+i+' '+j)));
 const views0=names.map((id,i)=>[id,views[i],String(i+1).padStart(2,'0')]);
 const extra=[[card,'A20:D28','02b'],[home,'A22:J31','01b'],[zh,'S5:V9','03b'],[en,'S5:V8','04b'],[ev,'I5:L8','18b'],[cohort,'A34:L37','15b'],[pool,'A24:K31','13b']];
 if(!process.argv.includes('--norender')){
  for(const [id,addr,tag]of [...views0,...extra]){
   console.log('render',tag,id);
   const blob=await wb.render({sheetName:id,range:addr,scale:1,format:'png'});
   await fs.writeFile(path.join(previews,tag+'.png'),new Uint8Array(await blob.arrayBuffer()));
  }
 }
 function checkRecord(i){
  const res=read(card,'C9:D28'),indices=[1,3,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22];
  for(const [j,index]of indices.entries()){
   const goal=[data.zh[i][index],data.en[i][index]];
   ok(eq(res[j],goal),'record '+i+' row '+(j+9)+' '+JSON.stringify(res[j]).slice(0,180));
  }
 }
 checkRecord(codes.indexOf('TOP-04'));
 for(const [i,k] of codes.entries()){
  val(p(card),'B6',k);wb.recalculate();checkRecord(i);
 }
 val(p(card),'B6','ZZZ-99');wb.recalculate();ok(read(card,'D9')[0][0]==='Select a valid ID','invalid ID');
 val(p(card),'B6',null);wb.recalculate();ok(read(card,'C9')[0][0]==='请选择有效编号','blank ID');
 p(en).getRange('B6:X'+end).values=data.en.slice().reverse();
 val(p(card),'B6','SYS-06');wb.recalculate();checkRecord(codes.indexOf('SYS-06'));
 val(p(ch),'C6',null);wb.recalculate();ok(read(home,'G6')[0][0]==='n.a.','missing route');
 val(p(ch),'C6',0);wb.recalculate();ok(eq(read(home,'J6')[0][0],1024),'genuine zero');
 val(p(contr),'H6',0);wb.recalculate();ok(read(contr,'K6')[0][0]==='n.a.','zero base');
 console.log('Verification OK. In-memory edits discarded.');
}
try {if(process.argv.includes('--verify'))await verify();else await build()}
catch(e){console.error(e.message,String(e.stack).slice(0,2100));process.exitCode=1}

