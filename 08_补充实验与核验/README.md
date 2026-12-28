# 补充实验与复验指南

**Supplementary experiments and reproducibility guide**

这里保存原始输入副本、实验协议、源码、运行日志、完整或部分几何、复数光场、验证记录和统一统计表。上一级的 [01 全局体系](../01_全局实验体系.md) 负责论证，[02 工作簿](../02_实验映射总表.xlsx) 负责检索，[06 证据索引](../06_实验结果与证据索引.csv) 负责逐文件溯源。阅读单项实验可直接打开 [实验定义明细](实验定义明细_双语.md)。所有路径都以本次固定版本为准。输出目录可以只读保存。

Start with the bilingual records or select an ID in cell B6 on the second worksheet. The status letter describes the gap at intake. Disposition states what was done. A failed run, absent geometry or unpriced channel never supplies a zero. Quantities in dB are model predictions or numerical propagation results. All comparisons distinguish the receiver, level budget, starting geometry and optimization domain.

## 1　选择复核深度

复制到另一台电脑时保留整个 `03_实验体系重构` 目录及其内部层级。独立核验示例路径为 `D:\OE\Review\03_实验体系重构`，脚本按三级父目录推算项目根。未复制原始项目时，省略 `--sources` 这一行。独立核验不会访问外部原始数据。

以下命令在 Windows PowerShell 中使用。若已进入本目录，可用 `$A = (Get-Location).Path` 代替前两行。校验程序不回写输入。不要以 `python -O` 启动，部分验收使用断言。

```powershell
$P = 'C:\Users\lihao\Desktop\Graduation Project'
$A = Join-Path $P 'OE_Paper\00_当前论文\03_实验体系重构\08_补充实验与核验'
$S = Join-Path $A 'scripts'
$W = Join-Path $P 'tmp\oe_audit_1228'
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -B "$S\verify_delivery.py"
python -B "$S\verify_delivery.py" --sources
python -B "$S\check_curves.py" --jobs 2 --group all
```

| 入口 | 所需材料 | 实际核查内容 |
|---|---|---|
| [verify_delivery.py](scripts/verify_delivery.py) | 上一级完整交付目录，Python 标准库 | 双语字段、ID、面板、映射、工作簿结构、逐路分量与尾部、配对、记录的证书和光场核验、引用包与交付哈希 |
| `--sources` | 原项目与交付目录保持相对位置 | 对照 [审计前指纹](audit/pre.sha) 检查现有论文区 285 个文件和原始连接表。核对证据索引中 ROOT、NEW、固定快照以及附属验收记录的摘要与定位。 |
| [check_curves.py](scripts/check_curves.py) | 本目录、Python 数值依赖 | 把曲线复制到新临时目录，`--group all` 重算 42 组端口、切向、半径、净距、步高、事件判定和逐通道指标。应复现 36 个完整状态和 6 个部分状态。分批核验可选 [原五组 core（默认）](checks/fresh_validation.json) 或 [高度补测 levels](checks/fresh_levels.json)。 |
| [reexecute.py](scripts/reexecute.py) | 本目录、数值依赖、Zig | 从输入重跑搜索。默认只做主表及高度子集。可选 `--group all`，详见下一节。 |
| [restore_snapshots.py](scripts/restore_snapshots.py) | 引用包，完整恢复还需 Git 或既存压缩包 | 无参数时只校验 112 个快照文件。可独立解包，也可恢复核查时用过的两个提交子树。 |

[SHA256SUMS.txt](SHA256SUMS.txt) 采用相对于 `03_实验体系重构` 的路径，覆盖交付文件及其附件，清单本身除外。`--seal` 只供初次生成清单使用。已有清单不会被改写。Excel 自动保存或 Git 改换行可使字节不一致，检查时使用未编辑副本。

## 2　从端口表复现构造

