# 1024 通道三维波导布线实验

| 数据 | 文件 |
|---|---|
| 最终布局与损耗 | [Excel](09_Origin_Data/Final/Final_results.xlsx) · [逐种子](09_Origin_Data/Final/A3_D6_by_seed.csv) · [逐通道](09_Origin_Data/Final/A3_D6_channels.csv) · [十套布局](09_Origin_Data/Final/A3_D6_layouts.zip) |
| A | [四行数据](09_Origin_Data/Results/A/Fig5a_overall_comparison.csv) · [40 张板](09_Origin_Data/Results/A/Boards.csv) |
| B | [分层](09_Origin_Data/Fig5b_layer_assignment.csv) · [退火全历史](09_Origin_Data/Fig5b_annealing_history.csv) |
| C | [几何消融](09_Origin_Data/Fig5c_geometry_ablation.csv) |
| D-I | [联合重布线](09_Origin_Data/Results/D_I/Means.csv) · [配对差](09_Origin_Data/Results/D_I/Paired.csv) |
| D-II | [目标函数](09_Origin_Data/Final/D4_D7_means.csv) · [逐板数据](09_Origin_Data/Final/D4_D7_by_seed.csv) |
| 完整数据 | [Origin](09_Origin_Data/Fig5_Origin_Data.xlsx) · [统计](09_Origin_Data/Statistical_summary.xlsx) · [逐板](09_Origin_Data/All_runs.csv) · [实验映射](09_Origin_Data/Experiment_map.csv) |
| 原始数据 | [参数及任务](08_Results/formal/locked.json) · [原生文件](08_Results/formal/) · [连接表](01_Inputs/connections.csv) · [物理规则](01_Inputs/physics.json) |
| 方法 | [审查](00_Audit/ALGORITHM_AUDIT.md) · [程序](10_Reports/UNIFIED_ROUTER.md) · [冻结方案](07_Experiments/EXPERIMENT_PROTOCOL.md) |

## 复现命令

在项目目录运行。交付实验目录名为 `formal`。下列示例使用新名称 `repeat01`。同名任务再次启动会读取检查点并跳过已完成项。首次运行自动锁定配置与种子。若更换编译器或源码须另取名称。

```powershell
python -m pip install -r requirements.txt
python -B run.py route --campaign repeat01 --seed 8854
python -B run.py run --campaign repeat01 --group B --workers 5
python -B run.py run --campaign repeat01 --group C --workers 5
python -B run.py run --campaign repeat01 --group D --workers 5
python -B run.py run --campaign repeat01 --group all --workers 5
python -B run.py status --campaign repeat01
python -B run.py tables --campaign repeat01 --out 08_Results/repeat01_data
python -B 07_Experiments/final_data.py --campaign repeat01 --out 08_Results/repeat01_final
```

`route` 完成一个种子的全预算 A3，默认首个种子。单组可指定 `A`、`B`、`C`、`Z`、`TRANSFER`、`D-I`、`D-II`、`frozen`、`raw`。多个种子写成 `--seeds 8854 1144`。命令行根目录为本项目。独立复算的输出目录须为空。

```powershell
python -B 06_Validation/verify.py 08_Results/formal/8854/fresh/D6/routes.json --out 08_Results/recalc_8854
python -B 06_Validation/verify.py 08_Results/formal/8854/B3/routes.json --allow-crossings --out 08_Results/recalc_B3
python -B run.py custom --config 07_Experiments/configs/raw.json --out 08_Results/custom_raw
python -B run.py custom --config 07_Experiments/configs/end_to_end.json --out 08_Results/custom_short
```

自定义配置从零开始。end_to_end.json 仅含一段继续优化，正式论文对照使用 route。Windows 文件共享阻塞进度文件时可将命令中的 `run.py` 改为 `07_Experiments/resume.py`，只重试进度文件写入。Python 与已编译内核即可生成全部 CSV。编译时按 ZIG_EXE、Zig、g++ 环境自动选择。工作簿另用可解析 @oai/artifact-tool 的 Node.js 环境导出。

```powershell
node 07_Experiments/workbooks.mjs 08_Results/repeat01_data 08_Results/repeat01_data origin
node 07_Experiments/workbooks.mjs 08_Results/repeat01_data 08_Results/repeat01_data stats
node 07_Experiments/workbooks.mjs 08_Results/repeat01_final 08_Results/repeat01_final final
```

正式汇总只读取 formal。其他目录的开发记录、已暂停的长预算追加分支及其失败和数值恢复均保留在 08_Results，未并入正式样本。
