"""Tabular, Chinese release of measured results; no rerouting or optimization."""
from wg import *
from design import *
from collections import defaultdict,Counter
from statistics import mean
import math

def run(root,out=None):
    out=ensure(out or BASE/'10_Reports')
    src=DATA
    meta=read(src/'manifest.json')
    require(meta['source']==root.name,'table campaign')
    G={(x['scope'],x['arm'],x['metric']):x for x in rows(src/'Group_statistics.csv')}
    P={(x['scope'],x['contrast'],x['metric']):x for x in rows(src/'Paired_summary.csv')}
    R={(x['scope'],x['arm'],x['seed']):x['run_id'] for x in rows(src/'Experiment_map.csv')}
    A={x['run_id']:x for x in rows(src/'All_runs.csv')}
    lines=[]
    def group(g,a,k,s='mean'):return G.get((g,a,k),{}).get(s)
    def avg(g,a,k):return float(group(g,a,k))
    def nice(v,d=2,m=1):
        if v in (None,''):return '—'
        return f'{m*float(v):.{d}f}'
    def header(title):lines.extend(['','## '+title,''])
    def t(head,data):
        lines.append('| '+' | '.join(head)+' |')
        lines.append('|'+'---|'*len(head))
        for q in data:lines.append('| '+' | '.join(str(p)for p in q)+' |')
        lines.append('')
    def interval(x,k=2,m=1):
        if not x or not x.get('ci_low'):return '—'
        return '['+nice(x['ci_low'],k,m)+', '+nice(x['ci_high'],k,m)+']'
    def contrast(g,a,k,l,m=1,d=2):
        v=P.get((g,a,k),{})
        return [l,v.get('n',0),nice(v.get('mean'),d,m),interval(v,d,m),'/'.join(v.get(j,'—')for j in ('lower','equal','higher'))]
    def board_rows(g,seq,measures=None):
        measures=measures or ['crossings','transitions','length_m','mean_loss_db','max_loss_db']
        for a in seq:
            yield [a,group(g,a,'transitions','n')or 0]+[nice(group(g,a,k),6 if k.endswith('_db')and not k.startswith('above')else 2) for k in measures]
    def pct(new,old):return nice((new-old)/old*100)
    def metric(k):return {'transitions':'升降','mean_loss_db':'单通道均损','crossings':'同层交叉'}[k]
    d6=avg('A','A3','transitions')
    lines+=['# 1024 通道布线实验数据','',f"正式实验计划记录 {meta['boards']} 个板级结果，其中 {sum(x['geometric_pass']=='True' for x in A.values())} 张通过几何验收，{meta['accepted']} 项满足对应阶段接收条件。独立配对种子 {len(meta['seeds'])} 个，逐通道记录 {meta['channels']:,} 条。1310 nm 基模损耗均为冻结器件模型预测值。",'']
    header('A　四种完整策略')
    board_header=['组','有效板','同层交叉','升降','总长 m','均损 dB','板内最大值均值 dB']
    t(board_header,board_rows('A',SHARED))
    lines+=['A0 为对称基线，A1 加入拓扑退火，A2 扩展几何，三者允许合法交叉。A3 从空板构建零交叉解，完成平面和高度联合搜索、阻塞修复与 D6 选路。各组共享原始端口配对。', '']
    t(['种子','布通','交叉','升降','垂向总量 mm','总长 m','均损 dB','P95 dB','峰值 dB','违规','未决'],[[s,x['routed'],x['crossings'],x['transitions'],nice(x['vertical_mm']),nice(x['length_m'],6),nice(x['mean_loss_db'],6),nice(x['p95_loss_db'],6),nice(x['max_loss_db'],6),x['violations'],x['unresolved']]for s in map(str,meta['seeds']) for x in [A[R['A','A3',s]]]])
    header('冷启动与阶段结果')
    t(board_header,list(board_rows('Raw',['raw']))+list(board_rows('Pipeline',['Start','D3','R1','R2','R3','D6'])))
    lines.append(f"raw 禁用光学目录，平均有 {nice(group('Raw','raw','unpriced_routes'))} 条缺少完整价格。Start 至 D6 只沿同种子零交叉分支继续。A3 平均比历史库 1,778 次多 {nice(d6-1778)} 次，差 {pct(d6,1778)}%。相距理论下界 1,618 次为 {nice(d6-1618)} 次。")
    header('B　分层策略')
    t(['分层','拓扑分数','首解交叉','优化后交叉','匹配主体层条数','零交叉首解升降','同预算优化后升降'],[[a]+[nice(group(g,a,k))for g,k in [('B','final_score'),('B_initial','crossings'),('B','crossings'),('B','body_matches'),('B_zero','transitions'),('B_zero_post','transitions')]]for a in ('B0','B1','B2','B3')])
    ph=['配对差','n','均值','95% 区间','低/平/高']
    t(ph,[contrast(g,'B3-'+a,k,n+'，退火减'+b)for g,k,n in [('B','crossings','允许交叉数'),('B_zero_post','transitions','零交叉升降数')]for a,b in [('B0','对称'),('B1','等负载随机'),('B2','贪心')]])
    extra={(z['arm'],z['metric']):z['mean'] for z in rows(src/'Crossing_angle_stats.csv') if z['stage']=='final'}
    t(['分层','小于 10°','小于 20°','单臂均损 dB','交叉均损 dB/通道'],[[a]+[nice(extra.get((a,m)),2 if m.startswith('events')else 6)for m in ['events_lt10','events_lt20','mean_charge_per_arm_db','mean_crossing_db']]for a in ('B0','B1','B2','B3')])
    header('C　几何因素')
    t(['组','有效板','交叉','升降','总长 m','均损 dB','短 S','倾斜双弧','穿弯坡道'],board_rows('C',C_REF,['crossings','transitions','length_m','mean_loss_db','short_s','inclined','through']))
    t(['场景','仅常规','加短 S','加转向升降','两者均开','短 S 主效应','转向升降主效应','交互'],[[name]+[nice(group(g,p+str(i),k))for i in range(4)]+[nice(P.get((g,f,k),{}).get('mean'))for f in ['factor_1','factor_2','interaction']]for g,p,k,name in [('C','C','crossings','允许交叉数'),('C','C','transitions','允许交叉时升降'),('C_zero','C','transitions','零交叉首解升降'),('C_zero_post','C','transitions','零交叉后续升降'),('C_local','L','transitions','固定障碍并入整板后升降')]])
    t(ph,[contrast(g,c,k,n+'，'+label)for g,k,n in [('C','crossings','交叉'),('C_zero_post','transitions','后续升降'),('C_local','transitions','局部升降')]for c,label in [('factor_1','短 S'),('factor_2','转向升降'),('interaction','交互')]])
    t(['局部转角组','启用','单窗可改数','合并成功数','全板升降','全板均损 dB','未定价通道'],[[a,v]+[nice(group('C_window',a,k),6 if k=='mean_loss_db'else 2)for k in ('isolated_reduction','accepted','transitions','mean_loss_db','unpriced_routes')]for a,v in zip(WINDOWS,['常规','仅倾斜','仅穿弯','两者均开'])])
    usage=rows(src/'Module_exposure.csv')
    t(['几何组','类型','生成/板','调用/板','可行或软占用/板','安装/板','最终线路/板'],[[a,b]+[nice(mean(float(x[k])for x in rx)) for k in ['generated','tickets','feasible_or_soft','installed','retained_routes']] for a,banks in [('C1',['short_s']),('C2',['inclined','through']),('C3',['short_s','inclined','through'])]for b in banks for rx in [[x for x in usage if x['run_id'].endswith('/'+a)and x['family']==b]]if rx])
    header('D-I　同起点联合重布线')
    start=avg('Pipeline','Start','transitions')
    t(['组','投影','联合','DP 次数','被动修复调用','升降','相对首解减少','均损 dB','内核 s'],[[a,'可变'if i>=2 else'固定','开'if i%2 else'关',nice(group('D_I',a,'post_dp'),0),nice(group('D_I',a,'post_repairs')),nice(group('D_I',a,'transitions')),nice(start-avg('D_I',a,'transitions')),nice(group('D_I',a,'mean_loss_db'),6),nice(group('D_I',a,'kernel_s'))]for i,a in enumerate(DI)])
    t(ph,[contrast('D_I',a,'transitions',b)for a,b in [('D1-D0','固定投影，联合减单路'),('D3-D2','可变投影，联合减单路'),('D2-D0','单路，可变减固定'),('D3-D1','联合，可变减固定'),('D3-D0','组合减基线'),('factor_1','多路线主效应'),('factor_2','平面可变主效应'),('interaction','交互')]])
    header('D-II　同一候选域内改变目标')
    dhead=['目标','板数','升降','总长 m','均损 dB','中位 dB','P95 dB','P99 dB','峰值 dB','>1 dB','>1.5 dB']
    for scope,h in [('D_II_new','本轮逐种子新库'),('D_II_frozen','历史冻结库'),('D_II_geometric','移除光学 DP 独有候选的子库')]:
        lines+=['### '+h,'']
        t(dhead,board_rows(scope,DII,['transitions','length_m','mean_loss_db','median_loss_db','p95_loss_db','p99_loss_db','max_loss_db','above_1_db','above_1_5_db']))
    t(ph,[contrast(s,c,k,a+' '+c+' '+u,m=m,d=4)for s,a in [('D_II_new','新库'),('D_II_frozen','冻结库'),('D_II_geometric','子库')] for c,k,u,m in [('D6-D5','length_m','总长 m',1),('D6-D5','mean_loss_db','均损 mdB',1000),('D6-D5t','mean_loss_db','均损 mdB',1000),('D7-D6','max_loss_db','峰值 mdB',1000)]])
    t(['D6−D5，mdB/通道','传播','平面','垂向','空间','交叉','合计'],[[a]+[nice(P.get((s,'D6-D5',j),{}).get('mean'),5,1000) for j in ['mean_propagation_db','mean_planar_db','mean_vertical_db','mean_spatial_db','mean_crossing_db','mean_loss_db']] for s,a in [('D_II_new','新库'),('D_II_frozen','冻结库'),('D_II_geometric','子库')]])
    z=[r for r in rows(src/'Selection_sensitivity.csv')if r['contrast']=='D6-D5']
    t(['D6−D5','降损条数','持平','增损','共享器件下界 mdB','共享上界 mdB','独立下界 mdB','独立上界 mdB'],[[r['seed']or'冻结库',r['lower'],r['same'],r['higher']]+[nice(r[k],3,1000)for k in ('shared_lower_db','shared_upper_db','independent_lower_db','independent_upper_db')] for r in z if r['domain']in ('new','frozen')])
    header('结果边界')
    runs=rows(src/'Task_index.csv');err=[x for x in runs if x['status']!='ok']
    t(['正式任务','成功','其他状态','四组共同配对种子','独立冻结库'],[[len(runs),len(runs)-len(err),len(err),len(meta['paired_A']),1]])
    if err:t(['正式任务','状态','目录'],[[x['task'],x['status'],x['report']]for x in err])
    lines+=['155921 的 L0 有一对候选间距未决。纯几何子库中，8854 的 D7 峰值与求解上限不一致，155921 和 205019 的 D6 返回不可行。未完成的后续目标记为缺失，保留已通过的在先目标。新库及冻结库的 D4、D5、D6、D7 和 D5t 均完整。','']
    lines+=['整板均值按种子计算。最大损耗列取各板最大值的均值。负差值代表前项较低，短 S 和转向升降的主效应在另一因素的两个水平上等权平均。交互为 11−10−01+00。区间为未作多重校正的种子配对 t 区间。器件上下包络单列，不能作为制造误差或实测置信界。','',
             '所有升降最优值限于各库及其冲突矩阵。缺价为空，缺线及未通过几何验收的布局不参加整板目标均值。额外长预算分支已暂停，未计入 A 至 D。','',
             '[完整工作簿](../09_Origin_Data/Fig5_Origin_Data.xlsx) · [配对统计](../09_Origin_Data/Statistical_summary.xlsx) · [最终方案](../09_Origin_Data/Final/Final_results.xlsx) · [逐次结果](../09_Origin_Data/All_runs.csv) · [结果索引](../README.md)']
    atomic(out/'FINAL_REPORT.md',('\n'.join(lines)+'\n').encode('utf8'))
    print(rel(out/'FINAL_REPORT.md'))