主输入为 [P0/input/connectivity_1024.csv](P0/input/connectivity_1024.csv)，与原项目 `OpticalWaveguideRouter2D/outputs/manual_c4_new_connectivity/NEW_MANUAL_CSV_1024_FULL_CAMPAIGN/inputs/connectivity_1024.csv` 逐字节相同。SHA-256 为 `a4c9333742e46dbd3531b35ede0aa411c493515a2e57c33f8c30af06224f5dd1`。另一个同名旧文件只匹配 76 对端口，不能替代。双侧 512 路输入单独冻结于 [迁移目录](Transfer/router_v2/input)。

复现实验环境为 Windows x64、Python 3.10.11、NumPy 2.2.6、SciPy 1.15.3、pandas 2.3.3、Shapely 2.1.2、Git 2.55.0.windows.5、Zig 0.13.0。几何搜索以 C++17 和 `-O3 -DNDEBUG` 编译。Python 验收独立于搜索的 C++ 碰撞索引。表格编制使用独立的 Codex 工作簿环境，不参与科学计算。

```powershell
$Zig = Join-Path $W 'cc\ziglang\zig.exe'
$Trial = Join-Path $P ('tmp\oe_replay_' + [guid]::NewGuid().ToString('N'))
python -B -u "$S\reexecute.py" --zig "$Zig" --out "$Trial" --group all
```

目标目录必须是新路径，位于交付目录之外。`reproduction.json` 保存实际命令、输入摘要及逐文件比较。`cold` 只需主表和确定的约束。`joint` 和 `first` 先在新目录生成它们的输入。`returns` 使用存档 8,204 次布局，`transfer` 使用独立双侧端口。每个分支只读取相应输入。`all` 的包装层还读取存档输出用于逐字节比较。若只审查 P0 的隔离性，使用 `--group cold` 并参照 [单一输入清单](tables/isolated_inputs.csv) 和 [独立重放比较](tables/repeat_hashes.csv)。主实验和 12 次析因重演中，之前的 63 份动作、几何、指标及评价表与归档逐字节相同。编译结果与时间戳不纳入比较。

**复跑核对。** 另用上述统一入口从空目录执行全部五个分支，共 38 次运行。核对 200 份动作、候选评价、曲线、缺线和验收文件，全部逐字节匹配。[逐文件比较](checks/clean_run/reproduction.json) 与 [五分支原始存档](checks/clean_run/outputs.zip) 均保留。复跑只检验可重复性，样本数不翻倍。

若编译器临时目录已清理，下列命令在空目录中准备当时的公开编译器。也可以直接指定已有同版本的 `zig.exe`。无需安装 RSoft 便可复验冷启动。

```powershell
$ToolDir = Join-Path $P ('tmp\oe_compiler_' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $ToolDir | Out-Null
python -m pip download --no-deps --only-binary=:all: --dest "$ToolDir" ziglang==0.13.0
$Wheel = Join-Path $ToolDir 'ziglang-0.13.0-py3-none-win_amd64.whl'
if ((Get-FileHash -LiteralPath $Wheel -Algorithm SHA256).Hash -ne 'b64b2aa936ebbfeecfbb2611df331a5474edebe1246b98c2f56d6ae4d58b71fc') { throw 'Wheel digest mismatch' }
python -m zipfile -e "$Wheel" "$ToolDir\cc"
$Zig = Join-Path $ToolDir 'cc\ziglang\zig.exe'
```

### 入口与原始产物

