"""Build the Chinese diagnostic note directly from validated per-board data."""
from replay import *
from collections import Counter
import statistics as st

def main():
    data=rows(BASE/'replay_boards.csv')
    hist={r['arm']:r for r in data if r['arm'].startswith('HIST_')}
    seeds={(r['arm'],r['order_seed']):r for r in data if r['order_seed']}
    def num(a,k='crossings'):
        return st.mean(float(seeds[a,str(s)][k]) for s in SEEDS)
    def fmt(a,k='crossings',d=1):
        return f'{num(a,k):.{d}f}'
    def cnt(a,k='crossings'):
        return int(seeds[a,'11'][k])
    def h(a,k='crossings'):
        return int(hist['HIST_'+a][k])
    details=rows(BASE/'u_diagnostic.csv')
    require(len(details)==40 and len(seeds)==60 and len(hist)==3,'incomplete')
    A=['B3','C1','COLD_T','COLD_S','E5_T','E5_S']
    msg=[]
    def say(*xs):msg.extend(xs)
    gap=num('B3')-h('E5')
    x=num('B3')-num('E5_T')
    y=num('E5_T')-num('E5_S')
    z=num('E5_S')-h('E5')
    say('# Fig. 5 分层性能差距专项诊断','',
    f'上轮 B3 十种子平均 {fmt("B3")} 次交叉，历史 E5 是单张 {h("E5")} 次。将 E5 的主体高度作为输入交给上轮传统后端，均值变成 **{fmt("E5_T")}**。沿用相同输入再允许短 S 后，均值为 **{fmt("E5_S")}**。更换标签和放开短 S 均改变了结果，余下差距还包括同边回返的排布、其他平面路径与修复策略。','',
    '## 一、固定了什么','',
    '本次仅作诊断重放，没有另跑模拟退火。Cold_OFF、Cold_ON 与 E5 的原始几何按 route_id 一一对应原始 1024 路表，检查源端、目标端、类型、起止高度、实际中间平台和 target_z_mm。无升降取唯一平台，两次升降取中间平台。按 z 换算 20 个实际高度，避免把身份层号或历史 21 层字符串当作物理高度。Cold_OFF 与 Cold_ON 的 1024 个标签完全相同，E5 相对它们改变 573 个，368 条同边 U 的高度不变。','',
    '固定输入来自两张历史板。COLD 表示 12338 次的冷启动结果，E5 表示 3275 次、原始 experiment 标明 E3_family_pure_sa_seed11 的最终文件。八个专用同边组或专用高度的影响已包含在历史输入中。本次在求解过程中不锁任何通道。上轮的救援逻辑在指定高度无可行候选时允许改高，故输入固定不代表输出高度严格固定。','',
    '配对运行 11、8854、1144、261、51、104729、130363、155921、181081、205019。11 先试运行，各臂独立验收通过后再跑余下九个。每个数控制通道路由顺序、候选抽样、救援高度顺序和改进顺序。历史标签的每一臂只有一套分层输入，不能计作十次独立模拟退火。B3 与 C1 复用上轮各自十组原始输出，同号种子还会改变其上游分层。','',
    'T 保留上一轮传统正交构型，S 另允许短双圆弧。新重放的 40 块板都用原 02_Router/permitted.py、同一连接表、原 T/S 候选库、同一组物理参数与后验损耗模型。每次 10240 次候选调用。对导出几何运行 06_Validation/verify.py，要求 1024 路、2048 端口、零违规、零未决。再对 40 张新板、上轮 20 张参考板和 3 张历史板逐路核对交叉、长度与升降。板上有合法同层交叉时，全局最小间距为 0，不能将排除合法交叉后的净距当成全局最小。','',
    '## 二、相同后端的标签对照','',
    '|臂|种子 11 交叉|十次交叉均值 ± 样本标准差|交叉对|总长 m|升降|标签保持数|短 S 数|',
    '|---|---:|---:|---:|---:|---:|---:|---:|')
    for a in A:
        sd=st.stdev(float(seeds[a,str(s)]['crossings']) for s in SEEDS)
        say(f'|{a}|{cnt(a)}|{fmt(a)} ± {sd:.1f}|{fmt(a,"crossing_pairs")}|{fmt(a,"length_m",4)}|{fmt(a,"transitions")}|{fmt(a,"retained")}|{fmt(a,"short_s")}|')
    say('','B3 与 C1 分别对应上轮 SA 标签输入的 T 与 S。除了种子 11 单列和标准差，表内均为十次均值。历史单板 Cold_OFF、Cold_ON、E5 的交叉依次为 14233、12338、3275。Cold_ON 有 18 路在当前损耗表中缺少定价，不报告其全板平均损耗。','',
    f'按 B3 → E5_T → E5_S → 历史 E5 顺序，{gap:.1f} 次差距可做算术拆分。替换输入标签减少 {x:.1f}，再增加短 S 减少 {y:.1f}，还余 {z:.1f}。另一顺序 B3 → C1 → E5_S 先减少 {num("B3")-num("C1"):.1f}，再减少 {num("C1")-num("E5_S"):.1f}。两种次序给出的分量不完全一致，不能将这些数字当成相互独立的贡献率。','',
    f'在相同后端从 COLD 换成 E5，T 下平均减少 {num("COLD_T")-num("E5_T"):.1f}，S 下减少 {num("COLD_S")-num("E5_S"):.1f}。两份输入同时反映历史优化后分层、层负载和最终修复。此差值仅描述输入方案切换。B3 每层输入负载为 48 或 52，E5 为 16 至 100，不能据此估算单独更换退火算法的收益。','',
    '## 三、为何预测值很低而实际交叉很高','',
    '上轮 02_Router/layers.py 的 graph 对边界端点严格交错的无序通道对赋 1，且仅在二者标签相等时计入能量。一个非交错通道对可能因多次正交绕行发生多个交叉，这些事件在该预测图中没有边。救援改高也会改变冲突集合。全部诊断臂同时计算输入层图与实用层图，均仅作同口径复核，没有将其误作历史优化器当时的目标函数。','',
    '|臂|输入图冲突对|实用层图冲突对|实际事件|端点不交错的事件|涉及改高通道的事件|同一对的额外交叉|',
    '|---|---:|---:|---:|---:|---:|---:|')
    for a in A:
        say(f'|{a}|{fmt(a,"input_graph_pairs")}|{fmt(a,"post_graph_pairs")}|{fmt(a)}|{fmt(a,"nonalternating_events")}|{fmt(a,"incident_to_height_change")}|{fmt(a,"duplicate_events")}|')
    say('',
    f'上轮 B3 的实际事件有 {100*num("B3","nonalternating_events")/num("B3"):.2f}% 落在端点不交错的通道对上。两端口拓扑没有覆盖这些平面绕行造成的交叉。B3 换为 E5_T 后，涉及同边通道的事件平均减少 {num("B3","U_incident_events")-num("E5_T","U_incident_events"):.1f} 次，邻×邻减少 {num("B3","AA")-num("E5_T","AA"):.1f} 次，对×对反而增加 {num("E5_T","OO")-num("B3","OO"):.1f} 次。总长度增加 {num("E5_T","length_m")-num("B3","length_m"):.4f} m，升降增加 {num("E5_T","transitions")-num("B3","transitions"):.1f} 次。这些变化显示分层和后端候选之间存在耦合。','',
    f'种子 11 中 B3 预测 {cnt("B3","input_graph_pairs")} 对，E5 输入预测 {cnt("E5_T","input_graph_pairs")} 对。实际 T 分别有 {cnt("B3")} 和 {cnt("E5_T")} 个事件。按拓扑代理目标排序会给出相反偏好。上表“端点不交错”“涉及改高”“额外交叉”之间可以重叠，不能相加。','',
    '### 按波导类型分摊种子 11 的交叉事件','',
    '|臂|邻×邻|邻×对|邻×同|对×对|对×同|同×同|合计|',
    '|---|---:|---:|---:|---:|---:|---:|---:|')
    for a in [*A,'HIST_E5']:
        r=hist[a] if a in hist else seeds[a,'11']
        say('|'+a+'|'+'|'.join(r[k] for k in ['AA','AO','AU','OO','OU','UU','crossings'])+'|')
    say('',
    f'种子 11 的 E5_S 超过历史 {cnt("E5_S")-h("E5")} 个事件。其中同×同 {cnt("E5_S","UU")}，邻×邻多 {cnt("E5_S","AA")-h("E5","AA")}，对×对多 {cnt("E5_S","OO")-h("E5","OO")}，跨类型多 {cnt("E5_S","cross_relation_events")}。仅 {cnt("E5_S","incident_to_height_change")} 个事件涉及改变输出高度的通道，不能只用改高解释差额。','',
    '## 四、同边 U 能力验证','',
    '历史实现位于 OpticalWaveguideRouter2D/four_side_1024/fanout1024。coldstart20/model20.py 的 MANUAL_GROUP_SPECS 固定八组。reheight21/run21.py 的 _route_all_layers 调 layer2d.py 的 route_all_layers。_task_difficulty 使同边组按端口间隔从小到大处理，_same_side_specs 从浅至深枚举 R15 双四分之一圆弧 U 臂，_candidate_phase 决定深度阶梯相位。上轮 03_Geometry/orthogonal.py 的 conventional 对同边使用通用固定或随机深度，02_Router/permitted.py 按种子打乱所有路，未恢复该组内嵌套顺序。','',
    '冷启动 03_fanout_and_xy/run_initial_20h/run.log 的第 89、156、223 行记录 seed=0、budget=600 时均只布通 1021 路。第 291–296 行记录 seed=1、budget=1200 后布通 1024 路，1848 次升降。该预算按单个任务的尝试计上限，与上轮每板 10240 次候选调用的计数单位不同。最终顺序种子 1 对应阶梯相位 0.37。','',
    'port_u.py 只读原始连接的端口标识。在本板上用端口所在边、行、两个连接器编号之和是否为 17 即可恢复八组。对同组同边，取被本区间完全包含的区间数 k。历史着陆深度为 0.25 + √(Δz × (60 − Δz)) mm，Δz 是高度差绝对值。设 L = 135 − 着陆深度 − 10⁻⁶ mm，阶距为 L / ceil(L / 1.5)。k 为 0 时着陆后直接转弯，否则从端口量至第一圆弧的单臂长度为着陆深度加 (k + 0.37) 倍阶距，新增段按历史实现取小数点后九位。这是固定连接表上的确定性重建，不能外推为任意连接表的自动分层算法。','',
    f'对照 3 × 368 条历史原始几何，全部同边高度一致，两端臂长最大误差 {max(float(r["max_error_mm"]) for r in rows(BASE/"port_u_reconstruction.csv")):.4g} mm。离线诊断只替换仍在原历史高度的同边回返的等臂长度，保留上轮 0.10 mm 引线、实用层、垂向过渡位置和其他通道。无新增候选搜索。每份替换后几何均另行验收，失败组保留失败记录。','',
    '|输入|通过数/总数|替换同边条数范围|通过组原交叉均值|通过组替换后均值|通过组减少均值|通过组长度变化 m|',
    '|---|---:|---:|---:|---:|---:|---:|')
    urows=[]
    for arm in ARMS:
        pool=[r for r in details if r['arm']==arm]
        valid=[r for r in pool if r['passed']=='True']
        n=[int(r['replaced_U']) for r in pool]
        def avg(k):
            return st.mean(float(r[k]) for r in valid) if valid else None
        urows.append(dict(arm=arm,requested=len(pool),valid=len(valid),min_changed=min(n),max_changed=max(n),before_crossings=avg('before_crossings'),after_crossings=avg('after_crossings'),events_removed=avg('events_removed'),length_delta_m=avg('after_length_m')-avg('before_length_m') if valid else None))
        say(f'|{arm}|{len(valid)}/{len(pool)}|{min(n)}–{max(n)}|'+(f'{avg("before_crossings"):.1f}|{avg("after_crossings"):.1f}|{avg("events_removed"):.1f}|{avg("after_length_m")-avg("before_length_m"):+.4f}|' if valid else '—|—|—|—|'))
    table(BASE/'u_effects.csv',urows)
    failed=[r for r in details if r['passed']!='True']
    say('')
    if failed:
        reasons=Counter()
        for r in failed:
            p=BASE/'u_diagnostic'/r['seed']/r['arm']/'validation.json'
            v=read(p)
            reasons.update([str((v.get('problem_examples') or [{}])[0].get('reason',v.get('error','间距或窗口违规')))])
        say(f'共有 {len(failed)} 张未通过，首条失败原因按板计为 '+ '、'.join(f'{k} {v}' for k,v in reasons.items())+'。表内均值仅描述通过子集，不能推断全部种子都可行。')
    else:say('全部 40 张离线替换均通过。')
    from u_conflicts import classify
    migrations,pairs=classify()
    say('',
        f'在 {sum(r["explicit_blocker_pairs"]>0 for r in migrations)} 张板上，严格 D56 检查直接报告 {len(pairs)} 个按板去重的阻塞通道对。其中 {sum(r["incident_to_change"] for r in pairs)} 对涉及救援后改高的通道，{sum(r["incident_to_non_U_entry"] for r in pairs)} 对涉及进入同边专用高度的非同边通道，{sum(r["incident_to_U_reassignment"] for r in pairs)} 对涉及已改高的同边通道。仅统计带阻塞对象标识的原始检查结果，不累计后续衍生的未匹配交叉与间距告警。详见 u_d56_pairs.csv 和 u_migrations.csv。','')
    pilot=next(r for r in details if r['arm']=='E5_S' and r['seed']=='11')
    if pilot['passed']=='True':
        say(f'先导顺序 11 的 E5_S 通过验收，交叉从 {pilot["before_crossings"]} 降至 {pilot["after_crossings"]}，总长增加 {float(pilot["after_length_m"])-float(pilot["before_length_m"]):.4f} m，升降次数不变。此例说明嵌套回返能在固定条件下消除同边间交叉，也可能增加总长。','')
    say('已通过组逐一核对未涉及同边的交叉事件坐标与高度，均未改变。该结果只识别固定布局条件下同边几何的作用。它包含历史端口分组先验，不能把它作为 Fig. 5(c) 新增紧凑回返的独立消融。','',
    '## 五、候选机会和证据边界','',
    '逐路比对候选库确认 T 的 30660 条普通候选按原顺序留在 S 中，S 另外增加 6136 条短 S。每条波导的首次两次普通候选试探保留。同一预算下的实际调用仍有挤占。下表按 route_id 与候选编号组合去重，不把同一构型改高后重复试探算成新的平面构型。','',
    '|臂|普通调用|短 S 调用|普通构型去重数|救援调用|',
    '|---|---:|---:|---:|---:|')
    for a in A:say(f'|{a}|{fmt(a,"ordinary_trials")}|{fmt(a,"short_s_trials")}|{fmt(a,"ordinary_distinct_route_key")}|{fmt(a,"rescue_trials")}|')
    say('',
    '因此，T/S 对照识别的是固定预算下开放新候选并沿用同一抽样机制的净变化。若要识别保留全部旧试探机会之外的增量收益，还需额外的嵌套调用清单或独立预算辅助组。标签替换对照只改变后端输入，不能把多个历史先验拆成单一算法收益。同边离线替换只改变已定高度下的平面几何。历史 3275 仅作单板参考。正式结论应使用同一组可动通道、同一层容量和同一后端的多种子重算。','',
    '复现命令、逐路记录及 CSV 定义见 [README.md](README.md)。报告中的数字仅在显示时舍入，逐板原始数据见 [replay_boards.csv](replay_boards.csv)，配对差值见 [replay_pairs.csv](replay_pairs.csv)，同边替换验收见 [u_diagnostic.csv](u_diagnostic.csv)。')
    atomic(BASE/'标签迁移专项报告.md',('\n'.join(msg)+'\n').encode('utf-8'))
if __name__=='__main__':main()



