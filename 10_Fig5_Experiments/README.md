# Optics Express Fig. 5 实验与补充复核

[完整实验数据下载](https://github.com/lihaolun201003/OE-Paper-Experiments/releases/tag/fig5-2027-01-01) · [逐文件清单](FILE_MANIFEST.csv) · [压缩包 SHA-256](SHA256SUMS.txt)

## 2027-01-01 两轮实验

| 内容 | 报告 | Excel | CSV |
|---|---|---|---|
| 首轮对照与消融 | [中文总结](Fig5_ReDesign_20270101/中文实验总结.md) | [Fig. 5 实验汇总](Fig5_ReDesign_20270101/outputs/01a2cede-1c0e-7703-ac8b-84fb928d8152/Fig5_实验汇总.xlsx) | [A–D 逐板数据](Fig5_ReDesign_20270101/09_Origin_Data/) |
| 性能差距与补充实验 | [中文报告](Fig5_Performance_Audit_20270101/性能差距与补充实验报告.md) | [补充工作簿](Fig5_Performance_Audit_20270101/outputs/01a2cede-1c0e-7703-ac8b-84fb928d8152/Fig5_性能差距与补充实验.xlsx) | [逐种子数据和配对统计](Fig5_Performance_Audit_20270101/zero/summary/) |

[从端口复跑](Fig5_Performance_Audit_20270101/zero/README.md) · [冷启动程序包](Fig5_Performance_Audit_20270101/zero/Fig5_cold_start.zip) · [分层](Fig5_Performance_Audit_20270101/layer/分层差距复核.md) · [标签迁移](Fig5_Performance_Audit_20270101/swap/标签迁移专项报告.md) · [三维联合重排](Fig5_Performance_Audit_20270101/history3d/历史三维布线专项审计.md)

原始对照、探索分支和历史候选库重选各自保留独立标识。请按报告给出的标签继承关系与预算比较，不要将不同分支拼接为同一条累进曲线。

## 恢复完整记录

下载 Release 附件到单独目录，按 SHA256SUMS.txt 核对。使用一个新的空目录进行解压。

1. 将 Fig5_Experiment_Package.zip 解压到新目录中的 Fig5_ReDesign_20270101 子目录。
2. 将其余 ReDesign-*.zip 和 Audit-*.zip 解压到新目录根部，保留包内路径。首轮打包结束后的日志以 ReDesign-additional.zip 为准。
3. FILE_MANIFEST.csv 给出每个文件的相对路径、字节数、SHA-256、所在附件，以及是否也在 Git 目录中。另见 [校验脚本](verify_download.py)，在解压后执行 `python verify_download.py 解压根目录`。

完整记录包括候选、逐次评估、曲线、独立验证、试跑及失败诊断。构建缓存、外部运行时依赖和临时工作簿预览不作为实验数据发布。