| 实验与问题 | 设计、输入和程序 | 原始输出与独立核查 |
|---|---|---|
| ROU-03 / 04　无历史几何能否全通 | [协议](P0/protocol.json) · [端口解析](P0/raw.py) · [驱动](P0/run.py) · [搜索](P0/code/direct_8204/router.cpp) | [运行表](P0/cold/runs.csv) · [命令](P0/cold/commands.jsonl) · [示例全几何](P0/cold/H20_s8854/routes.json) · [验收](P0/cold/H20_s8854/validation.json) |
| ROU-02　首次装入 | [协议](FirstPass/protocol.json) · [开关](FirstPass/packing.cpp) · [驱动](FirstPass/packing.py) | [六次结果](tables/firstpass_results.csv) · [部分几何](FirstPass/runs/8854_OneExcursion/partial.json) · [缺线](FirstPass/runs/8854_OneExcursion/missing.txt) |
| ROU-05　投影与联合让路 | [协议](P1/protocol.json) · [搜索](P1/factorial.cpp) · [驱动](P1/factorial.py) | [12 次记录](P1/runs/runs.csv) · [相同起点的差分](tables/factor_contrasts.csv) · [评价轨迹](P1/runs/8854_XYZG/evaluations.csv) |
| ROU-07　固定投影与回折解冻 | [协议](Warm/protocol.json) · [输入](Warm/original.json.gz) · [驱动](Warm/sweep.py) | [原始尝试](Warm/runs/runs.csv) · [标签复验](Warm/recheck.py) · [物理验收后结果](tables/warm_results.csv) · [对应差分](tables/warm_effects.csv) |
| TRF-01 / 02　真实双侧拓扑 | [512 对端口](tables/transfer_pairs.csv) · [适配差异](Transfer/adaptation_v2.diff) · [第二版协议](Transfer/router_v2/protocol.json) | [历史运行](Transfer/historical_run.json) · [初版驱动拒绝](Transfer/cold/runs.csv) · [复跑三次](Transfer/cold_v2/runs.csv) · [几何重计](tables/transfer_recount.csv) |

每个成功搜索目录保留 `routes.json`、`validation.json` 和 `channel_metrics.csv`。首次放置的未全通结果保留 `partial.json`。总表的 `run` 或 `geometry` 列直接定位单次运行。`search_s` 为本机观测时间。不同机器不需复现相同计时。没有曲线的拒绝由原始日志或不可行见证解释。

### 高度敏感性的配对补测

原协议中 20 高度三种子，18、16 高度各一个种子。另用 [四次配对协议](Levels/protocol.json) 补齐已有的两个种子。搜索代码、连接表、投影输入与锁定输入都与原表试验一致。新旧样本的阶段标签、几何、升降、行程和缺价数列在 [九组比较](tables/levels_9.csv)。[第二次编译与执行](Levels/repeat/receipt.json) 的 16 份比对产物全部相同，完整复跑结果见 [独立重放包](Levels/repeat/raw.zip)。单独复算使用 `python -B -u "$S\repeat_levels.py" --zig "$Zig" --out "$Trial\matched_levels"`。本项独立于上文首批 38 个运行的重放。

## 3　原始证据与版本

[六库清单](audit/repositories.csv) 记录仓库、引用、提交、文件数、检出位置和固定链接。每个树的 `.tsv.gz` 保留文件级目录，`.log` 保留相应提交信息。[主题索引](audit/topic_candidates.csv.gz)、[报告索引](audit/report_index.csv.gz)、[其他分支](audit/branch_reports.csv.gz)、[历史路径](audit/historical_paths.csv.gz) 和 [压缩包目录](audit/zip_catalogue.csv) 描述检索覆盖。索引含重复版本，不能用文件行数代表独立实验数。

| 证据前缀 | 起点与读取方式 |
|---|---|
| `ROOT/` | 项目根目录。部分本地实证未加入 Git，使用路径和文件哈希。若标明换行差异或同名版本不同，以索引指明的本地字节为准。 |
| `NEW/` | 本目录，包含归档的脚本、补测结果和独立复核记录。 |
| `GH119/` | `11.9-second-report-all-work` 提交 `833a009b411c75e327088ee02056f670851d1664`，工作副本为 `tmp/oe_audit_1228/119`。 |
| `GH1217/` | `1217-report-materials` 提交 `3f4c4e452def017de3a3838ef64b0483bc7527fc`，工作副本为 `tmp/oe_audit_1228/1217`。 |

