// Figure 5 workbook. Run in this directory with the Codex Node runtime.
import path from 'node:path';
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { Workbook, SpreadsheetFile, FileBlob } from '@oai/artifact-tool';
const home = path.dirname(fileURLToPath(import.meta.url)), root = path.dirname(home);
const data = path.resolve(process.argv[2] || path.join(root,'09_Origin_Data'));
const output = path.resolve(process.argv[3] || path.join(root,'outputs','01a2cede-1c0e-7703-ac8b-84fb928d8152'));
const target = path.join(output,'Fig5_实验汇总.xlsx');
const auditDir = path.join(home, 'checks', path.basename(output));
assert(!path.relative(root,output).startsWith('..'));
await fs.mkdir(auditDir,{recursive:true});
await fs.mkdir(output,{recursive:true});
const font = 'Helvetica Neue', ink = '#163449', tint='#DCEDEF', teal='#135D62', gray='#F2F2F2';
const styles = (b=false,color=ink,size=10)=>({name:font,size,color,bold:b});
const col = n=> (n>26 ? col(Math.floor((n-1)/26)) : '') + String.fromCharCode(65+(n-1)%26);
const tab = name=>book.worksheets.getItem(name);
const textWidth=s=>Array.from(String(s)).reduce((n,c)=>n+(c.charCodeAt(0)>255?2.1:1.05),0);
const dec='0.000000', dbl='0.000000000', avg='#,##0.00', num='#,##0';
const cmp=(a,b)=>typeof a==='number' && typeof b==='number' ? Math.abs(a-b)<=1e-11*Math.max(1,Math.abs(a),Math.abs(b)) : (a??null)===(b??null);
const book = Workbook.create({defaultFont:font});
const snapshots=[], files=[], checks=[], tabs=[], previews=[];
const savedSheets = new Map();
function makeSheet(name){
  assert(!tabs.includes(name), name);
  tabs.push(name);
  return book.worksheets.add(name);
}
function value(x){
  if (x === '' || x == null) return null;
  if (typeof x === 'number' || typeof x === 'boolean') return x;
  assert(typeof x === 'string',JSON.stringify(x));
  if (/^[-+]?(?:0|[1-9]\d*)(?:\.\d*)?(?:[Ee][-+]?\d+)?$/.test(x) && !/^\d{16,}$/.test(x)) {
    const v=Number(x); if(Number.isFinite(v)) return v;
  }
  return x;
}
async function input(name) {
  const f=path.join(data,name+'.csv');
  const bytes=await fs.readFile(f);
  const csv=bytes.toString('utf8').replace(/^\uFEFF/,'').trimEnd();
  const w=await Workbook.fromCSV(csv,{sheetName:'Data'});
  const [headers,...r]=w.worksheets.getItemAt(0).getUsedRange().values;
  assert(headers.every(h=>typeof h==='string' && h!=='') && headers.length===new Set(headers).size,name);
  const rows=r.map(row=>Object.fromEntries(headers.map((h,i)=>[h,value(row[i])])));
  assert(rows.length,name+' is empty');
  const sha=createHash('sha256').update(bytes).digest('hex');
  const src={name,headers,rows,sha}; files.push(src);
  return src;
}
function header(range){
  range.format.fill=gray;
  range.format.font=styles(true);
  range.format.horizontalAlignment='center';
  range.format.wrapText=true;
  range.format.rowHeight=28;
}
function title(s,caption,widths,end){
  s.showGridLines=false;
  const all=s.getRangeByIndexes(0,0,end,widths.length+1);
  all.format.font=styles();
  all.format.verticalAlignment='center';
  all.format.rowHeight=17;
  s.getRange('A1').format.columnWidth=2;
  widths.forEach((w,i)=>s.getCell(0,i+1).format.columnWidth=w);
  s.getRange('B2').values=[[caption]];
  s.getRange('B2').format.font=styles(true,ink,14);
  s.getRange('B2').format.rowHeight=26;
  s.getRangeByIndexes(1,1,1,widths.length).format.borders={bottom:{style:'thin',color:'#8DB4BB'}};
  s.getRange('B3').values=[[s.name]];
  s.getRange('B3').format.font=styles(false,teal);
  s.getRange('B4').format.rowHeight=9;
}
function band(s,row,n,label){
  const r = s.getRangeByIndexes(row-1,1,1,n);
  s.getCell(row-1,0).values=[['x']];
  s.getCell(row-1,0).format.font=styles(false,'#CDD9DF');
  s.getCell(row-1,1).values=[[label]];
  r.format.font=styles(true,teal);
  r.format.fill=tint;
  r.format.borders={preset:'outside',style:'thin',color:'#C2DDE0'};
  r.format.rowHeight=20;
  s.getCell(row,1).format.rowHeight=6;
}
function note(s,row,label){
  s.getCell(row-1,1).values=[[label]];
  s.getCell(row-1,1).format.font={...styles(false,'#40596E'),italic:true};
  s.getCell(row-1,1).format.rowHeight=19;
}
function grid(s,row,labels){
  const r=s.getRangeByIndexes(row-1,1,1,labels.length);
  r.values=[labels];
  header(r);
}
function raw(name,src,keys=src.headers,freeze=2){
  const s=makeSheet(name), n=keys.length,m=src.rows.length+1;
  const mat=[keys,...src.rows.map(row=>keys.map(k=>row[k]??null))];
  const r=s.getRangeByIndexes(0,0,m,n);
  r.values=mat;
  const t=s.tables.add('A1:'+col(n)+m,true,'Source'+tabs.length);
  t.style='TableStyleLight1';
  t.showFilterButton=true;
  t.showBandedRows=false;
  r.format.font=styles();
  r.format.verticalAlignment='center';
  r.format.rowHeight=16;
  const h=s.getRangeByIndexes(0,0,1,n);
  header(h);
  h.format.rowHeight=27;
  keys.forEach((k,i)=>{
    const p=s.getRangeByIndexes(1,i,m-1,1), populated=mat.slice(1).map(row=>row[i]).filter(t=>t!=null);
    let width=Math.max(13,textWidth(k)+6);
    if(populated.length && populated.every(v=>typeof v==='number')){
      const max=Math.max(...populated.map(Math.abs));
      const tiny=populated.some(v=>v!==0 && Math.abs(v)<1e-8);
      const fmt=tiny?'0.0000000E+00':populated.some(x=>!Number.isInteger(x))?dbl:/seed|^id$|year/i.test(k)?'0':num;
      width=Math.max(width,5+Math.ceil(Math.log10(max+1))+fmt.length);
      p.setNumberFormat(fmt);
      p.format.horizontalAlignment='right';
    }else{
      for(const item of populated) width=Math.max(width,textWidth(item)+3);
      p.format.horizontalAlignment='left';
      if(width>100) {p.format.wrapText=true;r.format.rowHeight=Math.max(31,16*Math.ceil(width/95));}
    }
    s.getCell(0,i).format.columnWidth=Math.min(100,Math.ceil(width));
  });
  s.freezePanes.freezeRows(1); if(freeze) s.freezePanes.freezeColumns(freeze);
  snapshots.push({name,mat});
  previews.push([name,'A1:'+col(Math.min(n,8))+Math.min(7,m)]);
  src.tab=name; src.columns=keys;
  return s;
}
function expect(name,addr,result){
  checks.push({name,addr,result});
}
function warn(rg,text){
  rg.conditionalFormats.add('containsText',{text,format:{fill:'#FEE2E2',font:{bold:true,color:'#991B1B'}}});
}

