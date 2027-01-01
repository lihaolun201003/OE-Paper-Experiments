# 分层差距复验与重新设计

本目录是 Fig. 5 的独立补充试验。新增 X、G、K0、K、Q、QO 六组，所有正式种子和试跑均分开保存。主要解读见 [分层差距复核.md](分层差距复核.md)。没有改动原论文或先前实验。

## 复跑

在本目录按 requirements.txt 安装 Python 依赖。原包已包含 T 候选库和投影图。只跑 B 分支无需编译 C++。从头生成时建议复制源码及 01_Inputs、02_Router、03_Geometry、05_Optical_Model、06_Validation 到一个空目录，保留 config.json 等根文件，不复制 08_Results。已有验证的板在本目录执行时会跳过。入口为 run_layer.py。

```powershell
python -B project_xy.py
python -B run_layer.py --pilot --arms BC G X --workers 3
python -B run_layer.py --arms X G --workers 3
python -B run_layer.py --pilot --arms K K0 --workers 2
python -B run_layer.py --arms K K0 --labels-only --workers 3
python -B run_layer.py --arms K K0 --workers 3
```

首轮 X、G 正式运行使用 4 个工作进程，其他组至多 3 个。并行数只影响计时。若单独核验原 B 系列，可运行 `python -B run_layer.py --arms B0 B1 B2 B3 --workers 3`。本次对照直接使用上一轮已验收的同编号板。下列审计命令额外需要只读的 `../../Fig5_ReDesign_20270101` 和 `../../OpticalWaveguideRouter2D`，对其记录及几何执行散列、目标与事件复核。只有审计阶段用到这些历史布局。

```powershell
python -B analyze_layer.py
python -B diagnose_routes.py
python -B check_layer.py
```

## 入口和数据

- [project_xy.py](project_xy.py) 从端口和传统候选库生成代理图。投影位置和矩阵在 [08_Results/shared](08_Results/shared/)。
- [weighted.py](02_Router/weighted.py) 在原 layers.py 的退火框架中支持整数加权边和族内交换。[family.py](02_Router/family.py) 只读原始端口，按固定族层表和同边端点对称性分组。
- [permitted.py](02_Router/permitted.py) 是原 T 后端。[06_Validation](06_Validation/) 为独立验证，使用原解析计量、D56 和冻结损耗模型。
- [08_Results](08_Results/) 中每个种子均有 labels_组名 文件夹，含 labels.csv、labels.in、assignment.json、loads.csv，退火另有 history.csv.gz 全部步骤。组名文件夹含原始曲线 routes.json、routes_choices.csv、逐次候选 evaluations.csv、进度、事务、独立验证 validation.json、events.csv、channels.csv。pilot 子目录完全排除在正式统计之外。
- [analysis](analysis/) 提供 boards、means、groups、group_means、loads、paired、paired_means、shapes、shape_means、pilot、curve_audit、curves_1k、curves_1k_means 和 source_manifest 的 CSV。事件计数与配对均用完整精度。paired 表中 reduction 是对照减处理，delta_ 字段是处理减对照。relative_reduction 为逐种子降幅，paired_means 的 reduction_fraction 为两组均值之差除以对照均值。没有跨口径相加。
- [archive_misc](archive_misc/) 仅存放随上一轮源码压缩包附带的旧脚本和说明。它们不参加此次汇总。

## 邻边 L 优先补试

[run_priority.py](run_priority.py) 读取同级 zero/family_fixed/shared/US 的候选库，并将其复制至本试验 shared/US 。该库由 [family_v2.py](../zero/family_v2.py) 生成。Q 读取 labels_K，要求与 US 的输入逐字节相同。两份 [候选选择代码](02_Router/priority.py) 只在 score 函数处有差异。要完整复核 US、Q，需先完成 zero/family_fixed 下的十份 US 对照。

```powershell
python -B run_priority.py --pilot
python -B run_priority.py
python -B priority_report.py
```

输出在各正式种子 Q 子目录及 analysis/priority_*.csv。historical_adjacent.csv 逐条列出 E3/E5 所有邻边的圆弧有向角度。priority_adjacent.csv 按种子、方法与通道保存实际选择、首槽判定和交叉参与次数。组名 Q 指对单转角 L 的选择偏好，不表示所有波导强制仅有一个弧。
## 对边少弧优先探索

[opposite_audit.py](opposite_audit.py) 统计 E5、US、Q 的对边弯型及事件。[run_qo.py](run_qo.py) 在 Q 的目标层命中规则之后，只对对边按实际水平弧数升序比较。升降过渡的弧不参与此排序。先试跑再执行所有正式种子。新数据单独保存在 QO 和 analysis/qo_*.csv，不替换 Q。

```powershell
python -B opposite_audit.py
python -B run_qo.py --pilot
python -B run_qo.py --workers 4
python -B qo_report.py
```

