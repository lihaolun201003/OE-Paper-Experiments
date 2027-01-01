# 统一程序与数据字段

[运行入口](../run.py) · [复现命令](../README.md) · [预算及种子](../08_Results/formal/protocol.json) · [任务依赖](../08_Results/formal/tasks.json) · [源码快照](../08_Results/formal/source.zip)

## 冷启动数据流

| 阶段 | 实现 | 输入和输出 |
|---|---|---|
| 输入 | [netlist.py](../02_Router/netlist.py)、[returns.py](../02_Router/returns.py) | 校验原始配对 SHA-256。端口边坐标为 5.625 + 9(c−1) + 0.25(j−1) mm，行决定接口高度。以端点区间动态规划选取 208 条不交错回线并按嵌套深度分配半径。固定 208 条，其余 816 条参与调度 |
| 分层 | [layers.py](../02_Router/layers.py) | 在周长坐标上按端点严格交错建 179,308 条无向边，目标为同标签边数。输出 labels.csv、labels.in、assignment.json、history.csv.gz |
| 投影 | [catalogue.py](../03_Geometry/catalogue.py)、[devices.py](../03_Geometry/devices.py)、[enrich.py](../03_Geometry/enrich.py) | 以端口位置和切向闭合投影，保存 catalog.bin 与 bodies.jsonl.gz。缓存按输入、开关、候选限额和内容摘要绑定 |
| 占用与搜索 | [kernel.cpp](../02_Router/kernel.cpp)、[advanced.hpp](../02_Router/advanced.hpp) | 输入投影、分层、障碍和可选的上游排程。输出 initial.moves、final.moves、evaluations.csv、transactions.csv、progress.csv |
| 整路候选 | [fresh.py](../04_Optimization/fresh.py) | 合并同一个种子的五张零交叉板与两个固定障碍候选池。按连接号和整路几何摘要去重，保存每列来源。包围盒筛选后对异路段连续判距，记录冲突见证 |
| 选路 | [select_routes.py](../04_Optimization/select_routes.py) | options.csv.gz、geometries.json.gz、edges.csv.gz、incidence.npz 是一套不可分割的候选域。每个目标输出 chosen.csv、solver.json、routes.json |
| 验收 | [verify.py](../06_Validation/verify.py)、[continuous.py](../06_Validation/continuous.py)、[model.py](../05_Optical_Model/model.py) | 从原始连接表独立恢复接口，解析导出的真实曲线。记录 validation.json、channels.csv、events.csv。未定价字段留空 |

## 分层和几何

对称组按 256 个四重旋转轨道分配主体层。随机组在同一接口族内置乱，贪心组将高冲突度节点优先放入新增冲突最少的有余量层，平手优先剩余容量较大者。SA 从同种子随机组开始，交换同族异标签的两个节点。四种方法保持每族每层负载不变。定义 E 为所有拓扑边两端标签相同的指示量之和，接受概率为 min(1, exp(−ΔE/T))。温度随 60,000 次交换从 6 按几何级数下降至 0.03，输出最优历史标签。固定主体高度尝试直接使用该层，允许交叉和零交叉构造使用层优先级与偏离代价。label_retention.csv 逐路记录最终最长水平段与分配层是否一致。

| 开关 | 约束含义 |
|---|---|
| conventional | 常规切线和水平圆弧 |
| short_s | 平面内反向相切双弧，可与普通垂向双弧独立开关 |
| vertical | 直线承载的常规垂向双弧，净高 h 的水平跨度为 √(4Rh−h²) |
| inclined、through | 倾斜双弧与连续穿弯坡道，各按整体空间段计价 |
| variable_radius | 附加的可变半径投影搜索，正式对照全关。固定回线的嵌套半径规则始终相同 |
| calibrated | 限定可计价的平面弯曲与登记空间器件。raw 在构造时禁用光学目录 |
| move_xy、joint | 允许改变投影、允许移除并修复被阻塞线路 |
| loss_aware、objective | 启用损耗参与的固定窗口候选与整路选择，可取 D4、D5、D5t、D6、D7 |

