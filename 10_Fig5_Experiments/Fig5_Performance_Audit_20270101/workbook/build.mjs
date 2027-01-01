import path from 'node:path';
import fs from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {Workbook,SpreadsheetFile,FileBlob} from '@oai/artifact-tool';
const here=path.dirname(fileURLToPath(import.meta.url)), base=path.dirname(here), sample=process.argv.includes('--sample');
const out=sample?path.join(here,'checks','trial'):path.join(base,'outputs','01a2cede-1c0e-7703-ac8b-84fb928d8152');
const saved=path.join(out,'Fig5_性能差距与补充实验.xlsx');
const ck=path.join(here,'checks',sample?'trial':'final');
await fs.mkdir(out,{recursive:true});await fs.mkdir(ck,{recursive:true});
const hashes={},checks=[],sources=[],names=['主要结果','配对比较','分层记录','零交叉记录','深度记录','冻结库重选','历史单板'];
const seeds=[8854,1144,261,11,51,104729,130363,155921,181081,205019];
const namesB={B0:'对称分层',B1:'随机分层',B2:'弦交图贪心分层',B3:'弦交图退火分层（上轮 A1）',C1:'B3 加双圆弧 S 弯',G:'投影相交次数贪心分层',X:'投影相交次数退火分层',K0:'分族后随机分层',K:'分族后退火分层',UT:'K 使用嵌套回返',US:'UT 开启 S 弯',UR:'US 改用分族随机分层',QT:'UT 优先选邻边单弯',Q:'US 优先选邻边单弯',QR:'Q 改用分族随机分层',QO:'Q 再优先选对边少弧（探索）',E5_T:'重放 E5 标签，传统几何',E5_S:'重放 E5 标签，加入 S 弯',COLD_T:'重放历史起始标签，传统几何',COLD_S:'重放历史起始标签，加入 S 弯'};
const namesD={F0_D0:'混合库，无预布，初解',F1_D0:'混合库，预布，初解',K0_D0:'紧凑库，无预布，初解',K1_D0:'紧凑库，预布，初解',F0_D4:'混合库，无预布（上轮 A3）',F1_D4:'混合库，预布，联合重排',K0_D4:'紧凑库，无预布，联合重排',K1_D4:'紧凑库，预布，联合重排',K1_R0:'K1 初解后集中重排',K1_R1:'K1 联合重排后用足总预算',X_K1_D0:'分层 X 传入紧凑库预布初解',X_K1_R0:'分层 X 传入后集中重排',K_K1_D0:'分层 K 传入紧凑库预布初解',K_K1_R0:'分层 K 传入后集中重排'};
const namesH={R1:'09 第一阶段深化',R2:'09 第二阶段深化',R3:'09 第三阶段深化',mix:'同种子三阶段整路重选'};
const groups={B:namesB,D:namesD,Deep:namesH},wm={B:2,D:3,Deep:4};
const convert=x=>typeof x==='string'&&/^-?\d+(\.\d+)?([Ee][+-]?\d+)?$/.test(x)?Number(x):x===''?null:x;
async function csv(file){
 const buf=await fs.readFile(path.join(base,file));hashes[file]=createHash('sha256').update(buf).digest('hex');
 const temp=await Workbook.fromCSV(buf.toString('utf8').replace(/^\uFEFF/,'').trimEnd(),{sheetName:'import'});
 const [h,...r]=temp.worksheets.getItemAt(0).getUsedRange().values;
 return r.map(v=>Object.fromEntries(h.map((k,i)=>[k,convert(v[i])])));
}
const equal=(a,b)=>typeof a=='number'&&typeof b=='number'?Math.abs(a-b)<1e-11*Math.max(1,Math.abs(a),Math.abs(b)):(a??null)===(b??null);
const mean=arr=>arr.reduce((a,b)=>a+b,0)/arr.length;
const fmt={i:'#,##0',n:'#,##0.0',m:'0.000000',d:'0.00000000',f:'0.0000%',s:'0.0000',id:'0'};
const col=i=>i>26?col(Math.floor((i-1)/26))+col((i-1)%26+1):String.fromCharCode(i+64);
const wb=Workbook.create({defaultFont:'Helvetica Neue'}),sheets=names.map(n=>wb.worksheets.add(n));
const ink='#163449',teal='#135D62',font=(bold=false,color=ink,size=10)=>({name:'Helvetica Neue',size,color,bold});
function init(s,w,n,title){
 s.showGridLines=false;
 const r=s.getRangeByIndexes(0,0,n,w.length+1);r.format.font=font();r.format.rowHeight=18;r.format.verticalAlignment='center';
 s.getRange('A1').format.columnWidth=2;w.forEach((width,i)=>s.getCell(0,i+1).format.columnWidth=width);
 s.getRange('B2').values=[[title]];s.getRange('B2').format.font=font(true,ink,14);s.getRange('B2').format.rowHeight=26;
 s.getRangeByIndexes(1,1,1,w.length).format.borders={bottom:{style:'thin',color:'#8DB4BB'}};
 s.getRange('B3').values=[[s.name]];s.getRange('B3').format.font=font(false,teal);
 s.getRange('B4').format.rowHeight=8;
}
function note(s,i,t){const r=s.getCell(i-1,1);r.values=[[t]];r.format.font={...font(false,'#355364'),italic:true};r.format.rowHeight=19;}
function band(s,i,n,t){
 const r=s.getRangeByIndexes(i-1,1,1,n);r.format.font=font(true,teal);r.format.fill='#DCEDEF';r.format.rowHeight=21;
 r.format.borders={preset:'outside',color:'#C5DDDF',style:'thin'};
 s.getCell(i-1,0).values=[['x']];s.getCell(i-1,0).format.font=font(false,'#C5D3D5');s.getCell(i-1,1).values=[[t]];s.getCell(i,1).format.rowHeight=6;
}
function head(s,i,h){
 const r=s.getRangeByIndexes(i-1,1,1,h.length);r.values=[h];r.format.fill='#F2F2F2';r.format.font=font(true);r.format.wrapText=true;r.format.horizontalAlignment='center';r.format.rowHeight=31;
}
function data(s,rows,spec,title,src,table){
 let n=rows.length;
 init(s,spec.map(x=>x[2]),n+6,title);note(s,5,src);
 const h=spec.map(x=>x[1]),values=rows.map(r=>spec.map(([k])=>r[k]??null));
 const m=s.getRangeByIndexes(6,1,n,spec.length);m.values=values;
 head(s,6,h);
 const t=s.tables.add('B6:'+col(spec.length+1)+(6+n),true,table);t.style='TableStyleLight1';t.showFilterButton=true;
 head(s,6,h);m.format.font=font();
 spec.forEach(([k,label,w,form],i)=>{
   const rg=s.getRangeByIndexes(6,1+i,n,1);rg.format.horizontalAlignment=form?'right':'left';if(form)rg.setNumberFormat(fmt[form]);
 });
 s.freezePanes.freezeRows(6);s.freezePanes.freezeColumns(3);
 sources.push({name:s.name,h,values});
 return Object.fromEntries(spec.map(([k],i)=>[k,col(i+2)]));
}
const common=[['arm','组别',17],['seed','种子',13,'id'],['routed','布通路数',14,'i'],['events','交叉事件',14,'i'],['transitions','升降次数',14,'i'],['length_m','全长 (m)',18,'m'],['mean_loss_db','平均损耗 (dB)',19,'d']];
const physical=[['min_radius_mm','最小半径 (mm)',19,'m'],['min_clearance_um','净距 (μm)',16,'m'],['max_lifts','单路最大升降',18,'i']];
const extra={
 B:[['pairs','交叉路对',15,'i'],['repeated','重复事件',15,'i'],['max_incidence','单路最大交叉',18,'i'],['AA','邻与邻',14,'i'],['AO','邻与对',14,'i'],['AS','邻与同',14,'i'],['OO','对与对',14,'i'],['OS','对与同',14,'i'],['SS','同与同',14,'i'],['single_Q','邻边单弯路数',18,'i'],['mismatch','改层路数',15,'i'],['calls','候选评估数',16,'i'],['rescue','救援评估数',16,'i'],['improve','改进评估数',16,'i'],['native_s','求解时间 (s)',19,'s']],
 D:[['flat','同高路数',15,'i'],['two','两次升降路数',18,'i'],['excess','超出两次的升降',21,'i'],['locked','预布路数',15,'i'],['first_pack','首轮布通',15,'i'],['ejected','移出次数',15,'i'],['construction_calls','构造评估数',17,'i'],['post_calls','后续评估数',17,'i'],['total_calls','总评估数',17,'i'],['last_attempts','末阶段联合尝试',21,'i'],['last_committed','末阶段提交',18,'i'],['last_rolled_back','末阶段回滚',18,'i'],['matches','主层匹配数',18,'i'],['eligible','可动路数',16,'i'],['fraction_aligned','指定层长度占比',20,'f'],['native_s','求解时间 (s)',19,'s']],
 Deep:[['flat','同高路数',15,'i'],['two','两次升降路数',18,'i'],['excess','超出两次的升降',21,'i'],['pre_calls','累计 DP 调用数',20,'i'],['changed','重选替换数',18,'i']]
};
const raw={},means={},allPairs=[],metricName={events:'交叉事件',transitions:'升降次数',length_m:'长度 (m)',mean_loss_db:'均损 (dB)',pairs:'交叉路对'};
const title={B:'允许交叉的分层与几何实验',D:'冷启动零交叉实验',Deep:'09 历史深化路径与本次整路重选'};
for(const [key,labels] of Object.entries(groups)){
 const rows=await csv('zero/summary/'+key+'_seeds.csv'),ms=await csv('zero/summary/'+key+'_means.csv');
 raw[key]=rows;means[key]=ms;
 assert(rows.every(r=>r.arm in labels&&r.routed===1024&&String(r.passed).toLowerCase()==='true'&&(key==='B'||r.events===0)));
 for(const r of ms){
   const source=rows.filter(x=>x.arm===r.arm);assert.equal(source.length,r.n);
   if(!sample)assert.deepEqual(source.map(x=>x.seed).sort(),[...seeds].sort());
 }
 if(!sample){assert.equal(Object.keys(labels).length*10,rows.length);assert.equal(Object.keys(labels).length,ms.length)}
 const pairs=await csv('zero/summary/'+key+'_pairs.csv');
 for(const p of pairs.filter(p=>p.metric in metricName&&(key==='B'||!['events','pairs'].includes(p.metric)))){
   const delta=[];
   for(const seed of seeds){
     const x=rows.find(r=>r.seed===seed&&r.arm===p.reference),y=rows.find(r=>r.seed===seed&&r.arm===p.test);
     if(x&&y)delta.push(y[p.metric]-x[p.metric]);
   }
   assert(delta.length===p.n&&equal(mean(delta),p.diff));assert.equal(delta.filter(x=>x<0).length,p.lower);
   if(p.n===10){
    const sd=Math.sqrt(delta.reduce((a,b)=>a+(b-p.diff)**2,0)/9),m=2.2621571628540993*sd/Math.sqrt(10);
    assert(equal(p.lo95,p.diff-m)&&equal(p.hi95,p.diff+m));
   }
   allPairs.push({...p,metric:metricName[p.metric],key:{B:'分层',D:'零交叉',Deep:'深化'}[key]});
 }
 const list=[...common,...extra[key],...physical].filter(([k])=>!sample||k in rows[0]);
 if(!sample)assert(list.every(([k])=>rows.every(r=>r[k]!=null)),key);
 data(sheets[wm[key]],rows,list,title[key],'来自 '+key+'_seeds.csv。每行对应一个组别与一个种子。净距按物理验收口径记录，允许交叉处除外。',key+'Trials');
}
const fr=await csv('history3d/frozen_summary.csv');
assert.equal(fr.length,4);assert(fr.every(r=>r.lifts===r.dual_integer_lb&&r.crossings===0&&r.routed===1024));
data(sheets[5],fr,[['arm','重选组',20],['turn','同步转弯',15,'i'],['straight','直坡',14,'i'],['allowed','可选整路数',17,'i'],['routed','布通路数',15,'i'],['crossings','交叉事件',15,'i'],['lifts','升降次数',15,'i'],['dual_integer_lb','整数下界',16,'i'],['length_m','全长 (m)',18,'m'],['mean_loss_db','平均损耗 (dB)',20,'d'],['skew','斜向弯段',16,'i'],['tilted','穿弯坡段',16,'i'],['straight_used','直坡使用数',17,'i'],['zero','同高路数',15,'i'],['two','两次升降路数',19,'i'],['excess','超出两次的升降',21,'i'],...physical],
 '历史有限候选库的结构消融','来自 frozen_summary.csv。1 表示允许，0 表示禁用。先最小化升降次数，再按纳米精度选择最短整板。','FrozenRuns');
