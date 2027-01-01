# 历史主体高度标签迁移与同边回返几何诊断

本目录只诊断 Fig. 5 分层性能缺口。未执行新的模拟退火，不改动历史文件或论文。定量说明见《标签迁移专项报告.md》。

## 复现方法

在本目录运行 Python 3.10 64 位环境。仅使用上一轮 Python 求解器和独立验收器，单机至多开启两个子进程。原项目内可直接运行。使用 portable_replay.zip 时请完整解压至较短路径，保留解压目录内相对层级，再进入 audit/swap。该包不含本次重算的几何，适合全新运行。

```powershell
python -m pip install -r requirements.txt
python -B -u replay.py
python -B -u intervene.py
python -B -u analyze.py
python -B -u report.py
```

- replay.py 逐条检查 3 份历史几何和端口，提取实际高度，逐种子写入 results。先做种子 11 的四臂，再运行另九组。已通过的臂检查标记、标签哈希和预算后续跑。路径计算调用 02_Router/permitted.py，累计记录见 results/<顺序种子>/<臂名>/evaluations.csv，独立几何验收见同目录 validation.json 和 events.csv。
- port_u.py 仅用端口重建 368 条历史同边回返的高度和臂长。intervene.py 对照三套历史几何的两端臂长，再对已布通的四臂逐套只替换保持原标签的同边 U 的平面臂长，在 u_diagnostic 下独立验收。失败保留。此步骤无候选搜索，不参与正式预算对照。
- analyze.py 逐通道对齐并核对所选候选、实用主体层、交叉事件、总长、升降和候选账本，汇总到 replay_*.csv、replay_channels.csv.gz 和 paired_effects.csv。replay_channels.csv.gz 是 gzip 压缩的 UTF-8 BOM CSV，1024 行对应一块板。HIST_ 是固定历史参考，B3、C1 为上轮独立验收的结果。
- report.py 依据上述 CSV 重建中文报告。package_source.py 生成便携复现包，所含参考板仅供对账，原始文件哈希列于包内 input_sha256.json。无绘图代码调用。

## 单位与符号

- 输入使用零基高度索引 0…19，物理 z 等于索引乘 50 减 325，单位为 μm。长度按表头分别用 mm 和 m，角度为度，损耗为每条通道的预测 dB。未能完整计价的板不填平均损耗。
- T 为传统正交候选。S 保留 T 的候选并新增连续反向圆弧短 S。U 指同边连接，A 指邻边，O 指对边。AA、AO、AU、OO、OU、UU 由每次事件涉及的两条波导类型决定，事件只记一次。通道关联数之和是事件数的两倍。
- before_minus_after 为前者减后者。正值仅表示该量减少。每块板的验证器通过要求为完整 1024 路、2048 端口、0 违规和 0 未决项。允许按同一规则计入的合法同层交叉。
