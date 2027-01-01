# V26　论文对照与阅读记录

检索日为 2027-01-01。本页记录 17 篇用来判断重合程度的工作，含会议学生竞赛、短文和预印本。标注的阅读范围指本次核对的部分。引文链接优先指向原文或会议记录，同一论文多个版本只计一次。各行最后一栏是针对本项目的解读。

## 直接邻近的修复与迁移研究

| 论文及核对位置 | 已有证据 | 与 V25 的关系和可借鉴的做法 |
|---|---|---|
| 01　Karimipour 等，[LLM-Based Repair of Static Nullability Errors](https://arxiv.org/pdf/2507.20674#page=12)，[ISSTA 2026](https://conf.researchr.org/details/issta-2026/issta-2026-research-papers/23/LLM-Based-Repair-of-Static-Nullability-Errors)，正文第 12–15 页 C1–C3 | NullRepair 为既有 Java 项目引入空值检查器后出现的错误生成补丁。分开检查编译及静态错误、留出的单元测试、人工可接受性。75 个问题各取三份补丁，匿名随机排列，每份至少两人评阅。动态评估包含项目层面的合并补丁 | **与综合评价主张高度重合。** 借鉴配对和盲评。我们可以固定单个位置与调用输入，把多种同样通过检查的修法分开运行，定位哪一步首先产生可观察的差异。Java 空值处理与 TypeScript 异常值处理不能直接互算比例 |
| 02　Pohle，[AgenticTyper](https://arxiv.org/pdf/2602.21251#page=2)，[ICSE 2026 学生研究竞赛](https://conf.researchr.org/details/icse-2026/icse-2026-SRC/3/AgenticTyper-Automated-Typing-of-Legacy-Software-Projects-Using-Agentic-AI)，第 2 页图 2 与第 4 节 | 给遗留 JavaScript 增加类型。前两阶段设计比较编译出的 JS，第三阶段开启严格检查，提出用测试或人工检查处理逻辑变化。文中当时只实现了第一阶段 | **与比较 JS 产物的做法高度重合。** 将产物一致作为基线。P308、P076 旧逻辑已有异常成功值，保留它需要额外依据。不能把我们的比较写成对其工具的实际评测 |
| 03　Zandonotto 等，[How TypeScript Compiler Options Influence Code Quality](https://doi.org/10.5753/jserd.2026.5985)，JSERD 2026，[正文图 12–14](https://journals-sol.sbc.org.br/index.php/jserd/article/download/5985/4216#page=10) | 在 4,215 个项目上研究编译配置与静态质量指标的相关性。明确包含 useUnknownInCatchVariables，按 strict 开关分别统计 | **编译选项本身已经有人研究。** 按安装版本和实际生效配置分组，区分由 strict 带入和局部显式设置。不能用横截面相关性解释某次升级中一个处理块的后果 |
| 04　Kong 等，[NPM 生态破坏性变化研究](https://doi.org/10.1145/3702991)，ACM TOSEM，[作者版 RQ3](https://baolingfeng.github.io/papers/TOSEM_BC.pdf#page=14) | 研究有文档记录的变化，列出 42 个修改错误处理的案例，包括调整错误对象和改变成功条件。还讨论回调与 Promise 的接口变更 | **“错误处理变化能影响调用者”高度重合。** 以有文档的变更构造独立判据。这里的 42 例不等同于 42 个 TypeScript 编译升级或取消案例 |
| 05　Ye 等，[Automated patch assessment for program repair at scale](https://link.springer.com/article/10.1007/s10664-020-09920-w)，EMSE 2021，第 3.2、3.3 节及误判分析 | 以人工补丁作参照，用生成测试比对同一输入，分类包括有无异常、异常类型和抛出位置。讨论非确定性和误报 | **最接近我们的异常差异比较。** 将开发者版和旧版分别作为可比较的基线，另找能裁决的证据。Promise 的拒绝值可以是 null，普通异常类别还需补充值与对象身份 |
| 06　Monce 等，[Client–Library Compatibility Testing with API Interaction Snapshots](https://arxiv.org/pdf/2507.20814)，[ICSME 2025 新想法与早期结果](https://conf.researchr.org/details/icsme-2025/icsme-2025-nier/7/Client-Library-Compatibility-Testing-with-API-Interaction-Snapshots)，摘要和方法 | Gilesi 记录 Java 调用方与库交界处的调用顺序、输入、输出及异常，检测未被最终测试断言发现的差异。初步评估包括人工植入变化 | **与同时观察库和下游高度重合。** 保存每次调用的两端结果，检验异常差异是否被后一步掩盖。观察到的旧行为需要独立依据才能升格为要求 |
| 07　Ganji、Alimadadi、Tip，[Code Coverage Criteria for Asynchronous Programs](https://www.franktip.org/pubs/fse2023.pdf#page=4)，ESEC/FSE 2023，摘要与第 4.2 节 | JScope 区分异步操作成功或失败、相应回调是否注册以及是否执行。传统语句覆盖可能漏掉某一异步结果 | **成功与拒绝分开统计已有先例。** 先记原生操作的结果，再记包装函数返回的 Promise 和上层分支。V25 是针对少数输入的观察，没有测完整异步覆盖率 |

## 补丁判定和实证设计

| 论文及核对位置 | 已有证据 | 与 V25 的关系和可借鉴的做法 |
|---|---|---|
| 08　Smith 等，[Is the Cure Worse Than the Disease?](https://people.cs.umass.edu/~brun/pubs/pubs/Smith15fse.pdf#page=4)，FSE 2015，第 3 节 | 用分别设计的两套测试将构造补丁和评估补丁分开，研究过拟合 | 用于设计 F 的案例和测试只能展示机制。新样本的最终判断需要提前留出的证据 |
| 09　Wu 等，[Patch correctness in automated program repair](https://arxiv.org/abs/2611.10837)，2026 预印本，摘要、引言与证据维度 | 五维框架考察测试来源和可见性、行为范围、判据来源与依赖性、执行完整性、标签如何裁决。审查 39 份材料，其中 33 份主要贡献接受五维编码 | **通用“五维评价”提法有明显重名与概念风险。** 他们审计评价证据，我们记录一次执行在哪里产生差异。借鉴其可见性记录，特别标明已看过的案例、测试和后续实现 |
| 10　Zhang 等，[GhostAPI-V](https://arxiv.org/abs/2611.33396)，2026 预印本，摘要和[研究设计](https://arxiv.org/pdf/2611.33396#page=2) | 在 Python 内部 API 迁移中，对同一初始候选给出不同反馈，将必须采用和禁止保留的用法都纳入人工审核，另用行为测试评估 | 设计成对要求。例如 P076 既要排除 undefined 成功值，也要保护已有 404 数字返回用例。先区分已知要求与假设，避免直接移植他们的效果量 |
| 11　Tileria 等，[Hallucination Inspector](https://conf.researchr.org/details/ease-2026/ease-2026-short-papers-and-emerging-results/17/Hallucination-Inspector-A-Fact-Checking-Judge-for-API-Migration)，EASE 2026 短文与早期结果，[正文开头及示例](https://arxiv.org/pdf/2604.20202#page=2) | 在 Android API 迁移中检查模型生成的符号和调用上下文，区分两类错误，给出初步对照实验 | 最值得借鉴的短文结构。明确一个现有指标漏判的对象、一个低成本检查和一个有参照的比较。领域、输入和判据与本项目不同 |

## 工具链、类型与调用者

| 论文及核对位置 | 已有证据 | 与 V25 的关系和可借鉴的做法 |
|---|---|---|
| 12　Kristensen 与 Møller，[Type Test Scripts for TypeScript Testing](https://cs.au.dk/~amoeller/papers/tstest/)，OOPSLA 2017，作者页摘要 | TSTest 从声明生成测试，动态检查库实现与声明之间的不匹配 | P308、P076 应加入只检查成功返回值类型的简单基线，避免把已有能力包装成新贡献。D015 的 any 让这条基线无法排除 undefined |
| 13　Phipps-Costin 等，[Solver-Based Gradual Type Migration](https://arxiv.org/pdf/2109.05049#page=1)，摘要和引言 | 研究渐进类型演算下迁移目标之间的取舍，包括兼容性和语义保留 | 多目标取舍不是新发现。应明确每条约束的适用范围，不能把该演算的结果直接当成 TypeScript 定理 |
| 14　Tang、Alimadadi、Sumner，[From Logic to Toolchains](https://arxiv.org/pdf/2601.21186)，MSR 2026，摘要、缺陷分类与错误处理段 | 研究 16 个 TypeScript 仓库的 633 份缺陷报告，涵盖工具配置和异步错误处理 | 用于解释问题背景。缺陷报告与同位置候选对照是不同分析单位，不能互推发生率 |
| 15　Zhou 等，[The Fix Is Right at Hand](https://chenbihuan.github.io/paper/issta26-zhou-librarian.pdf)，ISSTA 2026，摘要与第 4.3.3 节 | Librarian 用库中上下文示例和编译反馈修正客户端升级错误 | 以编译反馈驱动修复早有先例。我们的研究从多个候选均通过检查之后开始。不要把他们简化成只看编译的工具 |
| 16　Jayasuriya 等，[Understanding the Impact of APIs Behavioral Breaking Changes on Client Applications](https://kblincoe.github.io/publications/2024_FSE_behavioral.pdf)，FSE 2024，摘要与测试结果分类 | 通过更新 Java 依赖运行客户端测试，分别处理断言失败与执行错误，回溯异常来源 | 判断一个状态差异是否由库引起前，保留版本对照和无关环境失败。例如 A 在调用方解构时报错，S、T 在库内读属性时报错 |
| 17　Chen 等，[Who Broke Me?](https://arxiv.org/abs/2610.09267)，2026 预印本，摘要、[差异追踪与表 12 的失败分析](https://arxiv.org/pdf/2610.09267#page=15) | BBCFixer 在依赖升级前后用失败用例对齐调用与返回值，定位根源 API。BBCBench 含 Python 和 JavaScript。作者讨论返回值记录可能漏掉回调等机制 | 记录 Promise 最终兑现或拒绝的值，再记录调用者实际执行的动作。差异最早可见的位置与业务错误责任要分开 |

另核对了 [TypeScript 4.4 发布说明](https://www.typescriptlang.org/docs/handbook/release-notes/typescript-4-4.html#defaulting-to-the-unknown-type-in-catch-variables---useunknownincatchvariables)和[配置说明](https://www.typescriptlang.org/tsconfig/useUnknownInCatchVariables)。严格配置下捕获变量默认类型改变是已知语言机制，不计入论文数。