note(sheets[5],12,'下界只适用于该组可选的整路。四组沿用旧库同一批互斥关系，没有重新生成路径。');
data(sheets[1],allPairs,[['key','实验',13],['reference','参照组',17],['test','试验组',17],['metric','指标',18],['n','配对数',13,'i'],['control','参照均值',18,'m'],['treatment','试验均值',18,'m'],['diff','配对差均值',19,'d'],['lo95','95% 下限',19,'d'],['hi95','95% 上限',19,'d'],['sd','配对差标准差',19,'d'],['lower','降低数',14,'i'],['equal','相同数',14,'i'],['higher','升高数',14,'i'],['interpretation','比较条件',55]],'同种子配对差与双侧 95% t 区间','来自 B_pairs.csv、D_pairs.csv 和 Deep_pairs.csv。试验组减参照组。区间仅描述同一端口表上的种子差异，各指标未作多重比较校正。','PairedData');
const hist=(await csv('layer/analysis/means.csv')).filter(x=>x.n===1);
const history=(await csv('history3d/stages_means.csv')).filter(x=>x.group==='all'&&x.boards===1);
const catalog=await csv('history3d/inputs.csv');
const historical=[];
for(const [arm,label]of Object.entries({Cold_OFF:'历史传统几何',Cold_ON:'历史部分双圆弧',E5_seed11:'分族退火筛选板',8204:'初代零交叉',1778:'紧凑零交叉'})){
 const b=hist.find(x=>x.arm===arm);
 if(b)historical.push({...b,label,src:'layer / analysis / means.csv'});
 else{
  const old=history.find(x=>String(x.stage)===arm),entry=catalog.find(x=>String(x.stage)===arm);
  const bytes=await fs.readFile(path.join(base,'..',entry.validator));
  const hash=createHash('sha256').update(bytes).digest('hex');assert.equal(entry.validation_sha256,hash);
  hashes['history_validation_'+arm]=hash;
  const v=JSON.parse(bytes.toString('utf8').replace(/^\uFEFF/,''));
  assert(v.passed&&v.crossings===0&&v.routed===old.routes&&v.transitions===old.lifts&&equal(v.length_m,old.length_m));
  historical.push({arm:'Z'+arm,label,routed:v.routed,events:v.crossings,pairs:v.crossing_pairs,transitions:v.transitions,length_m:v.length_m,mean_loss_db:v.mean_loss_db,src:'history3d / stages_means.csv'});
 }
}
historical.sort((a,b)=>['Cold_OFF','Cold_ON','E5_seed11','Z8204','Z1778'].indexOf(a.arm)-['Cold_OFF','Cold_ON','E5_seed11','Z8204','Z1778'].indexOf(b.arm));
data(sheets[6],historical,[['arm','历史组别',19],['label','方案',24],['routed','布通路数',15,'i'],['events','交叉事件',15,'i'],['pairs','交叉路对',15,'i'],['transitions','升降次数',15,'i'],['length_m','总长 (m)',17,'m'],['mean_loss_db','均损 (dB)',17,'d'],['src','原始统计表',36]],'历史单板复核','每行对应一块历史板。归档记录的筛选条件、初始布局和搜索预算与本轮不同。','SingleHistory');
const absent=historical.find(x=>x.arm==='Cold_ON');
if(absent.mean_loss_db==null)note(sheets[6],13,'Cold_ON 有 '+absent.unpriced_routes+' 路缺少完整的光学损耗定价，因此整板平均损耗留空。');
const top=sheets[0];
init(top,[17,35,9,13,14,14,15,17,18,16],75,'Fig. 5 性能差距与补充实验');
note(top,5,'固定 1,024 路，20 个高度层。以下数值为各组逐种子均值。损耗仅在布线后按 1,310 nm 评价。');
band(top,7,10,'历史单板参照，仅用于核对来源与差距，不计入十种子统计');
head(top,9,['组别','实验条件','板数','布通路数','交叉事件','升降次数','总长 (m)','均损 (dB)','交叉路对','']);
for(const [i,arm,tag]of [[10,'E5_seed11','历史筛选结果'],[11,'Z1778','历史紧凑零交叉']]){
 const keys="'历史单板'!$B$7:$B$11,$B"+i;
 top.getRange('B'+i+':C'+i).values=[[arm,tag]];
 top.getCell(i-1,3).formulas=[['=COUNTIFS('+keys+')']];
 top.getRange('E'+i+':J'+i).formulas=[['D','E','G','H','I','F'].map(c=>{
  const source="'历史单板'!$"+c+'$7:$'+c+'$11';
  return '=IF(AND($D'+i+'=1,COUNTIFS('+keys+','+source+',">=0")=1),SUMIFS('+source+','+keys+'),"n.a.")';
 })];
 top.getRange('D'+i+':J'+i).format.horizontalAlignment='right';
 for(const [j,t] of ['i','i','i','m','d','i'].entries())top.getCell(i-1,j+4).setNumberFormat(fmt[t]);
}
let row=13;
for(const key of ['B','D','Deep']){
 const lab=groups[key],lines=raw[key],source=names[wm[key]],isB=key==='B';
 band(top,row,10,{B:'分层与几何对照，每板评估 10,240 次',D:'零交叉冷启动，预布时固定 208 条同边线',Deep:'历史 09 分阶段结果及同种子整路重选'}[key]);row+=2;
 head(top,row++,['组别','实验条件','种子数','布通路数','交叉事件','升降次数','总长 (m)','均损 (dB)',isB?'交叉路对':'同高路数',isB?'重复事件':key==='D'?'总评估数':'累计 DP']);
 const vars=['routed','events','transitions','length_m','mean_loss_db',isB?'pairs':'flat',isB?'repeated':key==='D'?'total_calls':'pre_calls'];
 const keys=[...common,...extra[key],...physical].map(t=>t[0]);
 let start=row;
 for(const [arm,label]of Object.entries(lab)){
   const ms=means[key].find(r=>r.arm===arm);if(!ms)continue;
   top.getRange('B'+row+':C'+row).values=[[arm,label]];
   const r='\''+source+'\'!',range=c=>r+'$'+c+'$7:$'+c+'$'+(lines.length+6),cond=range('B')+',$B'+row;
   const forms=['=COUNTIFS('+cond+')',...vars.map(k=>{const v=range(col(keys.indexOf(k)+2));return '=IF(COUNTIFS('+cond+','+v+',">=0")=$D'+row+',AVERAGEIFS('+v+','+cond+'),"n.a.")'})];
   top.getRange('D'+row+':K'+row).formulas=[forms];
   checks.push({row,key,arm,forms,expected:[ms.n,...vars.map(k=>ms[k])]});
   row++;
 }
 top.getRange('D'+start+':K'+(row-1)).format.horizontalAlignment='right';
 ['i','i','n','n','m','d','n','n'].forEach((f,i)=>top.getRangeByIndexes(start-1,i+3,row-start,1).setNumberFormat(fmt[f]));
 for(let n=start;n<row;n+=2)top.getRange('B'+n+':K'+n).format.fill='#F3F7F8';
 row++;
 if(isB)note(top,row++,'E5 与 COLD 组各重放一套固定标签。十个种子改变布线顺序，不能视为十次独立退火。');
 if(key==='D'){
 note(top,row++,'F 与 K 分别代表混合库和紧凑库。0 无预布，1 有预布。D4 和 R0 从相应初解出发，各追加 20,480 次评估。');
 note(top,row++,'K1_R1 在 K1_D4 后继续优化，每个种子的总评估数与 F0_D4 一致。以 X 或 K 开头的三段组名标识传入的分层。');
 }
 if(key==='Deep')note(top,row++,'历史 09 的深化阶段增加了搜索预算。冻结库重选另表列示。两者均不能作为冷启动等预算结果。');
 row++;
}
wb.worksheets.setActiveWorksheet(names[0]);wb.recalculate();
function compare(book){
 const ts=book.worksheets.getItem(names[0]);
 assert.equal(ts.getRange('F10').values[0][0],3275);assert.equal(ts.getRange('G11').values[0][0],1778);
 for(const c of checks){
  const rg=ts.getRange('D'+c.row+':K'+c.row),vv=rg.values[0],ff=rg.formulas[0];
  c.expected.forEach((v,i)=>{assert(equal(v,vv[i]),[c.arm,i,v,vv[i]].join('/'));assert(ff[i]?.length>0)});
 }
 for(const src of sources){
  const sh=book.worksheets.getItem(src.name),v=sh.getRangeByIndexes(6,1,src.values.length,src.h.length).values;
  src.values.forEach((r,i)=>r.forEach((x,j)=>assert(equal(v[i][j],x),src.name+' '+[i,j,v[i][j],x].join('/'))));
 }
}
compare(wb);
const blob=await SpreadsheetFile.exportXlsx(wb);await blob.save(saved);
const copy=await SpreadsheetFile.importXlsx(await FileBlob.load(saved));compare(copy);
const snap=await copy.inspect({kind:'table',range:'主要结果!B9:K20',include:'values,formulas',tableMaxRows:12,tableMaxCols:10});
const error=await copy.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:30},summary:'formula errors'});
await fs.writeFile(path.join(ck,'audit.json'),JSON.stringify({checks,hashes,snap:snap.ndjson,errors:error.ndjson},null,2));
for(let i=0;i<names.length;i++){
 const png=await wb.render({sheetName:names[i],range:i===0?'A1:K'+(row-1):'A1:L14',scale:1,format:'png'});
 await fs.writeFile(path.join(ck,'sheet'+i+'.png'),new Uint8Array(await png.arrayBuffer()));
}
const a=copy.worksheets.getItem(names[2]).getRange('E7'),test=checks.find(c=>c.arm==='B0'),v=a.values[0][0],avg=test.expected[2];
for(const [x,expected]of [[v+10,avg+10/test.expected[0]],[0,avg-v/test.expected[0]],[null,'n.a.'],[-1,'n.a.'],[v,avg]]){
 a.values=[[x]];copy.recalculate();const actual=copy.worksheets.getItem(names[0]).getRange('F'+test.row).values[0][0];
 console.log('test',x,actual,expected);assert(equal(actual,expected));
}
if(!sample)try{await fs.rename(saved+'.inspect.ndjson',path.join(ck,'saved.inspect.ndjson'))}catch(e){if(e.code!=='ENOENT')throw e}
console.log('verified',saved,checks.length,hashes,error.ndjson);

