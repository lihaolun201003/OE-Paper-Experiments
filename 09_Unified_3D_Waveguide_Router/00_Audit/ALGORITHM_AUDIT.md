# 三维波导布线算法审查

本次审查在新程序首次构建前完成。所有数值在这里都是历史证据，实验统计由新程序另行产生。目录以 Graduation Project 为起点。下文 E 代表 OE-Paper-Experiments/08_补充实验与核验，T 代表 work/1130-report-materials/experiments，N 代表 work/11.9-second-report-all-work/experiments，R 代表 tmp/oe_audit_1228/1217/experiments，H 代表 experiments，F 代表 OpticalWaveguideRouter2D/four_side_1024，S 代表 OE_Paper/Revision_03/03_Supplementary/Supporting_Data。

## 读取范围与版本

- [代码定位](source_fingerprints.csv)列出 86 个关键文件的完整相对路径、SHA-256 和函数行号。另查本地 F、H、独立 LOSS_AWARE_NATIVE_3D_ROUTING_1024、RSoft 2026 快照与工作区历史分支。本机 1217-report-materials 当前检出内容不全，采用 R 的主分支快照，并和远端对象比对。早期 Native3D 的 multinet/reroute.py 存在本地，而远端该地址返回 404。未用这份本地代码声称远端已发布。
- [远程提交](remote_commits.json)与 [Git 对象抽查](git_blob_checks.csv)覆盖所列七库。核对 11.9 的 0e927d89 和后续 833a009b，1130 的 8c753955，1217 的 3f4c4e45，实验库 254458e3 的源码和数据。SHA-1 对象按 Git blob 格式核对，LF 表示只需换行归一。论文远程 02_Figures 与本机版本分目录，故以正式连接表及 S 的冻结数据为准。历史文件的访问均为只读，GitHub 未写入。
- 阅读 01 的全局证据链、02 的 18 张表、03 的 430 条别名、04 的失败记录、05 中旧面板定义、06 的 1,805 条记录、07 中论证边界以及 08 下的源码、进度、轨迹和存档。详见 [映射表核验](mapping_checks.json)。05 的旧面板方案不等于本次 A–D 设计。按路径和预期摘要去重，1,231 个引用中 1,128 个原位吻合，97 个在 119 与 1217 快照吻合，3 个在 Revision_01 迁移后吻合。[其余 3 个](remapped_evidence.csv)是旧 Fig02_05 追溯文档及阶段表，未用来生成或证明结果。未在旧位置创建替代文件。
- [连接表核对](netlist_comparison.csv)表明主 CSV、S/connections.csv 与 E/P0/input 原始字节相同。唯一指定 SHA-256 为 a4c9333742e46dbd3531b35ede0aa411c493515a2e57c33f8c30af06224f5dd1。上一层 inputs 的同名表只共享 76 对端口。E/P0/raw.py 用连接器序号 c、列 j 算 5.625+9(c−1)+0.25(j−1) mm，端口按边界法向进出。行 1 在 25 µm，行 2 在 525 µm。平板厚度坐标 −350 至 650 µm，平台在两侧各留 25 µm。旧 21 高度、700 µm 步高和早期损耗表全部隔离。

## 哪些调用真正发生过