`06` 中的“来源表及行号”包含表头，首条数据是第 2 行。按 CSV 记录定位，保留引号内的换行。直接引用的 97 份快照和 15 份附属验收文件都已收在 [引用包](audit/quoted_paths.zip)。解压时保留 `GH119` 和 `GH1217` 前缀。部分原生求解器工程、CAD、候选库和超大历史数据仍保存在原项目及固定仓库内。引用包仅保证取到索引内这两个前缀指向的文件。

```powershell
$Citations = Join-Path $P ('tmp\oe_citations_' + [guid]::NewGuid().ToString('N'))
python -B "$S\restore_snapshots.py" --extract "$Citations"
python -B "$S\restore_snapshots.py" --restore
```

第一条 Python 命令只解出引用包。第二条用于重算依赖完整源代码的任务，优先复用版本已核对的目录或 ZIP。若本地尚无 ZIP，脚本使用 `git archive --format=zip -0` 从已有提交对象导出 11.9 的 `experiments`、`g4_xyz_joint_1024`、`docs` 和 README，以及 1217 的 `experiments`、`REAL512_TOPOLOGY_MIGRATION_20H_R15` 与 README。不会执行 checkout、pull 或覆盖现有检出。若在新电脑上使用，完整恢复需要能读取这些提交的本地仓库。

## 4　按科学问题复核

### 4.1　拓扑、短弯、投影重建和升降

| 问题 | 原始证据和复算位置 |
|---|---|
| 同一拓扑分配能否预测实际事件 | [16 条分配](tables/topology.csv) · [按线路对重计](tables/topology_by_pair.csv.gz) · [确定性对照](Topology/metadata.json) · [几何验收](Topology/validation) |
| 固定每族高度负载后，对应关系是否有贡献 | [预设](Alignment/protocol.json) · [八次重布](Alignment/runs) · [共同线路配对](tables/alignment_paired.csv) · [明细](tables/alignment_pairs.csv.gz) |
| 多圆弧开关在共同预算内是否有效 | [24 个历史终态](tables/arc_runs.csv) · [恢复命令](ArcCut/run1/invocation.json) · [第 139 个状态](ArcCut/run1/139) · [12 个截止几何](tables/arc_cutoff.csv) · [逐对指标](tables/arc_cutoff_pairs.csv) |
| 继承布局的升降由哪些阶段减少 | [三组重建及终态复演](Rebuild/runs/replay.csv) · [程序改动](Rebuild/instrument.diff) · [20 个窗口臂](tables/turns_20_arms.csv) · [还原程序](scripts/turns_complete.py) |
| 旧算法对照和图中示例是否可复验 | [分层栈账本](tables/rerouting_history.csv) · [原生重计](tables/native_recount.csv) · [图 3 和图 4 见证](tables/figure_witnesses.csv) · [图 4 路线配对](tables/figure4_pairs.csv) |

对应源文件为 [拓扑后端](Topology/frozen_backend.zip)、[确定性驱动](Topology/matched.py)、[置乱与原臂](Alignment/run.py)、[短弯截止复演](ArcCut/recover.py)、[原零交叉板恢复](Rebuild/recover.py)。重放针对已有提议流与预设开关，不为时间组补跑更优种子。比较时同时报告未布线路、合法性、候选计数的单位与停止条件。`5c` 的 47.55% 使用预算内最后完成的事务，47.68% 使用存档批末。`5d` 的 35.92% 对应另一组预算。

### 4.2　角度策略、整板损耗与候选选择