const S=makeSheet('实验总览'),G=makeSheet('几何分型'),P=makeSheet('配对统计'),J=makeSheet('逐种子差值'),Q=makeSheet('数据核对');
const defs=[
  ['A','Fig5a_Main_Comparison','A主实验','传统正交基线','模拟退火分层','多构型三维几何','零交叉联合重布线'],
  ['B','Fig5b_Layer_Assignment_Ablation','B分层','对称分层','等负载随机分层','贪心分层','模拟退火分层'],
  ['C','Fig5c_Geometry_Ablation','C几何','双圆弧 S 形','邻边斜向公切线','同边紧凑回返','升降与转弯同步'],
  ['D','Fig5d_Joint_Routing_Ablation','D重布线','初始零交叉构造','固定 XY，单通道','固定 XY，多通道','可变 XY，单通道','可变 XY，多通道']
];
const seeds=[8854,1144,261,11,51,104729,130363,155921,181081,205019];
const rel={all:'全板',opposite:'对边',adjacent:'邻边',same:'同边'};
const primary=['crossings','transitions','length_m','mean_loss_db'];
const allMetrics=[...primary,'mean_length_mm','predicted_conflicts','routing_s','geometry_feasible_rate','crossing_pairs','mean_crossings','max_crossings','max_transitions','min_clearance_um','min_radius_mm','routing_with_construction_s','body_label_match'];
const metricNames=['交叉次数','升降次数','总长 (m)','平均损耗 (dB)','均长 (mm)','预测冲突数','耗时 (s)','几何可行率','交叉对数','单路平均交叉','单路最大交叉','单路最大升降','最小间距 (μm)','最小半径 (mm)','含构造耗时 (s)','主体层命中率'];
const rawMap={}, cases=[], comparisons=[];
let geometryCount=4;
const take=(a,b,relation='all')=>comparisons.push({a,b,relation});
for (const [series,file,name,...descriptions] of defs){
  const x=await input(file);
  rawMap[series]=x;
  if(series==='C'&&x.rows.some(r=>r.arm==='C5_ON')){descriptions.push('对边斜向连接（补充）');geometryCount++;}
  const first=['arm','seed',...(series==='C'?['relation']:[]),'passed','routed',...primary];
  assert(first.every(k=>x.headers.includes(k)),file+' headers');
  const markers=new Set();
  for(const r of x.rows){
    const id=[r.arm,r.seed,r.relation??'all'].join('/');
    assert(!markers.has(id),id); markers.add(id);
    assert(seeds.includes(r.seed),id);
    assert([0,1].includes(r.passed),id);
    if (r.passed && (r.relation??'all')==='all') assert.equal(r.routed,1024,id);
  }
  raw(name,x,[...first,...x.headers.filter(h=>!first.includes(h))],series==='C'?3:2);
  x.ref=k=>{
    assert(x.columns.includes(k),file+' missing '+k);
    const c=col(x.columns.indexOf(k)+1);
    return "'"+name+"'!$"+c+"$2:$"+c+"$"+(x.rows.length+1);
  };
  x.where=(arm,relation,seedRef,passed=false)=>{
    const terms=[x.ref('arm'),arm];
    if(series==='C') terms.push(x.ref('relation'),relation);
    if(seedRef) terms.push(x.ref('seed'),seedRef);
    if(passed) terms.push(x.ref('passed'),1);
    return terms.join(',');
  };
  x.by=(arm,relation,seed)=>x.rows.find(r=>r.arm===arm&&(series!=='C'||r.relation===relation)&&r.seed===seed);
  descriptions.forEach((desc,i)=>{
    if(series==='C'){
      for(const relation in rel) {
        const tag='C'+(i+1)+'_';
        for(const arm of [tag+'OFF',tag+'ON']) cases.push({series,arm,desc,relation});
        take(tag+'ON',tag+'OFF',relation);
      }
    }else {
      cases.push({series,arm:series+i,desc,relation:'all'});
      if(series==='A'&&i>0)take('A'+i,'A'+(i-1));
      if(series==='A'&&i===3)take('A3','A0');
      if(series==='B'&&i<3)take('B3','B'+i);
      if(series==='D'&&i>0)take('D'+i,'D0');
    }
  });
}
const control={enabled:false,records:0,validated:0,fields:0,distinct:0};
const validators=new Map(),cfg=JSON.parse(await fs.readFile(path.join(root,'config.json'),'utf8'));
assert.deepEqual(seeds,cfg.seeds);
const runDirectory=path.resolve(process.argv[4]||path.join(root,'08_Results','formal'));
{
  control.enabled=true;
  for(const src of files){
    for(const r of src.rows){
      if(src===rawMap.C&&r.relation!=='all')continue;
      const id=cfg.aliases[r.arm]||r.arm;
      const key=r.seed+'/'+id;
      const dir=path.join(runDirectory,String(r.seed),id);
      if(!validators.has(key)){
        let v;
        try {v=JSON.parse(await fs.readFile(path.join(dir,'validation.json'),'utf8'))}
        catch (err){if(r.passed||err.code!=='ENOENT')throw err;}
        validators.set(key,v);
      }
      const v=validators.get(key);
      control.records++;
      if(!v)continue;
      control.validated++;
      assert.strictEqual(+v.passed,r.passed,key+' pass');
      for(const k of ['routed','crossings','crossing_pairs','transitions','length_m','mean_loss_db','min_radius_mm']){
        if(!(k in v)||!src.headers.includes(k))continue;
        if(!r.passed&&r[k]==null)continue;
        assert(cmp(r[k],v[k]),key+' '+k+' '+r[k]+' '+v[k]);
        control.fields++;
      }
    }
  }
  control.distinct=validators.size;
  console.log('Raw validator cross-check',control);
}
for(const [a,b] of [['D2','D1'],['D4','D3'],['D3','D1'],['D4','D2']])take(a,b);
const fmt=k=>k==='geometry_feasible_rate'?'0.000%':/loss/.test(k)?dbl:/length|clearance|radius/.test(k)?dec:avg;
const mean=arr=>arr.length?arr.reduce((s,v)=>s+v,0)/arr.length:'n.a.';
const numeric=x=>typeof x==='number'&&Number.isFinite(x);
// The router emits unquoted CSV rows in these three local logs (numeric fields,
// labels, hashes and pipe-delimited device names). Fail closed on a changed schema.
async function logFields(source,fields){
  const lines=(await fs.readFile(source,'utf8')).replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/);
  const header=lines.shift().split(','), idx=fields.map(x=>header.indexOf(x));
  assert(idx.every(x=>x>=0),source+' fields');
  return lines.map(line=>{
    const a=line.split(',');
    assert(!line.includes('"')&&a.length===header.length,source+' quoting changed');
    return idx.map(i=>value(a[i]));
  });
}
if(control.enabled){
  const ports=await logFields(path.join(root,'01_Inputs','reconstructed_ports.csv'),['route_id','relation']);
  const byId=new Map(ports);
  assert.equal(byId.size,1024);
  const store=new Map();
  control.relations=0; control.relationFields=0;
  for(const r of rawMap.C.rows){
    if(!r.passed||r.relation==='all')continue;
    const arm=cfg.aliases[r.arm]||r.arm;
    const key=r.seed+'/'+arm,dir=path.join(runDirectory,String(r.seed),arm);
    if(!store.has(key)){
      const rows=await logFields(path.join(dir,'channels.csv'),['route_id','length_mm','transitions','loss_db']);
      const events=await logFields(path.join(dir,'events.csv'),['route_a','route_b']);
      const totals={};
      for(const relation of ['opposite','adjacent','same']){
        const t=rows.filter(x=>byId.get(x[0])===relation);
        const len=t.reduce((n,x)=>n+x[1],0);
        const e=events.filter(pair=>pair.some(id=>byId.get(id)===relation));
        totals[relation]={
          length_m:len/1000,mean_length_mm:len/t.length,transitions:t.reduce((n,x)=>n+x[2],0),
          crossings:e.length,mean_loss_db:t.every(x=>numeric(x[3]))?mean(t.map(x=>x[3])):null,
        };
      }
      store.set(key,totals);
    }
    for(const [k,v] of Object.entries(store.get(key)[r.relation])){
      if(k==='mean_loss_db'&&r[k]==null)continue;
      assert(cmp(v,r[k]),key+' '+r.relation+' '+k+' expected '+v+' found '+r[k]);
      control.relationFields++;
    }
    control.relations++;
  }
  console.log('Checked C subsets against channel and event logs', control.relations,control.relationFields);
}
const statRows=[];
function groupRow(s,row,info,metrics){
  const {arm,series,desc,relation}=info, src=rawMap[series];
  const matched=src.rows.filter(r=>r.arm===arm&&(series!=='C'||r.relation===relation));
  const test=matched.filter(r=>r.passed===1);
  const fixed=series==='C'?[arm,relation]:[arm,desc];
  s.getRangeByIndexes(row-1,1,1,2).values=[fixed];
  const filters=src.where('$B'+row,'$C'+row,null,true);
  const cells=['=COUNTIFS('+filters+')'];
  expect(s.name,'D'+row,test.length);
  for (const k of metrics){
    const ref=src.ref(k==='loss_n'?'mean_loss_db':k);
    const cond=k==='routed'?src.where('$B'+row,'$C'+row,null,false):filters;
    const eligible=(k==='routed'?matched:test).map(r=>r[k==='loss_n'?'mean_loss_db':k]).filter(numeric);
    const result=k==='loss_n'?eligible.length:mean(eligible);
    assert((k==='routed'?matched:test).every(r=>r[k==='loss_n'?'mean_loss_db':k]==null||numeric(r[k==='loss_n'?'mean_loss_db':k])),arm+' '+k+' must be numeric or empty');
    const count='COUNTIFS('+cond+','+ref+',"<>")';
    const f=k==='loss_n'?'='+count:'=IF('+count+'=0,"n.a.",SUMIFS('+ref+','+cond+')/'+count+')';
    expect(s.name,col(4+cells.length)+row,result);
    const c=s.getCell(row-1,3+cells.length); c.setNumberFormat(k==='loss_n'?'0':fmt(k));
    cells.push(f);
  }
  const rr=s.getRangeByIndexes(row-1,3,1,cells.length);
  rr.formulas=[cells];rr.format.horizontalAlignment='right';s.getCell(row-1,3).setNumberFormat('0');
  if (row%2===0) s.getRangeByIndexes(row-1,1,1,cells.length+2).format.fill='#F5F9FA';
  statRows.push({arm,relation,sheet:s.name,row});
}
title(S,'Fig. 5  三维光波导布线对照实验',[13,24,11,15,14,14,15,17,13,16],35);
S.tabColor=teal;
const layouts=[
  ['A',5,'A  累进式主实验',['routed',...primary,'loss_n','routing_s'],['布通数','交叉次数','升降次数','总长 (m)','平均损耗 (dB)','损耗板数','含构造耗时 (s)']],
  ['B',13,'B  传统几何下的分层策略',['predicted_conflicts','crossings','crossing_pairs','max_crossings','mean_crossings','transitions','length_m'],['预测冲突数','交叉次数','交叉对数','单路最大交叉','单路平均交叉','升降次数','总长 (m)']],
  ['D',21,'D  初始零交叉构造及后续优化',['routed','crossings','transitions','max_transitions','length_m','mean_loss_db','routing_s'],['布通数','交叉次数','升降次数','单路最大升降','总长 (m)','平均损耗 (dB)','阶段耗时 (s)']]
];
for (const [series,start,label,metrics,headers] of layouts){
  band(S,start,10,label);
  grid(S,start+2,['组别','策略','有效板数',...headers]);
  cases.filter(x=>x.series===series).forEach((c,i)=>groupRow(S,start+3+i,c,metrics));
}
note(S,30,'每组计划运行 10 个种子。布通数取所有已记录板的均值，其余取通过验证且该项有值的板均值。n.a. 表示无可用值。');
note(S,31,'单路最大值先逐板求最大，再跨板取均值。损耗在 1310 nm 下后验评估。C 组见“几何分型”。');
note(S,32,'“配对统计”按相同种子比较。原始数据页保留各组字段及计量单位，来源和记录数见“数据核对”。');
note(S,33,'A 组记录含初始构造的布线耗时。D0 记录构造耗时，D1 至 D4 只计各自的后续优化时间。');
note(S,34,'“次要分析_缺线优先”单列同预算下改变补线顺序的复核，未替换原始结果。正式配对只比较双方均通过的种子。');
previews.push([S.name,'A1:K34']);
title(G,'三维几何结构的配对消融',[14,16,11,16,16,13,13,16,16,16,17,12],65);
G.tabColor=teal;
note(G,5,'all 为全板，opposite 为对边，adjacent 为邻边，same 为同边。分型交叉次数指至少一臂属于该类的事件数，跨类相加会重复。');
note(G,6,'总长按各类合计，均长按各类每通道计算。各列对有效板取均值。几何可行率为可行候选数占评估数的比例，间距取交叉豁免区外最小值。');
for(let i=0;i<geometryCount;i++){
  const start=8+12*i,collection=cases.filter(c=>c.arm.startsWith('C'+(i+1)+'_'));
  band(G,start,12,'C'+(i+1)+'  '+collection[0].desc);
  grid(G,start+2,['组别','连接类别','有效板数','总长 (m)','均长 (mm)','交叉次数','升降次数','几何可行率','非交叉间距 (μm)','最小半径 (mm)','平均损耗 (dB)','损耗板数']);
  collection.forEach((c,j)=>groupRow(G,start+3+j,c,['length_m','mean_length_mm','crossings','transitions','geometry_feasible_rate','min_clearance_um','min_radius_mm','mean_loss_db','loss_n']));
}
previews.push([G.name,'A1:M19']);