1. AutoRouter-decompiled 的 problem_graph.py 与 Native3D 的有限图、A* 和占用模块给出早期对象与搜索思路。N 中的 non_c4_crossing_opt_1024/code/assign_opt.py 以方向测试算弦交图，再对族内分组扰动。N 的 native_3d_joint_opt_1024/code/joint_reroute.py 另有阻塞与二次绕行。它们不能直接替代 20 高度动态规划。
2. T/COLD_START_20_HEIGHT_1024/code_snapshot/coldstart20/run_nonc4.py 从 experiment_e3 调 plan_structured，将 plan 与 allocation 交给 run_standard，随后 select_best 检查完整性。E/Alignment/run.py 对 656 条异侧线的六族做等负载置乱，368 条同侧沿用旧分组。种子 11 的 2,273 条同色冲突边对应 2,774 个交叉路对、3,275 个事件。种子 23、37 曾缺路。E5 与通过筛选的种子 11 是同一布局。退火确实改变了该分支几何。后续 G 阶段改变投影与高度，旧标签不是最终路径的固定约束。
3. F/fanout1024/layer2d.py 先过滤 spec，再识别真实连续反向圆弧。被直线隔开的反向转弯、同圆拆段与竖直双弧都不等于平面短 S。E/ArcCut 核对的是相同转换起点下的最后完整事务。R/variable_bend_radius_1024/02_engine/vbr/router.py 的 score_of 同时用交叉、角度、长度、转角、半径与占用。V 冻结高度策略并未直接最小化预测损耗。
4. H/zero_crossing_1024/reproduce.py 调 paths.prepare('jitter5')，paths.py 读取 G4 的几何，再由 weave.cpp 排高度。首个零值 9,446，后处理 8,204。它继承了几何背景，V 并非直接父输入。H/direct_8204/board.py 的原生入口会读取 8,204 次整板，重建投影后调用 turns/turns.py 局部替换。A 窗口中 2,188、2,183、2,171、2,170 是常规、仅倾斜、仅穿弯、两者可用。2,177 是达到指定目标的另一选择。不是四段串行优化。
5. H/ten_ideas_1024/corridor/bands.cpp 计算高度禁区与真实双弧跨度。H/optimize_1024/search.cpp 的 propose 以弧长格点及层号为状态，代价含次数、行程、长度与临时冲突价。chain.cpp 的 settle 在腾挪失败后恢复旧线路与索引。duo、pivot、finish、merge 等生成不同板，geometry.py 的 BASE、existing、direct.json 和 rebuild.py 的 parent 说明这一支包含父解及预制走法。merge 将多个平台间的升降合为连续转弯坡，须重新验切向、单调性和三维半径。
6. H/optimize_1024/master/solve.py 对整路 JSON 去重，每连接选一条，禁用有实际碰撞见证的候选配对。原结果含 24 张输入板、9,427 个选项、62,871 份互斥、逐路独立下界 1,723 和库内已证明下界及可行值 1,778。输入 00 已有 1,778 次。O0 是几何代表，非最短长度保证。1,618 来自端口次序和曲率对同高路数的理论上限，二者相差 160。E/Library/replay.py 与 check_selection.py 分别从证书重选、从器件重计。该库不是 E/P0 的冷启动后续，不能从旧标签的存在推断退火造成 1,778。
7. E/P0/raw.py 的 prepare 给零个历史几何段，从 CSV 生成新投影，同侧用区间 DP 选 208 条不交替回折。router.cpp 先硬约束插入，失败后软试探并逐出阻塞路。它没有读取历史退火标签。E/P1/factorial.cpp 在首解上控制变投影、联合提交与真实 DP 额度。P0 的 2,781、2,792、2,834 仅用于回归。此分支可以独立重建，优先复用。
8. R/LOSS_AWARE_NATIVE_3D_ROUTING_1024/proxy.py 是加权弦图搜索，experiment.py 的 gain 才对固定可选改路的增量接受起作用。其成本版本及域外代价不能沿用。R/RSoft_CROSSING_ANGLE_CONVERGENCE 给出角度校核背景。R/RSoft_SPATIAL_BEND_LOSS_AND_OPTIMAL_ROUTING_1024/scripts/opt_problem.py、opt_solve.py 接入名义器件基模价格，O1 与 O2 的整路选择实际受损耗控制。RSoft_2026_GPU_COMPLETE_OPTICAL_VALIDATION_1024 是暂停的 v4 复核，不能据此替换正式 v3。没有重新跑电磁求解。
9. S/device_library.csv.gz 有 13,414 个连续平面弧组、10 个垂向项、173 个空间器件。700 µm 垂向条目不在本轮工艺域。S/crossing_nodes.csv 每种接收口径 75 个节点，5° 至 90° 线性插值，每次交叉计入两臂。平面按相同曲率合并、首弧正向规范化，弧长和曲率分别保留 9 和 12 位。组合器件只收一次超额损耗，另按全长收传播项。存在保守计价、未收敛及未分辨项。对任意新形状外推会悄悄改变模型，故要求已登记器件或明确标记未计价。若将器件按刚体变换放置，还需验证逐段长度与随动标架曲率，并区分原 JSON 摘要直查和几何等价复用。
10. 几何验收取 E/P0/check.py 的独立端口公式、master/solve.py 的 expand/profile、spatial/audit.py 的半径与极值检查和 certify.py 的弓高界。旧 Warm 核验会读原板以核实 manual_group，该字段不是连接表身份，统一系统从原始端口独立核对全部物理身份。允许交叉对照还要用 F/d56/index.py 的严格局部窗口和 S/curve_metrics.py 的解析计数，不能用零交叉裁定全盘替代。

## 复用边界

[模块映射](module_map.csv)标记直接复用、调整及只作参照的代码。冷启动输入与历史库分离，物理器件数据不携带整路选解。优化器仅使用候选及临时状态，验收从导出的解析曲线和原表重新开始。早期报告的历史平均损耗存在版本差异，统一复算只使用 v3 基模接收。实验结论在运行后另行记录。