- [原方案](Angle/protocol.json) 要求事件不变，见 [失败记录](Angle/invariant/attempts.csv)。[新协议](Angle/protocol_recount.json) 允许重新提取事件，保留平面走向，修复 986、995 号的超幅升降。每个旧板的 [实际修复](Angle/runs/selected.csv) 均包含两路共四次替换。修复板用小写 r 或星号标出，事件数和升降数重新统计。最初导出缺字段的文件在 [元数据归档](Angle/metadata_attempt.zip)。
- [相同候选条件下对换目标](Selectors/protocol.json) 中，N 先计数再损耗，M 先损耗再计数，H 在 45° 门槛下最小化损耗。原始选择和不可行见证在 [Selectors](Selectors)，物理验收后的 [汇总](tables/selector_results.csv) 保留两组没有可行解的条件。计数相同也要检查事件角度、弯曲和总长。[历史筛查](tables/historical_objectives.csv) 同时保留不合格记录。
- [整板](tables/boards.csv) 以基模和三导模分别计价。`mean_db` 是逐路预测 dB 的算术平均。`mean_transmission` 是先转为线性透射率再平均。`crossing_db` 是单路均值贡献，`mean_arm_mdb` 是交叉参与臂的均值。事件数与参与臂数量相差两倍。无交叉时每臂代价没有定义。`unconverged`、`unresolved` 和 `unpriced_routes` 记录不同问题。
- [逐路成本](tables/channels.csv.gz)、[同号配对](tables/paired_channels.csv.gz)、[分布](tables/loss_ecdf.csv.gz)、[阈值](tables/loss_thresholds.csv) 与 [差分汇总](tables/paired_summary.csv) 共用线路 ID。百分位采用排序样本的线性插值。差为后者减前者，持平为绝对值不超过 10⁻⁹ dB。`delta_p95_db` 是板间 P95 差，`p95_delta_db` 是配对差的 P95。没有将基模、三导模或未计价子集合并。
- [原表与迁移计价覆盖](tables/coverage_additional.csv) 决定哪些布局只能作几何证据。[参数敏感性](tables/sensitivity_expanded.csv) 中 22 种条件均保留限制峰值的通道编号。32 条件稳健优化来自另一组共用候选。
- [候选演化](tables/library_lineage_steps.csv)、[74 个选解](tables/library_74.csv) 及 [75,776 条选择](tables/library_75776.csv.gz) 可逐项追回。前一份布局表对两种接收口径各有 74 条。整数下界和上界按 `objective_scale` 还原到指定单位。代码验证报告见 [重建](checks/reconstruct_74.log)、[整数验收](checks/acceptance_74.log)、[一般下界](checks/check_bounds.log) 和 [书写顺序](checks/order_check.log)。固定候选库最少 1,778 次，一般下界 1,618，160 为已知上下界之间的距离。

### 4.3　从一条曲线到必要性证明 / Necessity within the library

[17 份组合证书](tables/finite_library_pools.csv) 含原五例、同库最佳输入和证书位置。[输入清单](tables/finite_library_inputs.csv) 的 222 条引用对应 108 份不同布局。按有序连接和整路候选摘要归并，16 个库各计一次。原检查器和小例穷举的实际命令、运行时间和输出均在 [逐库核验](checks/finite_libraries)。如要重新生成全部 17 项统计，在项目副本根目录运行 `python -B "$S\finite_library_audit.py"`，`$S` 取副本路径。原始输入库与交付目录保持相对位置。

LIB-03 有三种相互校验的方法。比较对象在检索全部历史候选集合后确定，性质为事后检验。新取一个空路径，在上文环境下使用以下命令。三组命令分别重读两个库的证书、用原始几何方程核查 28 个交点并增补互斥团、用逐对不相容约束独立求解 MILP。输入包放在交付目录中，无须从 GitHub 下载。所有脚本均拒绝覆盖既有输出。

```powershell
$TestRoot = Join-Path $P ('tmp\lib_review_' + [guid]::NewGuid().ToString('N'))
python -B -u "$A\Library\verify.py" --out "$TestRoot\bounds"
python -B -u "$A\Library\local_proof.py" --out "$TestRoot\clique"
python -B -u "$A\Library\replay.py" --out "$TestRoot\milp"
```

