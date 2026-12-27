# 哪些结论已经有人做过？

2026 年 12 月 27 日 · 定向查重记录 · [诊断复算](README.md) · [下一轮实验设计](protocol.md) · [代表性检索式](searches.csv)

## 结论先行

**原主张有明显重叠。** 只要给出恰当输入，既有四版本判据就能在 Click 的默认调用上指出偏好丢失。保留父版改动、用测试找误合并、让用户确认歧义、保存变更契约，这几件事各自已有直接先例。更换为 Python 或接入一个大模型不会自动产生新贡献。

**建议调查一种具体的决策困难。** 一项已启用的定制在某些上下文恰好与旧版默认相同。新版本第一次改变这些上下文时，旧官方与旧个人的输出没有显示用户究竟是坚持旧行为，还是允许跟随新版。实际发布历史中，这种分歧有多少机会出现？在完整输出、逐字段比较、显式配置和原始需求均可利用的条件下，额外记录一项适用范围有多少增量价值？如果原始需求已经说明范围，就不应把它算作需要额外提问的案例。

本轮查阅的材料中没有定位到同时包含以下四项的同题评估。这个判断只适用于下列检索范围，不能据此声明首创。

1. 同一项可撤销的定制沿真实发布序列持续升级。
2. 在查看未来行为前保存两个有文本依据、对已观测历史给出相同预测的适用范围解释。
3. 用新旧官方版可复验的行为变化确定第一次分歧，并区分整串输出比较造成的假象。
4. 对相同候选并列测量逐字段行为保留、个人偏好保持、上游改动吸收和无法决定的情况。

## 1　最直接的竞争工作