const npairs=comparisons.length*seeds.length;
title(J,'同种子差值',[14,14,14,14,11,14,15,16,17,16,15,14,17,14,16,16,16,17,17,17,17],npairs+7);
note(J,5,'仅在双方均通过验证且同一指标均有数值时，取试验组减参照组。可行率和命中率以 0 至 1 的比例计算。分型只在 C 组适用。');
grid(J,7,['试验组','参照组','连接类型','配对种子','双侧通过',...metricNames]);
const detailFormulas=[], identities=[], grouped=[];
for(const {a,b,relation} of comparisons){
  const series=a[0], t=rawMap[series], base=identities.length+8;
  const selected=allMetrics.filter(k=>t.columns.includes(k)&&(primary.includes(k)||t.rows.some(x=>(x.arm===a||x.arm===b)&&(series!=='C'||x.relation===relation)&&numeric(x[k]))));
  const changes=Object.fromEntries(selected.map(k=>[k,[]]));
  for(const seed of seeds){
    const row=identities.length+8,r=t.by(a,relation,seed),q=t.by(b,relation,seed);
    const ok=r?.passed===1&&q?.passed===1;
    const cond=arm=>t.where('$'+arm+row,'$D'+row,'$E'+row,true);
    const x=cond('B'),y=cond('C');
    identities.push([a,b,relation,seed]);
    const fx=['=IF(AND(COUNTIFS('+x+')=1,COUNTIFS('+y+')=1),1,0)'];
    expect(J.name,'F'+row,ok?1:0);
    for (const k of allMetrics){
      if(!selected.includes(k)){fx.push('');continue;}
      const ref=t.ref(k);
      const val=ok&&numeric(r[k])&&numeric(q[k])?r[k]-q[k]:'n.a.';
      if (numeric(val)) changes[k].push(val);
      const delta='SUMIFS('+ref+','+x+')-SUMIFS('+ref+','+y+')';
      fx.push('=IF(AND($F'+row+'=1,COUNTIFS('+x+','+ref+',"<>")=1,COUNTIFS('+y+','+ref+',"<>")=1),'+delta+',"n.a.")');
      expect(J.name,col(fx.length+5)+row,val);
    }
    detailFormulas.push(fx);
  }
  for(const metric of selected){
    grouped.push({a,b,relation,metric,changes:changes[metric],base});
  }
}
J.getRangeByIndexes(7,1,npairs,4).values=identities;
J.getRangeByIndexes(7,5,npairs,1+allMetrics.length).formulas=detailFormulas;
J.getRangeByIndexes(7,4,npairs,2+allMetrics.length).format.horizontalAlignment='right';
allMetrics.forEach((k,i)=>J.getRangeByIndexes(7,i+6,npairs,1).setNumberFormat(['crossings','transitions','predicted_conflicts','max_crossings','max_transitions','crossing_pairs'].includes(k)?num:dec));
J.getRange('E8:F'+(7+npairs)).setNumberFormat('0');
for(let i=0;i<npairs;i+=20)J.getRangeByIndexes(i+7,1,Math.min(10,npairs-i),5+allMetrics.length).format.fill='#F5F9FA';
J.freezePanes.freezeRows(7);J.freezePanes.freezeColumns(5);
previews.push([J.name,'A1:N14']);
title(P,'配对差值及不确定性',[14,14,14,21,10,17,16,17,17,17,10,10,10],grouped.length+8);
P.tabColor=teal;
note(P,5,'差值为试验组减参照组。表中列出配对差值均值的双侧 95% t 区间，未校正多重比较。下降、持平、上升均为种子对数。');
note(P,6,'每个种子最多贡献一对。n 为两侧均通过且同一指标都有值的配对数。只比较同类连接。');
grid(P,8,['试验组','参照组','连接类型','指标','n','差值均值','样本标准差','中位数','95% 下限','95% 上限','下降','持平','上升']);
function studentCritical(df){
  function mass(k,t){
    if(k===0)return t;
    if(k===1)return Math.sin(t);
    return (Math.sin(t)*Math.pow(Math.cos(t),k-1)+(k-1)*mass(k-2,t))/k;
  }
  const target=.95*mass(df-1,Math.PI/2);
  let a=0,b=Math.PI/2;
  for(let i=0;i<60;i++){
    const t=(a+b)/2;
    if(mass(df-1,t)<target)a=t;else b=t;
  }
  return Math.sqrt(df)*Math.tan((a+b)/2);
}
const blocks=[], formulas=[];
for(const {a,b,relation,metric,changes,base} of grouped){
  const row=formulas.length+9, idx=allMetrics.indexOf(metric), letter=col(7+idx);
  const rg="'"+J.name+"'!"+letter+base+':'+letter+(base+seeds.length-1);
  blocks.push([a,b,relation,metricNames[idx]]);
  const n='F'+row,offset="INDEX('数据核对'!$C$27:$C$35,"+n+'-1)*H'+row+'/SQRT('+n+')';
  const fs=[
    '=COUNT('+rg+')','=IF('+n+'>0,AVERAGE('+rg+'),"n.a.")','=IF('+n+'>1,STDEV('+rg+'),"n.a.")',
    '=IF('+n+'>0,MEDIAN('+rg+'),"n.a.")','=IF('+n+'>1,G'+row+'-'+offset+',"n.a.")',
    '=IF('+n+'>1,G'+row+'+'+offset+',"n.a.")','=COUNTIFS('+rg+',"<0")','='+n+'-L'+row+'-N'+row,
    '=COUNTIFS('+rg+',">0")'
  ];
  const sorted=changes.toSorted((x,y)=>x-y),count=changes.length,mu=mean(changes);
  const sd=count>1?Math.sqrt(changes.reduce((s,v)=>s+(v-mu)**2,0)/(count-1)):'n.a.';
  const median=count?(sorted[Math.floor((count-1)/2)]+sorted[Math.floor(count/2)])/2:'n.a.';
  for(const [idx,val] of Object.entries({F:count,G:mu,H:sd,I:median,L:changes.filter(x=>x<0).length,M:changes.filter(x=>x===0).length,N:changes.filter(x=>x>0).length}))expect(P.name,idx+row,val);
  if(count>1){
    const t=[null,12.706204736432095,4.302652729696142,3.182446305284263,2.7764451051977987,2.570581835636305,2.4469118511449692,2.3646242515927844,2.306004135204166,2.2621571628540993][count-1];
    expect(P.name,'J'+row,mu-t*sd/Math.sqrt(count));expect(P.name,'K'+row,mu+t*sd/Math.sqrt(count));
  }
  formulas.push(fs);
  if (row>9 && (blocks.at(-2)[0]!==a || blocks.at(-2)[1]!==b || blocks.at(-2)[2]!==relation))P.getRange('B'+row+':N'+row).format.borders={top:{style:'thin',color:'#C2DDE0'}};
  P.getRange('G'+row+':K'+row).setNumberFormat(metric==='mean_loss_db'?dbl:dec);
}
P.getRangeByIndexes(8,1,blocks.length,4).values=blocks;
P.getRangeByIndexes(8,5,formulas.length,9).formulas=formulas;
P.getRangeByIndexes(8,5,formulas.length,9).format.horizontalAlignment='right';
P.getRange('F9:F'+(formulas.length+8)).setNumberFormat('0');
P.getRange('L9:N'+(formulas.length+8)).setNumberFormat('0');
P.freezePanes.freezeRows(8); P.freezePanes.freezeColumns(5);
previews.push([P.name,'A1:N16']);
title(Q,'数据来源、核对结果与区间参数',[15,48,14,14,14,14,14],52);
band(Q,5,7,'数据来源及整板核验');
grid(Q,7,['数据页','文件名','计划行数','存档行数','全板通过','未通过','行数核对']);
for (const [i,t] of files.entries()){
  const n=8+i, total=cases.filter(c=>c.series===defs[i][0]).length*seeds.length;
  Q.getRange('B'+n+':D'+n).values=[[t.tab,t.name+'.csv',total]];
  const all=i===2?','+t.ref('relation')+',"all"':'';
  Q.getRange('E'+n+':H'+n).formulas=[['=COUNTA('+t.ref('seed')+')','=COUNTIFS('+t.ref('passed')+',1'+all+')','=COUNTIFS('+t.ref('passed')+',0'+all+')','=IF(D'+n+'=E'+n+',"一致","有差异")']];
  expect(Q.name,'E'+n,t.rows.length);
  expect(Q.name,'F'+n,t.rows.filter(v=>v.passed===1&&(i!==2||v.relation==='all')).length);
  expect(Q.name,'G'+n,t.rows.filter(v=>v.passed===0&&(i!==2||v.relation==='all')).length);
}
Q.getRange('D8:H11').format.horizontalAlignment='right'; Q.getRange('D8:G11').setNumberFormat('0');
warn(Q.getRange('H8:H11'),'有差异');
note(Q,12,'C 组每个种子及开关组合有四行。全板通过和未通过只统计 all。各组可能指向同一布局，行数不能直接作为独立重复数。');
band(Q,14,7,'原始 CSV 文件的 SHA-256');
files.forEach((x,i)=>{Q.getRange('B'+(i+16)+':C'+(i+16)).values=[[x.tab,x.sha]];});
note(Q,21,'配对种子为 '+seeds.join('、')+'。');
note(Q,22,'工作表显示位数仅控制格式。若要逐字核验超过 Excel 有效位数的数值，请使用同名 CSV。');
note(Q,23,'正式输入含 1024 通道、20 层。玻璃基板尺寸为 150 × 150 × 1 mm³，层距为 50 μm，最小弯曲半径为 15 mm。');
band(Q,24,7,'双侧 95% t 区间的临界值，自由度等于有效配对数减一');
grid(Q,26,['自由度','t 分布第 97.5 百分位']);
Q.getRange('B27:C35').values=Array.from({length:9},(_,i)=>[i+1,studentCritical(i+1)]);
Q.getRange('C27:C35').setNumberFormat('0.000000000000');
Q.getRange('B27:C35').format.horizontalAlignment='right';
note(Q,37,'临界值由 t 分布密度积分及二分法计算。');
if(control.enabled) note(Q,38,'导出时逐项对照了 '+control.validated+' 条整板记录与 validation.json，核对了 '+control.fields+' 个数值。');
if(control.enabled) note(Q,39,'C 组另按通道归属及交叉事件核对了 '+control.relations+' 条分型记录的 '+control.relationFields+' 个数值。');
const supplementary=[['Layer_Loads','B分层负载',2],['Annealing_500','B退火记录',2],['Validation_Index','验证索引',2]];
if((await fs.readdir(data)).includes('Stationary_Controls.csv'))supplementary.push(['Stationary_Controls','C固定障碍',3]);
supplementary.push(['Priority_Sensitivity','次要分析_缺线优先',2]);
for(const [filename,name,freeze] of supplementary){
  const source=await input(filename);
  raw(name,source,source.headers,freeze);
}
band(Q,41,7,'补充数据');
grid(Q,43,['数据页','文件名','数据行数']);
for(const [j,source] of files.slice(4).entries()){
  const r=44+j;
  Q.getRange('B'+r+':C'+r).values=[[source.tab,source.name+'.csv']];
  Q.getRange('D'+r).formulas=[["=COUNTA('"+source.tab+"'!A2:A"+(source.rows.length+1)+")"]];
  Q.getRange('D'+r).setNumberFormat(num); Q.getRange('D'+r).format.horizontalAlignment='right';
  expect(Q.name,'D'+r,source.rows.length);
}
note(Q,49,'B 分层负载中的 assigned 为分配数量，actual_longest_flat 按最长水平段所属层统计。B 退火记录每 500 步采样一次。');
note(Q,50,'验证索引对应实际运行，含原始数据目录和文件摘要。不同分组可共享同一套几何。');
const pairFields=['contrast','relation','metric','n','delta','sd','ci95_lo','ci95_hi','lower','tie','higher'];
const refStats=await logFields(path.join(data,'Paired_Differences.csv'),pairFields);
const paired=new Map(refStats.map(r=>[r.slice(0,3).join('/'),r.slice(3)]));
assert.equal(refStats.length,paired.size,'duplicated paired result');
let nPairsChecked=0;
for(const [i,item] of grouped.entries()){
  const name=[item.a+'-'+item.b,item.relation,item.metric].join('/');
  const v=paired.get(name);
  if(!v && item.changes.length===0)continue;
  assert(v,'pair reference missing '+name);
  const idx=i+9;
  for(const [j,field] of ['F','G','H','J','K','L','M','N'].entries()){
    const val=checks.find(x=>x.name===P.name&&x.addr===field+idx)?.result;
    if(v[j]===null && item.changes.length<2&&['H','J','K'].includes(field))continue;
    assert(cmp(val,v[j])||(['J','K'].includes(field)&&Math.abs(val-v[j])<1e-8*Math.max(1,Math.abs(v[j]))),name+' '+field+' '+val+' vs '+v[j]);
  }
  nPairsChecked++;
}
control.pairs=nPairsChecked;
note(Q,51,'配对统计与 Paired_Differences.csv 核对了 '+nPairsChecked+' 个组合，包含样本数量、均值、样本标准差、区间和变化方向。');
note(Q,52,'缺线优先分析仅用于检验对补线顺序的敏感性。original 和 priority 分别对应原始策略与缺线优先策略。');
previews.push([Q.name,'A1:H52']);