| 方法 | 输入、原始数据及验收 | 判读 |
|---|---|---|
| 交集与超集 / Intersection | [研究问题](Library/protocol.json) · [完整输入](Library/inputs.zip) · [文件清单](Library/files.csv) · [集合成员](Library/check/candidate_membership.csv.gz) · [三板复验](Library/check/result.json) | 取完整库与超集的交集。两张整板见证只差 741 路。候选按原证书的零起始序号定位，连接编号从 1 开始。 |
| 局部互斥团 / Local clique | [核查口径](Library/clique_protocol.json) · [25 个原始整路对象](Library/clique/local_options.json) · [解析交点](Library/clique/exclusions.csv) · [逐路代价](Library/clique/minima.csv) · [整数界](Library/clique/result.json) | 对应 713 的 13 条和 741 的 12 条走法。仅对删项后两次升降的 7 × 4 对作证明。原 77 个有价团不涉及这两路。 |
| 逐对互斥的 MILP / Independent formulation | [复算协议](Library/replay_protocol.json) · [变量](Library/replay/variables.csv.gz) · [稀疏矩阵](Library/replay/incidence.npz) · [逐路选择](Library/replay/chosen.csv) · [两臂结果](Library/replay/result.json) | 两次均用 SciPy 及 HiGHS 默认内部种子，禁用一列以外完全一致。各臂子目录下有求解器原始向量、曲线、逐路数据和几何验收。等最优解可以不同，验收以可行性和升降数为准。 |

`F` 是完整库，`C` 是只删一个选项的库，`W` 是包含 `C` 的另一存档库。这三个字母只在上述证明内使用。两套 MILP 重新求得的整板有 390 路不同，须与仅有一条线路不同的输入见证分列。对外应写“固定库最少升降”，不要推及连续空间。

[隔离复跑](Library/repeat/receipt.json) 将 28 份必要文件放入空目录，先复核证书，再用对应的冻结成员表核对局部证明和独立 MILP。26 个结果一致，gzip 文件比较解压后的字节。使用 `python -B -u "$S\repeat_library.py" --out "$TestRoot\repeat"` 可在新位置复跑。不同求解器版本可能产生另一份等目标解。

### 4.4　整板输入的光学贡献和改线下界 / Input boards and minimum edits

[专门核验说明](Library/README.md) 收录 SYS-08、SYS-09 的中英文结论、数据位置、公式与重放步骤。29 份整板双口径计价，9,427 条候选均从器件表重算。单独替换限制通道的 11 次试验中 9 份不合几何，保留所有候选和失败日志。含三路见证在内的 [隔离复跑](Library/selection_repeat/receipt.json) 核对了 136 份输出。

### 4.5　光学仿真和场复核

[原生与调度账本](tables/optical_ledger.csv.gz) 按资料族、任务身份、阶段、求解器、过程和状态查找。[状态汇总](tables/optical_status.csv) 中 `overlap` 或 `subset` 只能在相应分母内使用。[文件检查](tables/optical_files_by_source.csv) 与 [逐对象哈希](tables/optical_file_hashes.csv.gz) 合计核对 54,590 个对象。文件存在、进程完成、可计算、网格稳定和有实验测量属于不同判据。物理结果按 [器件](tables/device_status.csv)、[跨求解器](tables/cross_solver.csv)、[整路](tables/whole_path_records.csv)、[610 号](tables/route610_checks.csv) 及 [局部串扰](tables/xt_counts.csv) 分开。

新增双升降检验使用既存标量传播算法，不调用商业求解器。`L=0` 指单个升降器件，其余为连续两个同向升降和给定平台。每个样本配等弧长直线空白。R 为 mm，步高为 µm，波长 1.31 µm，截面为 7 µm 方芯。首轮 [17 个条件](Optics/protocol.json) 的末档差未过原筛查，后续 [16 个固定窗口条件](Optics/protocol_mesh.json) 独立保留。各子目录中的 `input.json`、`result.json`、`raw.npz` 分别为器件及直参考、读数和原始复场、模态与轨迹。[首轮读回](Optics/check_field.py) 和 [细化读回](Optics/check_mesh.py) 不导入传播程序，重算末端位置、弧长、功率和投影。见 [首轮残差](tables/scalar_pair_contrasts.csv) 与 [细化残差](tables/mesh_pair_contrasts.csv)。没有将局部传播残差外推为全板修正。

