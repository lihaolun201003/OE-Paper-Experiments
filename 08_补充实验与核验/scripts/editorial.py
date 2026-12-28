"""Assemble figure-level crosswalks and the audit disposition."""
from catalogue import *
import hashlib
figures={}
for rawline in r(reg/'figures.psv').splitlines():
 if not rawline:continue
 n,zh,eng,qcn,qen,act,capt=rawline.split('|');figures[n]=dict(zh=zh,en=eng,question=qcn,question_en=qen,placement=act,caption=capt)
panels=[]
for line in r(reg/'panels.psv').splitlines():
 if not line:continue
 slot,zh,en_,ids,instructions,keys=line.split('|')
 assert all(k in defs for k in ids.split())and all(k in source for k in keys.split()),slot
 parent='S' if slot[0]=='S' else slot[0]
 panels.append(dict(slot=slot,figure=parent,zh=zh,en=en_,ids=ids,content=instructions,sources=keys))
assert set(k for k,d in defs.items()if d['status']!='E')=={i for d in panels for i in d['ids'].split()}
assert len(set(d['slot']for d in panels))==len(panels)
def table_for(which):
 return md_table(['面板','图内中文标注','English label','实验 ID','建议展示及限制','证据键'],[(d['slot'],d['zh'],d['en'],d['ids'].replace(' ',' · '),d['content'],d['sources'].replace(' ',' · ')) for d in panels if d['figure']==which])
def render_panels():
 table('figure_panels.csv',panels)
 rows=[];old=[]
 for n,fg in figures.items():
  info=facts(source['fig'+n].resolve());href=info['GitHub 原文件']
  prev=int(re.search(r'Fig(\d+)\.pdf',href)[1]);assert prev==[1,7,2,3,4,5,6,8][int(n)-1]
  master=ref(source['fig'+n]);local=source['fig'+n].resolve().relative_to(out.parent).as_posix()
  rows.append(dict(current=n,old=prev,topic=fg['zh'],local=master,github=href,sha256=info['文件 SHA-256'],check=info['版本核对']))
  old.append([f'[Fig. {n}](../{local})',f'[Fig. {prev}]({href})',fg['zh'],info['文件 SHA-256'][:16]])
 table('figure_order.csv',rows)
 text=['# 八张主图与实验映射','**Figure plan and experimental evidence**','','本文件给出后续图版设计，现有 PDF、PNG、SVG、图注和源文件均保留。下文 1a–8h 是建议位置，S1–S8 是补充模块。图上尽量用简短的物理量和方法名，实验 ID 只放图注或数据索引。点代表种子、通道、事件或条件时必须写明单位。','',
 '## 先统一图号','','左列链接到本地当前图，右列链接到原提交的相同 PDF。八组 Git 对象逐字节相同。旧核验目录按右列编号查找。[完整哈希](08_补充实验与核验/tables/figure_order.csv) · [面板表](08_补充实验与核验/tables/figure_panels.csv) · [逐项证据](06_实验结果与证据索引.csv)','',
 md_table(['当前图','旧编号','科学任务','SHA-256 前 16 位'],old),'## 作图约定','',
 '- **几何**　同层交叉用事件数，重复相交的无序线路对另计。投影相遇、弦冲突分和实际交叉各用单独图例。零同层交叉仍允许异高投影相遇。',
 '- **配对**　同色同点形表示相同起点和种子，空心点表示未完整。对数轴不将 0 画成任意小正数。阶段账本、开关试验、条件界和数学证书分区。',
 '- **损耗**　整板采用 1,024 条路径的算术平均预测损耗，纵轴标 Predicted loss (dB)。单臂交叉损耗使用 mdB/arm。差分一律后者减前者，负值表示损耗下降。基模和三导模分列，数值未分辨采用文字或特定标记。',
 '- **合规**　图 7 的星号仅表示按 450 µm 单次上限重新构造并重计的几何。图 8 的五板均通过相应几何门槛。缺价布局只显示几何。','']
 for n,t in figures.items():
  text+=[f"## Fig. {n}　{t['zh']} / {t['en']}",'',f"**{t['question']}**　{t['question_en']}",'',t['placement'],'',table_for(n)]
  if n=='3':text+=['**三个算例的边界**　四通道案例中的 K₄ 是对几何关系的解释，不要求实现显式建立该图。742 号的单升有三处分数并列，拒绝见证来自局部复演。741 号的邻线不变，红色高低对照为事后构造，不能画成算法依次尝试的真实记录。','']
  if n=='4':text+=['**版本核验**　当前 128 号两臂的路径长度为 199.926303 与 152.338965 mm，三个主要种子均逐段相同。旧提取脚本保存的 10 号只有一个种子的启用臂相符。741 号 R15 与 R25 案例各为 208.355579 与 204.063542 mm，与改变转角半径的解析长度差相同。见 [逐种子匹配](08_补充实验与核验/tables/figure4_pairs.csv) 和 [几何见证](08_补充实验与核验/tables/figure_witnesses.csv)。','']
  if n=='5':text+=['**证据等级**　5b 为匹配负载的置乱负对照。5c–d 和 5i 为同一几何机制的开关比较。5e 前半与 5f–g 为既定预算下的策略对照。5h 是阶段分解。5j 比较各库选择值与同库最佳输入。5k 是事后获得的必要性证明。其 28 对交点来自相互排斥的备选走法，不计入任一最终布板。详见 [互斥交点](08_补充实验与核验/Library/clique/exclusions.csv) 和 [整数核算](08_补充实验与核验/Library/clique/result.json)。五个问题不能共用一个“累计优化百分比”。','']
  if n=='7':text+=['**策略短标签**　建议用 `Count baseline`、`Local angle repair*`、`Angle-aware joint search*`、`Fixed-profile count*` 和 `Variable-radius reference`。Mean first 与 Count first 是同一集合上的两个选路目标。不能将修复后的三板说成历史策略的原生直接输出。','']
  if n=='8':text+=['**布局短标签**　Variable-radius reference、Legacy crossing-free、Library minimum、Minimum mean、Peak first。后两者固定 1,778 次升降。图 8b 同时保留 95 和 99 百分位，防止峰值改善掩盖尾部局部回升。','']
  text+=['**建议英文图注主句**　'+t['caption'],'']
 text+=['## 补充材料 / Supplementary modules','',table_for('S'),'## 审稿检索顺序','','[全局定义](01_全局实验体系.md) → [实验工作簿](02_实验映射总表.xlsx) → [试验臂与旧代号](03_历史代号与正式名称映射.csv) → [证据索引](06_实验结果与证据索引.csv)。图号对应的定义主表给出首选位置。本表也列交叉引用及可移入附录的面板。HIS-01–03 只供审计，不分配主图或补充图。','']
 (out/'05_主图与实验映射.md').write_text('\n'.join(text),'utf8')