几何内核在投影上按约 0.286 mm 离散沿程位置，状态由位置与 20 个高度之一构成。水平保持、1 至 9 层跨度的垂向升降及满足固定净高的空间器件构成转移，端面位置和切向固定。入板候选考虑标签偏离及占用，正式允许交叉分支仅接受严格窗口内的横穿，零交叉分支全程不作交叉豁免。沿程占用离散化仅服务于搜索，导出后仍对连续曲线独立验收。

D-I 以升降次数为主，等次数按 0.003 × 累积高度步数 + 0.008 × 三维长度毫米数比较。多线路允许暂时接受软占用，保存原排程、移除阻塞线路并连锁修复。全部受影响线路成功且目标满足接受条件才统一提交，否则恢复原排程。主线路和被动修复共用 16,320 次调用。R1 至 R3 最多涉及 6 条被动线路，升降数不得增加。等次数时允许几何次级代价在前 84% 预算内按逐步降至零的容许量波动。P2 和 P3 固定其余 1,023 路，沿相同投影分别生成按长度及垂向器件附加损耗计价的方案。垂向光学方案的次级代价为 0.25 × (0.005 × 弧长增量毫米数 + 器件附加损耗 dB)。候选发现与整路目标分开记录。

## 整路选择与计价

对整路列 j 置二元变量 xⱼ。每条指定连接的列之和为 1，每对冲突列之和不超过 1。D4 只最小化升降次数，保留固定列序及指定求解器返回的第一个最优解。令所得预算为 T。D5 至 D7 都固定 T。D5 最小化总长，D6 最小化损耗之和，D7 对峰值上限二分后在可行最低峰值下最小化总损耗。D5t 额外固定 D5 的整数长度分数再优化损耗。每路长度与损耗分别以 10⁻⁹ mm 和 10⁻⁹ dB 计分，峰值候选用未舍入值。库内最优性仅涉及当前列集与冲突图。冻结历史库单独通过 [frozen.py](../04_Optimization/frozen.py) 读取，冷启动路径不依赖它。

1310 nm 模型采用 7 × 7 μm² 截面、芯层折射率 1.5065、包层折射率 1.5。每条线路预测基模损耗为 0.005 dB/mm × 三维弧长，加平面弯曲块、普通升降、整体空间器件和本臂各次交叉的附加损耗。刚体复用空间器件时要求旋转和平移后的局部几何与平行传输标架曲率序列相符。完整空间部件只计费一次。任何相关器件缺价时该线路及整板总损耗留空。W 组用几何窗口独立生成的未登记形状只用于几何结果。

## 数据口径

- 入口文件 [Experiment_map.csv](../09_Origin_Data/Experiment_map.csv) 的 scope、arm、seed 指向 [All_runs.csv](../09_Origin_Data/All_runs.csv) 的 run_id。多重别名共享同一板。原始文件位于 08_Results/formal 下与 run_id 相同的相对路径。
- [Per_channel_metrics.csv](../09_Origin_Data/Per_channel_metrics.csv) 与 [Loss_components.csv](../09_Origin_Data/Loss_components.csv) 按 run_id 和 route_id 对齐。板级长度为 m，单路长度为 mm，高度差或间距视列名为 μm 或 mm。损耗均为 dB。
- min_clearance_um 为交叉豁免窗口之外适用的最小距离，global_min_including_crossings_um 含合法交叉。非交叉同层水平段下限为 80 μm，其他适用异路下限为 50 μm。用解析曲线、弦误差包络和临界位置判别，未决数必须为 0。
- success_rate 为布通比例。passed 为整板几何验收状态。unpriced_routes 为无完整器件价格的通道数。unconverged 为模型中标记未收敛的器件出现次数。三者单列。
- runtime_s 为每条依赖链的累计计算秒数，各上游任务在同一链中计一次，D6 包括 D4 和 D6。kernel_s 为该阶段原生内核耗时，solver_s 为 MILP 耗时，validation_s 为终检耗时。并行调度的墙钟时间另见队列日志。
- 配对差值均为前一项减后一项。C 的因素 1 和 2 为短 S、转向升降。W 为倾斜、穿弯。D-I 为多线路、可变平面投影。交互项为 11−10−01+00。95% t 区间只按整板种子计算。