## 5　执行记录及复算顺序

下表记录实际驱动与参数，路径采用第一节的 PowerShell 变量。完整参数向量、工作目录和返回码保存在各次 `run.json`、`commands.jsonl`、`checks.json`、`*.log`、`checks/*_invocation.json` 或相应驱动记录中。旧运行的绝对路径代表当时环境。`$W` 是可丢弃的工作区，`$Zig` 是上节编译器。源脚本有些在生成表格时会写入固定相对位置，有些要求目标不存在。**下表是可追溯的执行记录。重新生成整套研究表格时在另一份项目副本内运行，使用空的目标子目录。** 只复验原表和几何时直接使用前两节的独立入口。

| 任务 | 驱动或命令，均由项目根目录启动 | 归档或说明 |
|---|---|---|
| 原表构造 | `python -B -u "$A/P0/run.py" --out "$W/cold" --zig "$Zig"` | `P0/cold` |
| 首轮覆盖 | `python -B -u "$A/FirstPass/packing.py" --out "$W/first" --zig "$Zig"` | `FirstPass/runs`，使用 P0 生成的几何候选 |
| 联合重布 | `python -B -u "$A/P1/factorial.py" --out "$W/paired2" --zig "$Zig"` | `P1/runs` |
| 最小输入封闭重演 | `python -B "$S/isolated_repeat.py" "$W/repetition" "$Zig"` | [命令](checks/repetition/commands.json) · [P0 重演](checks/repetition/P0_repetition.zip) · [P1 重演](checks/repetition/P1_repetition.zip) |
| 回折重排 | `python -B -u "$A/Warm/sweep.py" --out "$W/warm" --zig "$Zig"` | 保存至 `Warm/runs`，再执行 `python -B "$A/Warm/recheck.py"` |
| 重建与空间弯 | `python -B "$A/Rebuild/recover.py" "$W/replay8204" "$Zig"` | `Rebuild/runs`，独立窗口恢复为 `python -B "$S/turns_complete.py"` |
| 实际 512 路 | `python -B "$S/transfer.py" legacy` | `Transfer/historical_run.json` 保存逐次检查 |
| 512 冷启动 | `python -B "$S/transfer_cold.py" "$W/real512_new" "$Zig"` 与 `python -B "$S/transfer_cold_v2.py" "$W/real512_again" "$Zig"` | 前者保留驱动失败。后者允许空锁定集，重演直接使用 `reexecute.py --group transfer` |
| 确定性拓扑 | `python -B "$A/Topology/matched.py" "$W/topo"` | [元数据](Topology/metadata.json) · [外部验收](scripts/topology_recheck.py)。只恢复冻结程序可用 `python -B "$S/restore_snapshots.py" --backend "$W/topo"` |
| 拓扑置乱 | `python -B -u "$A/Alignment/run.py" "$W/alignment1" "$A/Alignment/runs"` | `python -B "$A/Alignment/check.py"` |
| 截止状态 | `python -B "$A/ArcCut/recover.py" "$W/arcreplay1" "$A/ArcCut/run1"` | `python -B "$A/ArcCut/check.py" run1` |
| 限幅修复 | `python -B "$A/Angle/repair.py" "$W/topo" "$W/angle1"` 后另案 `python -B "$A/Angle/recount.py" "$W/topo" "$W/angle2"` | 首项预期拒绝。随后 `python -B "$A/Angle/complete_metadata.py" "$W/angle2" "$A/Angle/runs"`，仅修复元数据 |
| 角度验收 | `python -B "$A/Angle/validate.py" "$W/topo" "$A/Angle/runs"` | 分开检查角度、三维几何、物理身份和步高 |
| 成本对换 | `python -B "$A/Selectors/solve.py"` | 随后运行下方所列的逐臂检查 |
| 局部传播 | `python -B -u "$A/Optics/run_field.py" "$A/Optics/runs"` 和 `python -B -u "$A/Optics/run_mesh.py" "$A/Optics/refinement"` | 读回为 `python -B "$A/Optics/check_field.py"` 和 `python -B "$A/Optics/check_mesh.py"` |

