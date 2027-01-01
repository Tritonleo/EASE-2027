# V26　TypeScript 升级修复选题查重

2027-01-01　定向文献检查。基于 [V25 的评价方法](../v25/method.md)，本轮没有新增项目、运行第三方代码或修改历史数据。[17 篇论文的逐篇对照](sources.md)列出实读部分、已有结果与可借鉴做法。

## 选题决定

**建议保留方向 A，放弃把“五层评价”单独当作创新。** 编译成功不足以判断修复正确性、声明与实现可能不符、异常会在上层被转换、已有测试可能看不出差异，都有直接先例。即便把它们排成一张检查表，也很难单独构成 EASE 的贡献。

本轮未找到一篇同时从 TypeScript 捕获变量默认类型的升级入手，在同一位置固定代码、依赖与输入，专门比较多个零诊断且声明相同的候选，并追到调用者如何解释失败的论文。这个组合提供了一个可检验的研究问题。它本身不能证明首次，也不能说明研究已经比简单的对照方法更有效。

**建议主问题**　TypeScript 升级后，几种修法都能消除同一处报错，公开的返回类型也没变。只检查成功返回值会漏掉哪些失败处理差异？这些差异传到调用者后，哪些还看得见，哪些会被同一个最终结果掩盖？

## 最容易撞车的四个主张

| 若主张是…… | 判断 | 需要改动的地方 |
|---|---|---|
| 消除类型报错后，还要跑测试、请人判断修法 | 高度重合。[NullRepair](https://arxiv.org/pdf/2507.20674#page=12) 已有三种判据和匿名候选评审 | 聚焦同样通过检查的候选。比较每增加一种观察能补充什么证据，保留无法裁决的项目 |
| 第一次把 TypeScript 迁移、生成的 JS 和运行行为联系起来 | 高度重合。[AgenticTyper](https://arxiv.org/pdf/2602.21251#page=2) 已比较生成的 JS，[TSTest](https://cs.au.dk/~amoeller/papers/tstest/) 已检测声明和实际值是否相符 | 把两者启发的简单检查列作对照。禁止把通过这些检查当成业务正确的证明 |
| 首次区分抛错与否、错误内容及下游后果 | 高度重合。[Ye 等](https://link.springer.com/article/10.1007/s10664-020-09920-w) 比较异常有无、类型和来源，[Kong 等](https://baolingfeng.github.io/papers/TOSEM_BC.pdf#page=14) 归纳 npm 错误处理变化，[Gilesi](https://arxiv.org/pdf/2507.20814) 记录接口交互与调用方测试看不见的偏差 | 针对同一候选记录每一步是否成功、传了什么值、在哪里换掉了原值。量化哪些差异只有联合观察才看得见 |
| 一套通用的五维补丁正确性评价框架 | 命名与范围风险很高。[Wu 等的 2026 年预印本](https://arxiv.org/abs/2611.10837) 已按五个维度审计修复证据。五个维度的内容与我们不同 | 将五项观察写入实验方法。正文主张限于经过验证的升级场景、反例和各项观察的增量 |

另外，已有研究[直接统计这项编译选项](https://journals-sol.sbc.org.br/index.php/jserd/article/download/5985/4216#page=10)，但分析的是配置与静态质量指标的相关性。题目若只强调这个开关也不够。与 EASE 最贴近的写作参照是 [Hallucination Inspector 短文](https://conf.researchr.org/details/ease-2026/ease-2026-short-papers-and-emerging-results/17/Hallucination-Inspector-A-Fact-Checking-Judge-for-API-Migration)，它围绕一个明确的误判问题检验小型检查方法。

## 用已有证据试着反驳自己的主张

**反驳一　只检查返回类型就够了。** [P308 与 P076](../v25/backcheck.csv) 的旧行为把普通 Error 或 undefined 送入要求设备实例或数字的成功回调。对这两个特定输入，简单的成功值检查就足以揭示不符。P308 的类型断言对照还被两位 AI 评阅者认为过强。不要依靠它抬高改进幅度。P076 的声明是额外导出的，需和项目原生生成的声明分开标注。

**反驳二　只要最后的列表没变就可以。** 下表取 [V25 的 after_null](../v25/pairs.csv) 与[应用层 null 条件](../v25/state.csv)。两者都是发起后立即取消。只比较 A、S、T、F，H 和 L 属于历史参照。名称相同的条件在两套独立运行中核对，应用层也直接记录了库的结果。

| 修法 | 请求函数交给上层什么 | 商品搜索如何处理 | 最终列表 |
|---|---|---|---|
| A 开发者 | 成功返回 undefined | 读取结果时发生 TypeError | 保留 |
| S 参数 any、T 局部断言 | 库内读 null 的属性时产生 TypeError | 继续向上报告错误 | 保留 |
| F 检查类型后重抛 | 拒绝并保留 null | 将非 Error 值转为空数组，报告成功 | 清空 |

只看库是否拒绝，会把 S、T、F 归到一起。只看列表，会把 A、S、T 归到一起。**这两种看法漏掉的差异不同。** 最终状态没有天然的优先级，五项观察也没有从低到高的固定顺序。如果需求只关心列表，某些内部差异可能完全可接受。该例支持观察方法互补，不能由此决定哪种修法正确。

**反驳三　这个输入在原系统里会出现吗？** [历史编译检查](../v25/consumer.csv)显示，两套历史配置均不接受附带参数的取消写法。唯一对齐到外部显式信号的用法是后续 L 版的无参取消，所有候选都保留列表。D015 用于演示机制，真实故障计数不能包括这个例子。把 12 个条件视为 12 个项目、把生成相同 JS 的 S 和 T 视为两种独立行为，都会夸大证据。

## 下一轮最值得做的实验

建议先按[预先设计的对照](design.md)冻结新项目与输入规则。优先找已有文档或测试明确约定失败结果、而且历史调用者确实能提供相应输入的项目。只在有独立依据时计算误选。若新增证据只显示可构造的行为差异，论文就按机制与边界报告，不声称改善了自动修复准确率。

## 检索说明与遗漏风险

检索使用公开网页与 arXiv 学术检索，回到论文原文、作者稿、期刊页及会议记录。以 [V8](../v8/related.md)、[V11](../v11/related.md)、[V12](../v12/related.md)、[V14](../v14/related.md) 的笔记为起点。保留能直接限制核心主张、提供可落地的比较方法或可作同会参照的工作。按研究内容合并不同版本。17 篇是重点对照清单，不是检索命中总数。

| 方向 | 可复查的代表性检索词 |
|---|---|
| 同机制 | `"useUnknownInCatchVariables" TypeScript empirical study`、`"catch variables" TypeScript migration 4.4`、`TypeScript compiler options code quality` |
| 修复选择 | `TypeScript type migration behavior preservation transpilation`、`repair static nullability errors behavior correctness`、`API migration independent behavioral tests` |
| 异步异常 | `JavaScript promises fulfillment rejection error handling coverage criteria`、`npm breaking changes error handling behavior` |
| 正确性评价 | `automated patch assessment ground truth exceptions`、`patch correctness evidence framework overfitting held out` |
| 调用者与迁移 | `client library compatibility snapshots`、`behavioral dependency breaks repair`、`EASE 2026 API migration judge` |

精确检索选项名时，部分站点未返回结果或限制访问。扩大到编译配置相关研究后才找到文内确实统计该选项的论文。没有穷尽付费数据库、所有引用链或未公开工作。本轮按相关章节阅读，预印本单列，不把预印本等同于正式接收。
