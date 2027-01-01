# Optics Express Fig. 5　独立重设计实验

本目录从原始 1,024 路连接表出发。没有写入论文目录、旧实验或 GitHub，也没有生成论文图片。采用本机 09 的源文件、冻结器件数据和独立验证器，重新实现传统候选、允许交叉的求解过程、分组、预算控制和诊断。仅审计旧资料时需要父目录中的历史文件。

## 阅读顺序

1. [中文实验总结](中文实验总结.md) 和 [历史审计报告](audit/历史审计报告.md)。
2. [模块开关表](09_Origin_Data/Module_Switches.csv)、[配置](config.json)、[几何与物理边界](01_Inputs/physics.json)、[实际运行锁](08_Results/formal/core_lock.json)、[允许交叉分支运行锁](08_Results/formal/permitted_lock.json)。
3. [主比较](09_Origin_Data/Fig5a_Main_Comparison.csv)、[分层](09_Origin_Data/Fig5b_Layer_Assignment_Ablation.csv)、[分型几何](09_Origin_Data/Fig5c_Geometry_Ablation.csv)、[联合重布线](09_Origin_Data/Fig5d_Joint_Routing_Ablation.csv)。以 arm、seed、relation 为键。C 表先筛选 all、opposite、adjacent 或 same，同一次事件可能涉及两类。禁止把四组表拼起来作为独立样本。
4. [均值与标准差](09_Origin_Data/Group_Means.csv)、[种子配对](09_Origin_Data/Paired_By_Seed.csv)、[配对汇总](09_Origin_Data/Paired_Differences.csv)、[负载](09_Origin_Data/Layer_Loads.csv)、[退火采样](09_Origin_Data/Annealing_500.csv)、[逐板核验索引](09_Origin_Data/Validation_Index.csv)、[缺线优先复核](09_Origin_Data/Priority_Sensitivity.csv)。
5. [候选及结构检查](audit/gates_formal/)、[排除回退候选的局部对照](audit/gates_formal/W_filtered_summary.csv)、[高度 DP 固定障碍试验](diagnostics/formal/dp_summary.csv)、[分项机制](diagnostics/formal/)、[联合事务审计](spacing/D_checks/D_独立核查.md)、[三维分离见证](spacing/D_checks/D_高度分离见证.md)。
6. [无图 Excel](outputs/01a2cede-1c0e-7703-ac8b-84fb928d8152/Fig5_实验汇总.xlsx)。工作簿显示位数仅控制格式，复核时以逐板 CSV、JSON 的双精度值为准。

## 可执行入口

Windows 64 位 Python 3.10，依赖见 requirements.txt。随附本轮编译的 C++17 内核。若更换平台，设置 ZIG_EXE 或 CXX 指向可用编译器。使用未使用过的英数字实验名，避免写回正式数据。默认的 5 个工作进程可按可用内存调整。完整试跑仅使用开发种子 1909，D1–D4 缩短至 2,048 次，当前正式运行不含试跑。

```powershell
python -m pip install -r requirements.txt
python -B run.py demo01 all --pilot --workers 3
python -B run.py rerun01 all --workers 5
python -B diagnostics/priority.py rerun01
python -B diagnostics/dp_probe.py rerun01
python -B diagnostics/interaction.py rerun01 3
python -B diagnostics/interaction_priority.py rerun01
python -B diagnostics/mechanisms.py rerun01
python -B summarize.py rerun01 --out 08_Results/rerun01_tables
python -B audit/check_gates.py rerun01
python -B audit/check_gates.py rerun01 --boards --include-d
python -B audit/check_windows.py rerun01
```

分批执行可按 prep、zero、permit、windows 顺序替换 all。运行日志归档在 logs 目录。按 done.json 的逐文件摘要跳过已完成任务，输入、配置或代码有变动时请另取实验名。单独核验时在项目内使用新的输出目录。

```powershell
python -B 06_Validation/verify.py 08_Results/formal/8854/B3/routes.json --allow-crossings --out 08_Results/recheck_B3
python -B 06_Validation/verify.py 08_Results/formal/8854/D4/routes.json --out 08_Results/recheck_D4
python -B spacing/check.py 08_Results/formal --out spacing/independent --workers 3
```

独立验证器对部分板会输出 subset_only，返回码 2。间距批处理也会标出部分板。审计用版本的开发脚本及编译日志不参与路由。汇总表和工作簿的构建入口分别为 summarize.py 和 workbook/build.mjs，后者需可解析 @oai/artifact-tool 的 Node 环境。

## 目录与核验口径

- 08_Results/formal/shared 下每个几何库有逐路 catalog.csv、二进制 catalog.bin 及完整投影 bodies.jsonl.gz。投影键仅在本库和本线路内有效。每个种子四种分层各有 labels.csv、loads.csv 和 assignment.json。sa/history.csv.gz 保留所有 60,001 行，含初态。
- 各物理任务的 routes.json 保存完整三维曲线，channels.csv、events.csv、validation.json 来自导出后的独立解码。task.json 记录开关和来源，progress.csv 记录预算进展，evaluations.csv 是逐次求值，transactions.csv 记录重布动作。B、C 与 A2 保存 initial.json 和最终 routes_choices.csv。D 保留初态、终态调度与布线内核日志。W 只测试局部窗口，无合并整板。非豁免最小间距和半径的见证在 09_Origin_Data/witnesses。每板 1,024 个连接身份须与原始端口一致。
- 连接表只从 01_Inputs/connections.csv 读取。reconstructed_ports.csv 保留了旧版 208 个嵌套半径模板的资格标记，验证器仅用它判断半径例外。本次所有组都由 netlist.locks 返回空集合，分层和候选库的实际 locked 一律为 0。
- 允许交叉分支采用全曲线 D56，板上求值预算是通过端口及高度预筛的 10,240 个整路候选，含救援与失败，非 10,240 个独立几何，也非相同次数的底层相交函数。先比较目标层是否保留，再按事件、升降和长度择优。主体层无可行选项时同规则查找替代可达层。H 可在一次转弯中改变高度，额外平台是器件的一部分。普通路径只有端部基础升降。终检另从 CSV 恢复端口并逐对检查平面窗口、三维连续曲线、精确长度与损耗。
- D 的候选预算单位是给定 XY 和占用状态下的动态规划调用。无光学价格参与构造、接受或重排。A3 的 routing_s 为 D0 构造加 D4，D 表 routing_s 只列本阶段，routing_with_construction_s 含构造。均不含共享库生成、分层、独立验收。并发墙钟受其他进程影响，不能直接推断单核加速。
- geometry_feasible_rate 是通过当前障碍检验的整路候选占比。几何请求在进入板级检验前可能因端部直段或高度不合规被跳过，另列 prefilter_skips。passed 是整板终验标志。未通过板保留已布通数与原始文件，整板效应留空。分型长度为类型总长，mean_crossings 为通道关联次数均值，全板为两倍事件数除以 1,024。
- 最小间距有两种口径。global_min_including_crossings_um 包含合法穿越，min_clearance_um 排除审批窗口。分型取至少一条通道属于该类型的异路对。loss_db 为 1,310 nm 基模预测值，无器件实测含义。