```powershell
python -B "$A/Angle/validate.py" "$W/topo" "$A/Selectors/runs" G4_N G4_M V_N V_M G6r_N G6r_M G6r_H G7r_N G7r_M G7r_H
python -B "$A/Selectors/variable_check.py"
python -B "$A/Selectors/verify.py"
```

原有验证器有“半径必须等于 15 mm”的专门检查。可变半径臂用实际半径下限、连续净距和端口规则另验，保留原拒绝与附加验收。45° 门槛用重提取的真实事件检查。日志中无法启动编译、空回折集、元数据、首轮筛查及不可行见证详见 [04 失败与处置](../04_证据缺口与补充实验清单.md)。

### 研究表格和文档

- 检索入口是 [本地扫描源](audit/index_sources/scan.py)、[提交树归档源](audit/index_sources/snapshot.py) 与 [分类检索](scripts/archive_search.py)。前两份为原执行文件镜像，当时位于 `$W`，使用 Git 远端引用记录及项目根目录。历史版本按 [固定清单](audit/repositories.csv) 复查。目录中已有固定结果，勿以当前默认分支直接替代。
- 通用验证为 [check_archives.py](scripts/check_archives.py)、[optical_certificates.py](scripts/optical_certificates.py)、[readback.py](scripts/readback.py)。前者在隔离目录复查补充材料和四组空间弯。第二个程序对 74 组解执行 `export_design.py --check` 与 `acceptance.py --full`。第三个沿原稿清单中的项目外工作树复核旧图数据，依赖 `%USERPROFILE%\.codex\worktrees\sp3d` 与 `%USERPROFILE%\sp3d_1212` 下的归档。已有 [159 项源指纹](tables/frozen_sources.csv) 和 [51 项再提取](tables/derived_readback.csv)，其中仅 `mode_indices.csv` 为数值一致，其余按字节一致。
- 布线与交叉重计由 `scripts` 下的 `route_history.py`、`topology_recheck.py`、`algorithm_stats.py`、`native_recount.py`、`policy_seeds.py`、`pin_evidence.py` 和 `figure_witnesses.py` 执行。每个脚本形式均为 `python -B "$S/脚本名.py"`。完整曲线的几何核查与交叉事件重算使用不同程序。事件数、无序对、通道数及代理分分别保存。
- 光学与系统重计为 `optical_provenance.py full`、`optical_stats.py`、`reprice.py`、`reprice.py campaign`、`more_boards.py` 和 `system_stats.py`。先完成角度修复与候选选解核查。大表为 UTF-8 CSV 或压缩 CSV。失败和未计价都保留原始标志，不能转成数值零。
- [定义源](registry) 分主题保存双语条目、图位和映射。`scripts/editorial.py` 生成 04、05，`registry_data.py` 生成 01、定义卡和 JSON，`catalogue.py` 生成 03 与 06。07 是独立撰写的双语叙事。表格读数由 [workbook_data.py](scripts/workbook_data.py) 生成 `$W/book.json`。工作簿源文件为 [experiment.mjs](scripts/experiment.mjs)，在已有 Codex 工作簿依赖的独立构建目录与 `book.json` 放在一起，使用 Node.js 24.24.0 及 `@oai/artifact-tool`。`node experiment.mjs <新的输出目录>` 生成 02，追加 `--verify` 可回读、渲染全部工作表及在内存切换 66 个编号。无需这些编制依赖即可直接使用成品。

**Scope.** Reproduction of the released routing cases verifies geometry and the selected budgets. Reprocessing the saved fields verifies numerical readout. Replaying all 74 integer certificates verifies the relevant finite domains. None of these checks establishes an unrestricted continuous optimum, fabricated performance or a calibrated board-wide crosstalk matrix.