def render_gap():
 desc=['早期平面及五层版本更正、失败和异拓扑辨别','历史直通、交换和耦合基准，另比本地较新验收','21 高度分配、局部及联合重布、早期未完成尝试','20 高度、短 S 两种预算、角度策略、冻结对照','真实 512、变半径、抬升重建、原生光学、选路模型','旧图号、几何底稿、审计说明和论文补充证据']
 main=[row for row in repo if row['ref']=='refs/heads/main']
 mat=md_table(['GitHub 主分支固定版本','提交数','文件数','工作树 HEAD','提取重点'],[[f"[{u['repository']} · {u['remote_sha'][:9]}]({u['url']})",u['commits'],u['files'],u['local_head'][:9],v] for u,v in zip(main,desc)])
 txt=r(reg/'gaps.md').replace('{{REPOSITORIES}}',mat)
 sub=df(q/'alignment.csv')
 tab=md_table(['种子','分配','弦分','已布通','缺失 ID','实际事件','共同路数','共同路间事件','已布通几何违规'],[[int(v.seed),'原对应'if v.arm=='intact'else'负载匹配置乱',v.proxy,v.routed,str(v.failed_ids).replace('|','、') if pd.notna(v.failed_ids) else '无',v.events,v.common_n,v.common_events,v.violations]for v in sub.itertuples()])
 txt=txt.replace('### 3.3　','#### 族内配对原始结果 / Matched-load pairs\n\n'+tab+'\n四个原分配重跑所得 1,024 个路径记录均逐一匹配相应存档，包含缺失记录。置乱改变的标签数依次为 297、282、292、294。每个共同子集是在各自环境下布通的 ID 交集，不能按删除其他线路后重新优化来解释。22.11% 取共同子集事件的均值比，若先算每对降幅再平均为 22.08%。\n\n### 3.3　')
 (out/'04_证据缺口与补充实验清单.md').write_text(txt,'utf8')
if __name__=='__main__':render_panels();render_gap();print('figures',len(figures),'panels',len(panels))

