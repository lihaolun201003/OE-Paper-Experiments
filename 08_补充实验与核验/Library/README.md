# 从几何候选到预测损耗
**From individual route options to predicted loss**

这组核验回答三个不同的问题。第 741 路的特定走法能否省去一次升降，完整输入中是否已经有很低的峰值，以及在最少升降条件下最少改变几条线路才能达到该峰值。三项均在检查存档后提出，限制在给定的曲线候选和物理约束内。它们不能作为三个独立样本计入显著性检验。

These post hoc checks address necessity of a route option, attribution of optical gains and the minimum number of edits from a particular starting layout. Their claims apply to a fixed finite library and a specified receiver. All losses below are predictions. They are neither measurements nor the outcome of new full-route propagation.

## 1　固定库内的一次升降 / One transition in a fixed library

[LIB-03 方案](protocol.json) · [存档曲线与证明](inputs.zip) · [候选集合](check/candidate_membership.csv.gz) · [独立求解](replay/result.json) · [其余复验入口](../README.md)

- 原库含 24 张完整零交叉板和 9,427 条去重路线。第 741 路有 12 种走法，5 种只需两次升降。删去图 3f 和图 4e 的穿弯走法后，余下四种均与第 713 路的七条两次升降走法冲突。第 713 路有 13 种走法。
- [28 个几何见证](clique/exclusions.csv) 来自原始平面圆弧或直线与另一条直线的内点相交。它们在同一高度 +375 µm，两个参数都严格介于 0 和 1 之间。它们属于备选路线，未在合规板上同时出现。
- 同一路线的备选项只能选一个。加上上述跨路线互斥，两组最低次数选项构成一个互斥团。原 77 个正价格团未涉及这两路。附加一次升降的价格，逐路最小代价之和升高两次，扣除团价格一次，下界净提高一次。[逐路整数核算](clique/minima.csv) 的单位为 10⁻⁷ 次，证书给出 1,779，删项库有 [同值可行板](check/C/validation.json)。
- 将 9,426 条剩余候选视为另一已认证库的子集，可以独立得到相同下界。按两两互斥约束从头求解，也得到 1,778 和 1,779。两份直接配对的输入只变更第 741 路，[两次自由重选](replay/chosen.csv) 则有 390 路不同。三种核验共用部分原始文件与几何规则。

**Inference.** Any 1,778-transition selection in this library requires that particular turning option. The board as a whole can have more than one optimum. A subset bound, a new incompatibility clique and two fresh MILP solves confirm the count difference.

## 2　完整板与选路的比较 / SYS-08 · Inputs vs recombination

[既定口径](pricing_protocol.json) · [计价输入](pricing_inputs.zip) · [器件表与原语](devices.zip) · [58 行统计](pricing/boards.csv) · [29,696 条路线](pricing/channels.csv.gz) · [逐对变化](pricing/paired.csv) · [逐路差](pricing/deltas.csv.gz)

下表按名义基模接收。损耗单位为 dB。输入序号遵循证书的零起始编号，`Input12` 是第十三份输入。星号表示额外一组独立重求，用于检查同一计数目标能否对应其他几何。各项的几何哈希、最高损耗线路、P95、P99 和超阈路数均见统计表。

| 对象 / Layout | 原始记录 | 升降 | 均值 | 峰值 | 如何使用 |
|---|---|---:|---:|---:|---|
| 最低次数输入 / Minimum-count input | Input00 · merge/slim | 1,778 | 0.804206 | 1.427206 | 同时为 24 份输入中基模均值最低者 |
| 最低峰值输入 / Lowest-peak input | Input12 · merge/h1 | 1,817 | 0.808115 | 1.394421 | 已经含峰值优先解的第 610 路走法 |
| 仅优化次数 / Count only* | CountF | 1,778 | 0.806676 | 1.422803 | 无长度择优，证明只约束次数 |
| 库内最少升降 / Library minimum | O0 | 1,778 | 0.804113 | 1.427206 | 发表候选的几何代表解 |
| 均值最优 / Minimum mean | O1 | 1,778 | 0.795461 | 1.422803 | 先固定次数，再优化基模均值 |
| 峰值优先 / Peak first | O2 | 1,778 | 0.795522 | 1.394421 | 先压低基模峰值，再优化条件均值 |

同一份库的全部 24 张输入板均独立检查曲线及端口后按同一计价表复算。[原板范围](pricing/source_ranges.csv) 包括两种接收口径。两张 [只差第 741 路的输入](check/witnesses.csv) 在替换后该路的基模和三导模预测损耗分别减少 24.313 和 6.818 mdB。对应的整板基模平均数只减少约 0.0237 mdB，峰值未动。同一局部改进对个体和总体的作用不同。

**Inference.** A complete input already attained the nominal peak floor at 1,817 transitions. Peak-first selection retained that peak at 1,778 transitions with a 12.593 mdB lower mean. A separate minimum-count input already had a mean of 0.804206 dB. The reported geometric selection lowered that mean by 0.093 mdB. The model-specific mean objective lowered it by a further 8.652 mdB.

## 3　从均值最优板出发最少改几条线 / SYS-09 · Minimum route changes