| 研究与证据位置 | 已有工作 | 对本项目的约束 |
|---|---|---|
| Sousa、Dillig、Lahiri，[Verified Three-Way Program Merge](https://doi.org/10.1145/3276535)，OOPSLA 2018。使用[公开稿定义 4.4](https://arxiv.org/pdf/1802.06551) | 四版本逐输出保留相对于基线的改动，形式化验证 SafeMerge，评估 52 个真实合并场景。 | 给定 Click 默认输入，旧个人版有变化而新候选没保留，已触犯该定义。必须和逐字段规则比较。用有限输入复算不能替代全输入验证。 |
| Ji 等，[Automated Regression Unit Test Generation for Program Merges](https://doi.org/10.1007/s11432-019-3020-4)，SCIS 2022。[公开稿 §3.1、定义 3.1 及讨论](https://arxiv.org/pdf/2003.00154) | TOM 用父版和合并版的测试识别父版引入的行为丢失，以及合并产生的新行为。作者已讨论两边不相容时需要额外需求。 | 仅证明行为丢失或合并需要意图信息，重叠度高。要找的是只有上游行为在某格改变、个人偏好此前在该格不可见的情形。 |
| Da Silva 等，[ICSME 2020](https://research.chalmers.se/publication/528234) 与 [Detecting Semantic Conflicts with Unit Tests](https://doi.org/10.1016/j.jss.2024.112070)，JSS 2024。[扩展稿 §3.1.5、§4、局限](https://arxiv.org/pdf/2310.02395) | 从 38 个场景的早期研究发展到 51 个场景中 85 对变更。SAM 以测试作为部分规格，在四个版本上对照通过、失败及错误。作者明确区分可测干扰与开发者意图。 | 不把两个版本当作两批相互独立的证据。按测试粒度复算并保留不可执行项，不能拿 Git 单独做唯一对照。 |
| Yi 等，[Software Change Contracts](https://doi.org/10.1145/2729973)，TOSEM 2015。[正文开头及契约示例](https://www.jooyongyi.com/papers/TOSEM15.pdf) | 以契约表达期望的跨版本差异，并提供动态和静态检查。 | “记录边界”本身已有人做。应该测量一条简短的范围声明相对当前可用的文本、例子、配置及差异信息能额外解决哪些决策。 |
| Ji 等，[Evolutionary Conflict Checking](https://arxiv.org/pdf/2009.10340)，2020 公开稿，方法部分 | 借助历史版本和开发者新增测试寻找程序演化中的冲突，用前后版本上测试结果的变化推断改动意图。 | “用新版测试回跑旧版”已有先例。要求新旧原版有区分性只是测量防线。 |
| Dong 等，[Revisiting the Conflict-Resolving Problem from a Semantic Perspective](https://ink.library.smu.edu.sg/sis_research/9862/)，ASE 2024，[DOI](https://doi.org/10.1145/3691620.3694993) | sMerge 用区分版本行为的测试支持冲突裁决，并讨论人为决议可能不正确。核对了机构摘要和公开检索到的论文段落，作者旧 PDF 链接未能完整取回。 | 不能以最终提交的代码作为唯一真值。报告候选是否合法以及为什么需要更多信息。 |
| Schesch 等，[Evaluation of Version Control Merge Tools](https://homes.cs.washington.edu/~mernst/pubs/merge-evaluation-ase2024.pdf)，ASE 2024，§4–5 | 区分正确、错误与未处理合并，结合测试与错误代价评价工具，并处理不稳定测试。还讨论了 Git 相邻行冲突。 | Markdown 的注释冲突只作对照。应并列报告错误放行、错误拒绝、阻塞和无法裁决。 |
| Barbosa、Borba、Da Silva，[Assessing the Effectiveness of Large Language Models in Detecting Semantic Conflicts](https://publications.polymtl.ca/80247/)，JSERD 2026，[正文](https://publications.polymtl.ca/80247/1/2026_Barbosa_Assessing_effectiveness_Large_Language_Models.pdf) | LUCIA 接入多种本地模型生成测试，和 SAM 的传统生成器在两组系统上比较。 | 不以本地模型、提示词消融或多生成器的组合本身主张新颖性。先控制输入和判据，再研究输入生成能力。 |

## 2　可塑软件、个性化和分叉维护

| 研究与证据位置 | 研究已经覆盖的部分 | 本轮应如何调整 |
|---|---|---|
| Vaucouleur，[Upgradable Software Product Customization by Code Query](https://en.itu.dk/-/media/EN/Research/PhD-Programme/PhD-defences/2009/PhD-dissertation-handed-in-30June09-Sebastien-Vaucouleur-pdf.pdf)，2009 博士论文，摘要与 §2.4 | 研究企业产品定制随基础产品升级的困难，讨论任意源码修改与预留扩展位置之间的取舍，提出基于代码查询的方案。 | “用户修改如何跟随官方升级”已有长期历史。源码和扩展点的比较只作实验因素。 |
| Sung 等，[Towards Understanding and Fixing Upstream Merge Induced Conflicts in Divergent Forks](https://chaowang-vt.github.io/pubDOC/SungLKCW20_ICSE_merge.pdf)，ICSE-SEIP 2020 | 对 Edge 同步 Chromium 的三个月工业记录分析文本、构建、测试冲突和修复。 | 升级链、首次冲突、修复工作量不是空白。行为决策只在可执行的候选上评分。 |
| Mukelabai 等，[To Share, or Not to Share](https://pure.tue.nl/ws/portalfiles/portal/314500560/Mukelabai2023TestCaseSharing.pdf)，ASE 2023 | 在 305 个分叉生态、1,089 个项目中研究测试是否适用、迁移与复用问题。 | 上游测试不适用与私人需求不相容要分开。缺模块、导入失败或跳过都不能给正确性加分。 |
| Firmenich 等，[Engineering Web Augmentation Software](https://doi.org/10.1016/j.infsof.2021.106735)，IST 2022，[摘要和方法概览](https://www.sciencedirect.com/science/article/abs/pii/S0950584921001853) | 基础网页更新会破坏外加功能。分析八千多个增强脚本，并以 48 名参与者研究终端用户参与维护。 | 终端用户参与修复已有先例。若没有真实参与者，本项目只能报告程序级决策及澄清次数，不能宣称用户更满意或节省时间。 |
| Wang 等，[Automated Functional Testing for Malleable Mobile Application Driven from User Intent](https://arxiv.org/pdf/2604.02079)，2026 预印本 v2，§2–4 | ALADDIN 从用户需求生成移动 GUI 功能检查。六款应用、34 条需求，数据含 144 个正确实现及 64 个故障实现。其构建单位是需求与应用实现，回归测试列为挑战。 | 不能把其多个实现误作连续官方发布，也不能声称首次从用户意图测试可塑软件。可衔接的问题是已接受定制的行为约定在后续发布时何时需要重审。 |
| Zhang 等，[An Evolutionary Study of Configuration Design and Implementation in Cloud Systems](https://arxiv.org/pdf/2102.07052)，ICSE 2021，Evolution of Default Values | 追溯四个云系统的 1,178 个配置相关提交，其中 56 个提交改变了 81 个默认值。 | 默认值改变本身不新颖。必须分开显式固定、未设置、继承上下文及同值但不同意图。 |
| Schröder 与 Cito，[An Empirical Investigation of Command-Line Customization](https://link.springer.com/article/10.1007/s10664-021-10036-y)，EMSE 2022 | 研究超过 220 万个公开命令别名和定制实践，提供比自拟库函数更贴近用户的材料。 | 可用公开别名寻找真实的显式偏好，但一行命令不足以证明作者未来是否仍想保持该行为。 |
| X. Zhang 等，[User Agency in Runtime Malleable Software Under Change Aversion](https://scholarcommons.scu.edu/cseng/124/)，CHI 2026 工作坊，机构摘要 | 讨论运行时可塑性、控制感及交互成本。 | 对用户是否愿意回答问题不作无参与者的推断。 |

**产业对照。** [Cohere 的 vLLM 分叉维护报告](https://cohere.com/blog/automating-fork-maintenance-with-ai-agents)展示了更新、指标回归、定位和再验证的完整过程，还报告了一例升级后功能无声损坏。它是工程案例，不能当同行评审论文或普遍效果证据。它足以说明“用行为检查守住长期分叉”已有工程实践。

## 3　若把研究改成“向用户问一次”，也会撞车

| 工作 | 与本项目的关系 |
|---|---|
| Mayer 等，[User Interaction Models for Disambiguation in Programming by Example](https://www.microsoft.com/en-us/research/publication/user-interaction-models-for-disambiguation-in-programming-by-example/)，UIST 2015，作者摘要 | 已用有区分力的例子主动提问，解决多个程序同时满足现有例子的歧义。 |
| T. Zhang 等，[Interactive Program Synthesis by Augmented Examples](https://web.eecs.umich.edu/~xwangsd/pubs/uist20.pdf)，UIST 2020 | 允许用户标出输入中哪些部分应泛化、哪些保持字面值，并检查边界例子。逐字段指定意图已有先例。 |
| Zhu 等，[Precedent or Intent?](https://arxiv.org/abs/2610.38244)，2026 预印本，[作者稿](https://albertgy9910.github.io/assets/pdf/zhu2026precedent.pdf) | 控制已有代码先例和新指令，研究智能体在功能等价实现间的取舍。我们要区分的是旧版观察相同、新版本下可见行为相反的取舍。 |
| Xu 等，[Fewer Clarifications, Better Code](https://arxiv.org/pdf/2607.26611)，2026 预印本 | CAPA 在 600 个编程会话中考察个性化歧义、既往澄清与新任务表现。跨会话记忆和少提问都不是空白。 |
| Fang 等，[ClarifyCodeBench](https://arxiv.org/pdf/2607.00711)，2026 预印本 | 已有面向含糊编程请求的交互式澄清评测。不能把提供更多提示和“理解长期偏好”画等号。 |
| Haque 等，[Does One Question Suffice?](https://arxiv.org/abs/2612.17115)，2026 [ICSE 澄清竞赛](https://serval-uni-lu.github.io/clarification-competition/)团队报告 | 已比较一次选择式澄清与复述当前行为后纠错。未来若做人机实验，两个策略都应作为对照。 |

## 检索范围和剩余风险

本轮用英文网页检索、arXiv 全文检索和参考文献追溯，核对了公开论文正文、作者稿、出版社与机构页面。检索覆盖可塑软件、企业定制、网页增强、分叉同步、语义合并、测试迁移、配置演化、变更契约、示例消歧和个性化编码。阅读深度因来源不同而异。上表标明了仅能取得摘要或片段的重点来源，论文版本以链接为准。检索式表保存代表性查询，不含排序结果快照。相同研究的预印本与出版稿不累计计数。

这是为了确定下一轮对照和可推翻假设所做的定向检索。未对付费数据库作穷尽性筛查，未双人筛选，刚上线及尚未公开索引的工作可能遗漏。扩展到实际用户研究前，应追踪 ALADDIN、语义合并与个性化澄清几条线的后续工作，并补查非英语资料。若出现同样基于连续发布、事前双解释、逐字段比较与真实意图裁决的工作，就改做复现和外部有效性研究。
