// Plain numerical XLSX collections for Origin and board-level inference.
// Run with the packaged Node runtime. No chart, drawing, comment or merged range.
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Workbook, SpreadsheetFile, FileBlob } from '@oai/artifact-tool';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const folder=path.resolve(process.argv[2]||path.join(root,'09_Origin_Data'));
const output=path.resolve(process.argv[3]||folder);
const kind=process.argv[4]||'origin';
const requireTrue=(c,s)=>{if(!c)throw new Error(s)};
for(const p of [folder,output])requireTrue(p.startsWith(root+path.sep),'outside project');
await fs.mkdir(output,{recursive:true});
const book=Workbook.create();
const alpha=n=>{let s='';for(n++;n>0;n=Math.floor((n-1)/26))s=String.fromCharCode(65+(n-1)%26)+s;return s};
const words=s=>s.split(' ');
const sourceLog=[];
const manifest=JSON.parse(await fs.readFile(path.join(folder,'manifest.json'),'utf8'));
const cache=new Map();
function convert(x){
    if(x instanceof Date)return x.toISOString();
    if(x===''||x===null||x===undefined)return null;
    if(x==='True'||x===true)return 1;
    if(x==='False'||x===false)return 0;
    if(typeof x==='number')return x;
    if(/^[-+]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[Ee][-+]?[0-9]+)?$/.test(x)){
        const v=Number(x);if(Number.isFinite(v))return v;
    }
    return x;
}
async function readTable(csv,fields=null,pred=()=>true){
    if(!cache.has(csv)){
        const txt=(await fs.readFile(path.join(folder,csv+'.csv'),'utf8')).replace(/^\uFEFF/,'').trimEnd();
        const tab=await Workbook.fromCSV(txt,{sheetName:'Data'});
        const all=tab.worksheets.getItemAt(0).getUsedRange().values;
        const head=all[0].map(x=>String(x));
        requireTrue(new Set(head).size===head.length,csv+' duplicated columns');
        const rows=all.slice(1).map(r=>Object.fromEntries(head.map((h,i)=>[h,convert(r[i])])));
        cache.set(csv,{head,rows});
    }
    const {head,rows}=cache.get(csv);const select=fields?words(fields):head;
    requireTrue(select.every(h=>head.includes(h)),csv+' columns '+select.filter(h=>!head.includes(h)));
    sourceLog.push({table:csv,rows:rows.length});
    return [select,...rows.filter(pred).map(r=>select.map(h=>r[h]))];
}
const sheets=new Map();
const styleFont='Helvetica Neue';
function create(name,data,short=false){
    const m=data.length,n=data[0].length;
    if(m<2)throw Error('empty '+name);
    const ws=book.worksheets.add(name);
    const rg=ws.getRangeByIndexes(0,0,m,n);
    rg.values=data;
    rg.format.font={name:styleFont,size:10,color:'#192936'};
    rg.format.verticalAlignment='center';
    const title=ws.getRangeByIndexes(0,0,1,n);
    title.format.fill=kind==='origin'?'#F1F4F7':'#E3EFF2';
    title.format.font={name:styleFont,size:10,bold:true,color:'#173747'};
    title.format.horizontalAlignment='center';
    title.format.rowHeight=21;
    for(let j=0;j<n;j++){
        const col=ws.getRangeByIndexes(1,j,m-1,1);
        const head=String(data[0][j]);
        const items=data.slice(1).map(r=>r[j]).filter(x=>x!==null);
        const typed=items.length&&items.every(x=>typeof x==='number');
        let w=Math.max(12,head.length*1.16+3);
        if(typed){
            const loss=/_db$|\(dB\)|loss/i.test(head);
            const flt=items.some(q=>!Number.isInteger(q));
            let fmt='0';
            if(/max_(price|frame|tangent|gap)|residual|tolerance|error_mm|error_db/.test(head))fmt='0.0000E+00';
            else if(loss)fmt='0.000000000';
            else if(flt||/^(mean|sd|median|ci_low|ci_high|minimum|maximum|mean_change_pct)$/.test(head))fmt='0.000000000';
            col.setNumberFormat(fmt);
            col.format.horizontalAlignment='right';
            if(fmt.length>2)w=Math.max(w,19);
        }else{
            for(const x of items)w=Math.max(w,String(x).length*1.1+2);
            col.format.horizontalAlignment='left';
        }
        ws.getRangeByIndexes(0,j,m,1).format.columnWidth=Math.min(w,78);
    }
    if(m>10)ws.freezePanes.freezeRows(1);
    sheets.set(name,{ws,data,short});
    return ws;
}
const origin=kind==='origin';
const focus=kind==='final';
const target=path.join(output,focus?'Final_results.xlsx':origin?'Fig5_Origin_Data.xlsx':'Statistical_summary.xlsx');
if(focus){
    create('A3_D6',await readTable('A3_D6_by_seed','seed routed success_rate crossings transitions vertical_mm length_m mean_loss_db median_loss_db p95_loss_db p99_loss_db max_loss_db above_1_db above_1_5_db worst_id mean_propagation_db mean_planar_db mean_vertical_db mean_spatial_db mean_crossing_db short_s inclined through ordinary min_clearance_um min_radius_mm max_step_um violations unresolved solver_gap runtime_s'));
    create('A3_Statistics',await readTable('A3_D6_summary'));
    create('D4_D7',await readTable('D4_D7_means'));
    create('D4_D7_By_seed',await readTable('D4_D7_by_seed','domain arm seed routed crossings transitions vertical_mm length_m mean_loss_db median_loss_db p95_loss_db p99_loss_db max_loss_db above_1_db above_1_5_db worst_id mean_propagation_db mean_planar_db mean_vertical_db mean_spatial_db mean_crossing_db short_s inclined through min_clearance_um min_radius_mm max_step_um violations unresolved n_options n_edges solver_gap solver_s runtime_s'));
    create('Paired',await readTable('D4_D7_paired','domain seed contrast transitions vertical_mm length_m mean_loss_db median_loss_db p95_loss_db p99_loss_db max_loss_db above_1_db above_1_5_db mean_propagation_db mean_planar_db mean_vertical_db mean_spatial_db mean_crossing_db short_s inclined through'));
    create('Channels',await readTable('A3_D6_channels','seed route_id length_mm transitions vertical_mm max_step_um crossing_incidence short_s inclined through ordinary propagation_db planar_db vertical_db spatial_db crossing_db loss_db'));
}else if(origin){
    create('Fig5a',await readTable('Fig5a_overall_comparison'));
    create('A_runs',await readTable('Fig5a_runs','arm seed name paired passed routed success_rate crossings transitions vertical_mm length_m mean_loss_db p95_loss_db max_loss_db worst_id mean_propagation_db mean_planar_db mean_vertical_db mean_spatial_db mean_crossing_db runtime_s violations unresolved'));
    create('B_assignment',await readTable('Fig5b_layer_assignment','arm seed method initial_score final_score initial_crossings crossings initial_transitions transitions vertical_mm length_m mean_loss_db max_loss_db routed layers_used_assignment levels_used_actual body_matches movable_flat_length_match iterations accepted_moves temperature_start temperature_end assignment_s initial_dp post_dp calls kernel_s runtime_s'));
    create('B_history500',await readTable('Annealing_500_steps'));
    create('B_transfer',await readTable('Layer_transfer','scope arm seed method final_score crossings transitions vertical_mm length_m mean_loss_db max_loss_db routed body_matches movable_flat_length_match initial_dp post_dp runtime_s'));
    create('C_geometry',await readTable('Fig5c_geometry_ablation','scope arm seed enable_short_s enable_inclined enable_through passed task_status routed crossings transitions vertical_mm length_m mean_loss_db max_loss_db short_s inclined through ordinary min_clearance_um global_min_including_crossings_um min_radius_mm generated_options calls tickets isolated_reduction committed_reduction unpriced_routes incremental_s runtime_s'));
    create('D_joint',await readTable('Fig5d_joint_rerouting','arm seed move_xy joint start_transitions transitions transitions_saved start_length_m length_m vertical_mm mean_loss_db max_loss_db post_dp post_leaders post_repairs multi_attempted multi_committed rolled_back accepted xy_changed kernel_s runtime_s'));
    create('D_objectives',await readTable('Fig5d_loss_objective_ablation','domain arm seed passed task_status n_options n_edges budget count_proved transitions length_m vertical_mm mean_propagation_db mean_planar_db mean_vertical_db mean_spatial_db mean_crossing_db mean_loss_db median_loss_db p95_loss_db p99_loss_db max_loss_db above_1_db above_1_5_db worst_id solver_s solver_gap optimal runtime_s'));
    create('D_components',await readTable('Fig5d_loss_objective_ablation','domain arm seed total_propagation_db total_planar_db total_vertical_db total_spatial_db total_crossing_db mean_loss_db'));
    create('Pipeline',await readTable('Pipeline_stages','arm seed passed routed crossings transitions vertical_mm length_m mean_loss_db max_loss_db short_s inclined through ordinary min_radius_mm min_clearance_um post_dp kernel_s runtime_s'));
    create('Raw_only',await readTable('Raw_construction','seed passed routed crossings transitions vertical_mm length_m unpriced_routes min_radius_mm min_clearance_um violations unresolved runtime_s'));
    if(manifest.files['Topology_realization.csv'])create('Crossing_pairs',await readTable('Topology_realization'));
    if(manifest.files['Crossing_angle.csv'])create('Angles',await readTable('Crossing_angle'));
    if(manifest.files['Selection_origin.csv'])create('Selection_origin',await readTable('Selection_origin'));
    if(manifest.files['Proposal_effect.csv'])create('Proposal_effect',await readTable('Proposal_effect'));
    create('Sources',[
        ['sheet','table','scope'],
        ['Fig5a','Fig5a_overall_comparison.csv','Paired board means. The maximum column averages each board maximum.'],
        ['B_history500','Fig5b_annealing_history.csv','The workbook samples every 500 steps. The CSV contains each attempt.'],
        ['C_geometry','Fig5c_geometry_ablation.csv','Blank optical values indicate missing device data.'],
        ['D_objectives','Fig5d_loss_objective_ablation.csv','Frozen, new and geometric domains are separate comparisons.'],
        ['Pipeline','Pipeline_stages.csv','Runtime includes upstream stages once per lineage.'],
        ['Raw_only','Raw_construction.csv','Uses only physical constraints and the raw netlist during construction.']
    ]);
}else{
    const source=await readTable('Fig5a_runs','arm seed crossings transitions length_m mean_loss_db max_loss_db',r=>r.paired===1);
    const figure=await readTable('Fig5a_overall_comparison');
    const matrix=[['arm','crossings','transitions','length_m','mean_loss_db','max_loss_db'],...figure.slice(1).map((r,i)=>['A'+i,...r.slice(1)])];
    const summary=create('A_means',matrix,true);
    const driver=create('A_boards',source);
    const last=source.length;
    const form=Array.from({length:4},(_,i)=>Array.from({length:5},(_,j)=>{
        const col=alpha(j+2);
        const ref='A_boards!'+col+'$2:'+col+'$'+last;
        return '=IF(COUNT('+ref+')=ROWS('+ref+'),AVERAGEIFS('+ref+',A_boards!$A$2:$A$'+last+',$A'+(i+2)+'),"n.a.")';
    }));
    summary.getRange('B2:F5').formulas=form;
    create('Primary_effects',await readTable('Paired_summary',null,r=>(
        (r.scope==='B'&&r.metric==='crossings')||
        (['C','C_local','C_window','C_zero_post'].includes(r.scope)&&['crossings','transitions'].includes(r.metric))||
        (r.scope==='D_I'&&r.metric==='transitions')||
        (['D_II_new','D_II_frozen','D_II_geometric'].includes(r.scope)&&['mean_loss_db','max_loss_db','length_m'].includes(r.metric)) )));
    create('Groups',await readTable('Group_statistics'));
    create('Paired',await readTable('Paired_summary'));
    create('Effects_by_seed',await readTable('Paired_runs',null,r=>(
        (['B','B_initial','C'].includes(r.scope)&&r.metric==='crossings')||
        (['B_zero_post','C','C_local','C_window','D_I'].includes(r.scope)&&r.metric==='transitions')||
        (['D_II_frozen','D_II_new','D_II_geometric'].includes(r.scope)&&['mean_loss_db','max_loss_db','length_m'].includes(r.metric)) )));
    create('D_sensitivity',await readTable('Sensitivity_statistics'));
    create('Model_checks',await readTable('Model_scenarios'));
    create('Channel_changes',await readTable('Selection_sensitivity','domain seed contrast channels geometry_changes lower same higher nominal_delta_db peak_delta_db length_delta_m shared_lower_db shared_upper_db independent_lower_db independent_upper_db without_rigid_n without_rigid_delta_db no_unconverged_change_n no_unconverged_change_delta_db'));
    create('Libraries',await readTable('Library_checks'));
    create('Proxy_checks',await readTable('Proxy_correlations'));
    create('Definitions',[
        ['field','meaning'],
        ['n','Number of boards or seed pairs. A deterministic library contributes one.'],
        ['contrast','Test minus reference. Negative loss or count is a reduction.'],
        ['ci_low and ci_high','Two-sided 95% Student t interval across seeds. Empty when n is one.'],
        ['C factors','Planar short S-bends and turning transitions, in that order.'],
        ['C_window factors','Inclined biarcs and through-turn ramps on fixed corner windows.'],
        ['D_I factors','Joint rerouting and variable XY, in that order.'],
        ['interaction','Combined minus both single-factor arms plus control.'],
        ['lower, equal, higher','Number of comparisons with negative, zero or positive difference.'],
        ['mean_change_pct','Mean of paired percentage changes. Zero references are omitted.'],
        ['D5t','Lowest mean loss subject to the shortest integer length score.'],
        ['geometric','Subset without paths contributed only by optically priced DP.'],
        ['shared','All occurrences of each device ID share its numerical perturbation.'],
        ['independent','Each occurrence may span its full range independently.'],
        ['Model_checks','Fixed selections. Only the frozen library has archived whole-route data.'],
        ['Blank values','Unavailable, inapplicable or not enough independent observations.'],
        ['Group statistics','Python calculates all contrasts from unrounded board observations.'],
        ['A_means','Formulas average the paired observations in A_boards.']
    ]);
}
if(!focus&&manifest.files['Failures.csv'])create('Failures',await readTable('Failures','task attempt status elapsed_s final_task_status reason log'));
const inspected=await book.inspect({kind:'sheet',include:'id,name',maxChars:2400});
const file=await SpreadsheetFile.exportXlsx(book);
await file.save(target);
const re=await SpreadsheetFile.importXlsx(await FileBlob.load(target));
const testLog={source:manifest.protocol,name:path.basename(target),sheets:[],origin:sourceLog};
let total=0;
for(const [name,{data,short}] of sheets){
    const ws=re.worksheets.getItem(name);
    const values=ws.getRangeByIndexes(0,0,data.length,data[0].length).values;
    const notes=[];
    for(let i=0;i<data.length;i++)for(let j=0;j<data[0].length;j++){
        const a=data[i][j],b=values[i][j];
        if(a instanceof Date&&b instanceof Date&&a.getTime()===b.getTime())continue;
        if(a===null&&(b===null||b===undefined||b===''))continue;
        const delta=typeof a==='number'&&typeof b==='number'?Math.abs(a-b):Infinity;
        if(!(a===b||delta<=1e-11*Math.max(1,Math.abs(a))))notes.push([i+1,j+1,a,b]);
        total++;
    }
    if(short)requireTrue(ws.getRange('B2:F5').formulas.flat().every(x=>x&&x.includes('AVERAGEIFS')),'summary formulas');
    requireTrue(notes.length===0,name+' import discrepancies '+notes.length+' '+JSON.stringify(notes.slice(0,2)));
    testLog.sheets.push({name,rows:data.length-1,columns:data[0].length,errors:notes.length});
}
testLog.checked=total;
testLog.inspect=(await re.inspect({kind:'region',sheetId:focus?'A3_D6':origin?'Fig5a':'A_means',range:'A1:F5',maxChars:650})).ndjson;
await fs.writeFile(path.join(output,kind+'_xlsx_audit.json'),JSON.stringify(testLog,null,2));
console.log(path.basename(target),sheets.size,'sheets',total,'cells checked');