[问题及停止规则](compensation_protocol.json) · [逐连接下界](compensation/floor.csv) · [单线试验及三路结果](compensation/results.csv) · [逐路变更](compensation/changed_routes.csv) · [三路完整曲线](compensation/Edit3_000/routes.json) · [整板验收](compensation/Edit3_000/validation.json)

令 \(r_i^0\) 为均值最优板第 \(i\) 路的原始整路对象，\(r_i\) 为从该连接的候选集中重新选择的走法。令 \(L_i\) 为名义基模损耗，\(t_i\) 为升降次数。改线数为 \(D=\sum_i \mathbf{1}[r_i\ne r_i^0]\)，身份按完整对象摘要判定。检验的约束为

\[
\sum_i t_i(r_i)=1778,\qquad
\max_i L_i(r_i)\leq B,\qquad
B=\max_i\min_{r\in\mathcal{R}_i} L_i(r).
\]

还须通过完整的端口、层栈、曲率、步高、连续性、净空和零交叉检查。\(B\) 是任何选路的下界。这里第 610 路有 11 个选项，仅第 5 项达到下界 1.394420792 dB。选项编号从 0 开始。比较使用未四舍五入的值，另核对 10⁻⁹ dB 整数计价的候选集合一致。

1. **零或一次改动。** 原板第 610 路用第 0 项。单独换成第 5 项的 [诊断板](compensation/Local05/validation.json) 几何合法，达到峰值下界，但升降总数为 1,779。其余九个替换均不满足几何约束。故 \(D\geq2\)。
2. **二次改动。** 其余 1,023 路共有 \(9427-11-1023=8393\) 种不同于当前走法的选项。要补回一次升降，剩 186 项。其中一项超过基模峰值上限。另 185 项涉及 51 路，每项都与一条不会被改动的线路发生净距冲突。[逐一筛选](compensation/all_two_edit_trials.csv.gz) 和 [185 个冲突位置](selection_check/exclusions185.csv) 给出了部件序号、两点坐标、适用限值和距离上界。因此 \(D\geq3\)。
3. **三次改动。** 两组改动通过 [离散互斥筛选](compensation/surviving_3.csv.gz)。按事先记录的条件先验收整板平均代价较小者，首份通过后即停。另一个组合没有被当作完整验收结果。第 610 路从三次改为四次，第 615 路从三次改为两次。原 614 路会阻挡 615 的走法，将其换为另一条两次升降的路径后，整板通过。因此 \(D=3\)。

| 通道 | 升降变化 | 基模预测损耗变化（mdB） | 对本次选择的作用 |
|---|---:|---:|---|
| 610 | +1 | −28.382 | 达到峰值下界 |
| 614 | 0 | +146.864 | 允许第 615 路选择两次升降的候选 |
| 615 | −1 | −54.057 | 补回一次升降 |
| 全板 | 0 | 均值 +0.062915 | 1,024 路分摊三项变化 |

三路板与峰值优先板的均值相差约 0.00244 mdB。该差只用于核对名义模型和次级择优，远小于整路传播验证中的模型残差。不同整板不代表真实器件能按此差值排序。三路证明不要求条件均值达到库内最优。没有证明保持该最优均值必须改变十二路。

**Inference.** A single replacement on route 610 attains the peak floor but consumes one extra transition. All 185 second edits satisfying the peak and count are blocked. A verified three-route change on 610, 614 and 615 meets both targets. This exact minimum applies to the stated starting point, library and nominal fundamental receiver. It is distinct from minimizing mean loss subject to the optimal peak.

## 4　复核 / Verification

[逐器件重算](selection_check/component_check.csv.gz) 按真实路径长度、连续转角、升降高度和空间段摘要重建每个整路的价格。对两种接收口径，9,427 条候选与原价表最大差异为 6.67 × 10⁻¹⁶ dB 以内。[核验记录](selection_check/verified.json) 同时核对了 29 张完整板和配对变化。几何验收复用了基础曲线内核，互斥筛选与按原始器件表计价均独立于选路器。[最早一次解压失败](attempt1/failure.log) 发生在分析前，原脚本和协议均保留。失败后仅将两个输入包隔离解压。

在本目录打开 PowerShell。首条命令执行下列三项的全套隔离复跑，只携带冻结输入和程序，输出 [136 份文件的核对记录](selection_repeat/receipt.json)。后三条用于单独复核任一环节，读取交付目录内的冻结输入，在新目录写结果。软件版本和 Zig 运行说明见 [总指南](../README.md)。

```powershell
$L = (Get-Location).Path
$Scratch = Join-Path $env:TEMP ('oe_cost_check_' + [guid]::NewGuid().ToString('N'))
$env:PYTHONUTF8 = '1'
python -B -u "$L\..\scripts\repeat_selection.py" --out "$Scratch\isolated"
python -B -u "$L\price_sources.py" --jobs 2 --out "$Scratch\pricing"
python -B -u "$L\compensation.py" --jobs 2 --out "$Scratch\compensation"
python -B -u "$L\check_selection.py" --out "$Scratch\checks"
```

The isolated repeat compares uncompressed bytes of every CSV and the contents of the full route and validation files. Recorded failures of single-route substitutions are expected. A successful repeat retains these rejections.
