# Fig. 5 端口冷启动与差距复核

此文件和 Fig5_cold_start.zip 中的入口只从原始连接表、部件参数、光学标定表及随机种子生成方案。压缩包不包含旧层标签或已求解路径。脚本先布线再用统一模型评估损耗。候选需有可查表的物理部件，损耗数值不参与排序。完整本地目录额外保留参考组读档和可审计的求解日志。

## 环境

在本目录或解压目录运行。Python 3.10，64 位。依赖版本见 requirements.txt，Windows x64 包含与上轮 SHA-256 相同的原生内核。如需单独重编，设置 ZIG_EXE 指向 Zig 0.13，或提供 g++，运行下面的 build 命令。不同编译器的随机数映射和浮点库可能改变路径，复核逐字节一致性时使用归档环境。

```powershell
python -m pip install -r requirements.txt
python -B -c "from study import engine; engine.build(force=True)"
```

## 一键从端口开始

默认使用包内内核，不必重编。每组使用一个新 tag，运行中产生的目录保存在 reproduce 下。相同 tag 会复用已完成阶段，不能用于改动源代码后的复跑。正式实验按列出的十个种子配对，先试跑再全跑。全组会生成大量逐次日志，受资源限制可只取部分组，也可减少并行进程。

```powershell
python -B from_ports.py --tag smoke --arms Q,K1 --seeds 8854
python -B from_ports.py --tag event --arms B3,X,K,K0,UT,US,UR,QT,QR,Q,QO --seeds all --workers 3
python -B from_ports.py --tag paired --arms F0,F1,K0_D,K1,X_K1,K_K1 --seeds all --workers 3
python -B from_ports.py --tag entire --arms all --seeds all --workers 3
```

- B0、B1、B2、B3 分别使用对称、随机、贪心、弦冲突退火。C1 在 B3 基础上开放短 S。X、G 使用投影冲突代理，分别为退火和贪心。K0、K 为分族随机和分族退火。UT、US 是 K 加端口重建的嵌套回返，前者使用正交路径，后者再开放短 S。UR 是 US 的随机组。Q 是 US 加邻边单转角优先。QT 关闭 Q 的短 S，QR 将 Q 切换为分族随机，QO 在 Q 上增加对边少弧优先。
- D 的命令用 K0_D 避免与 B 的 K0 混名。F0、F1、K0_D、K1 依次是混合库无预布、混合库预布、紧凑库无预布、紧凑库预布。目录 K0 对应 K0_D。D0 构造，D4 从 D0 均匀扫描，R0 从 D0 集中重排。F0 与 K1 同时指定时，再运行 K1/R1，以相同种子的 F0 构造调用数减 K1 构造调用数补足总预算。X_K1 与 K_K1 分别在 transfer_X 和 transfer_K 下输出同配置的 D0 与 R0。
- D 传递的是层标签，预布时仅可动 816 路按标签给软偏好。B 的已布路径不会导入 D。随机起点、层交换和几何测试分阶段记录。布通失败时保留原始输出，不将少路方案当作通过板。
- 每个结果优先检查 validation.json、routes.json、channels.csv、events.csv，其次用 evaluations.csv、progress.csv、transactions.csv、task.json 和 *.moves 回放。D 的原生执行时间与后验验收时间分列，机器并发不固定，不能据此声称精确加速。

## 在全项目中的核查命令

下面的命令使用原目录及其相邻的 Fig5_ReDesign_20270101 和 Unified_3D_Waveguide_Router。仅针对完整项目，不要求便携包包含历史板。旧目录只读。

```powershell
python -B collect.py --strict
python -B verify_package.py bank replay
python -B deep.py
```

collect 读取本次与复用的板文件，重新核对输入、几何散列、全通、事件、长度、升降、损耗、配对、预算、被动重排与回滚记录，生成 summary 表。Deep 的 R1、R2、R3 指 09 三个长期阶段，和此次 D 表的 R0、R1 是不同实验。deep.py 仅使用同种子 R1–R3 三块原始板，先独立重验，再做路线组合。原始图上先最少升降，再固定该值最小化逐路纳米舍入长度，最后复验。若数值预处理误报不可行，保存异常记录并关闭预处理复解相同模型。此处的界是浮点 MILP 在抽样库中的数值结论。

## 试运行记录

family_runs 是首次候选原型。并发初始化标签有过读写冲突，之后改成主进程提前写入和核对。另一次传统 U 救援试跑在通道 405 的高度 12 上没有足够长的引线。family_fixed 为修订版，32 个常规槽保留一个不短于 5.50 mm 的候选，三个试跑臂均全通后才启动正式计算。第一次 K 标签转移试跑误用 X 的散列作核查，执行前即中止，改为核对 K 后重跑。reproduce/replay 是统一入口测试中输出目录字段不能直接写入 JSON 的中断记录，修正序列化后在 cleancheck 重跑。所有这些试跑和中断均不进入统计样本。
