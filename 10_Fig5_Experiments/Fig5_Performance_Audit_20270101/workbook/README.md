# 补充工作簿复算

正式工作簿仅位于 [outputs 目录](../outputs/01a2cede-1c0e-7703-ac8b-84fb928d8152/Fig5_性能差距与补充实验.xlsx)。`checks/trial` 是部分种子完成时的开发测试，不能用于分析。`node_modules` 是指向 Codex 自带运行时的目录联接，归档时排除这两个目录。

完成实验并通过 `zero/collect.py --strict` 后，在本目录用 PowerShell 执行 `./rebuild.ps1`。脚本使用工作区中的 Codex Node 运行时。若升级了版本，用 `-Runtime` 指定新版 `dependencies/node` 的完整路径。历史单板的数据核验需要保留相邻的上轮实验目录和本轮 `layer/analysis`、`history3d`。

主要结果表按组名汇总各记录表的原始数值。配对比较表保存对应实验 CSV 的配对统计快照，重建时从逐种子数据复查均差和区间。若修改了实验数据，请重新生成源表后再运行构建脚本。Excel 使用浮点数，保留计算精度，表面显示的小数位数仅控制阅读格式。若需逐字符追溯原始十进制表示，请以源 CSV 为准。

`checks/final/audit.json` 保留源文件摘要、公式与预期值。`final.log` 记录重新导入、输入变动、空白与边界测试、XML 结构和冻结窗格检查。验收通过 Artifact Tool 和 OOXML 读取完成，未启动桌面版 Excel。