console.log('Recalculating',checks.length,'formula checks');
book.recalculate();
async function confirm(w,stage){
  const mismatch=[];
  for(const [i,n] of tabs.entries()){
    const s=w.worksheets.getItemAt(i);assert.equal(s.name,n);
    savedSheets.set(n,s);
  }
  for (const {name,addr,result} of checks){
    const cell=savedSheets.get(name).getRange(addr);
    const actual=cell.values[0][0];
    const ci=name===P.name&&/^[JK]/.test(addr);
    if(!cmp(actual,result)&&!(ci&&numeric(actual)&&Math.abs(actual-result)<1e-8*Math.max(1,Math.abs(result))))mismatch.push({name,addr,actual,result,formula:cell.formulas[0][0]});
  }
  for(const {name,mat} of snapshots){
    const actual=savedSheets.get(name).getRangeByIndexes(0,0,mat.length,mat[0].length).values;
    actual.forEach((row,i)=>row.forEach((v,j)=>{if(!cmp(v,mat[i][j]))mismatch.push({name,i,j,v,expected:mat[i][j]});}));
  }
  if(mismatch.length){
    console.error(stage,mismatch.length,JSON.stringify(mismatch.slice(0,4)));
    await fs.writeFile(path.join(auditDir,stage+'-mismatch.json'),JSON.stringify(mismatch.slice(0,100),null,2));
    throw Error('unexpected calculation results');
  }
  console.log(stage,'matched',checks.length,'formula cells and',snapshots.reduce((t,x)=>t+x.mat.length*x.mat[0].length,0),'record cells');
}
await confirm(book,'built');
const xlsx=await SpreadsheetFile.exportXlsx(book);
await xlsx.save(target);
try{await fs.rename(target+'.inspect.ndjson',path.join(auditDir,'inspect.ndjson'))}catch(e){if(e.code!=='ENOENT')throw e}
console.log('Saved',target);
const file=await SpreadsheetFile.importXlsx(await FileBlob.load(target));
await confirm(file,'reopened');
const review=(await file.inspect({kind:'table',range:S.name+'!B7:K11',include:'values,formulas',tableMaxRows:5,tableMaxCols:10})).ndjson;
const errors=(await file.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:5}})).ndjson;
console.log(errors);
await fs.writeFile(path.join(auditDir,'checks.json'),JSON.stringify({review,errors,control,files:files.map(x=>[x.name,x.sha]),checks:checks.length,raw:snapshots.map(x=>[x.name,x.mat.length-1,x.mat[0].length])},null,2));
for(const [sheetName,range] of previews){
  const preview=await file.render({sheetName,range,scale:1,format:'png'});
  await fs.writeFile(path.join(auditDir,sheetName+'.png'),new Uint8Array(await preview.arrayBuffer()));
}
console.log('Checked preview ranges');
for(const x of files){assert.equal(savedSheets.get(x.tab).tables.items.length,1);}
const first=rawMap.A, row=first.rows.findIndex(x=>x.arm==='A0'&&x.passed&&numeric(x.crossings));
if(row>=0){
  const cell=savedSheets.get(first.tab).getCell(row+1,first.columns.indexOf('crossings'));
  const result=savedSheets.get(S.name).getRange('F8'),before=result.values[0][0],original=cell.values[0][0];
  const values=first.rows.filter(x=>x.arm==='A0'&&x.passed&&numeric(x.crossings)).map(x=>x.crossings);
  values.splice(values.indexOf(original),1);
  for(const v of [original+10,null,0,original]){
    if(v===null)cell.clear({applyTo:'contents'});else cell.values=[[v]];
    file.recalculate();
    const expected=mean(v===null?values:[...values,v]);
    assert(cmp(result.values[0][0],expected),'input test '+v+' actual '+result.values[0][0]+' expected '+expected);
  }
  assert(cmp(before,result.values[0][0]));
  const second=first.rows.findIndex(x=>x.arm==='A0'&&x.passed&&x.seed!==first.rows[row].seed);
  if(second>=0){
    const seedCell=savedSheets.get(first.tab).getCell(second+1,first.columns.indexOf('seed'));
    const old=seedCell.values[0][0], seed=first.rows[row].seed;
    seedCell.values=[[seed]];
    file.recalculate();
    assert.equal(savedSheets.get(J.name).getRange('F'+(seeds.indexOf(seed)+8)).values[0][0],0);
    seedCell.values=[[old]];
    file.recalculate();
    assert(cmp(before,result.values[0][0]));
  }
  console.log('In-memory input perturbations passed');
}

