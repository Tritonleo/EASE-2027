# V14 定向查重　放宽类型后还会增加诊断吗？

这次从 P1012 的回放结果出发，补查类型断言、any、赋值后的类型收窄和渐进类型保证。检索范围有限，不能据此主张首次发现。此前 [V11 的升级验证研究](../v11/related.md)、[V12 的迁移与类型精度](../v12/related.md)及 [V13 的警告抑制研究](../v13/related.md)仍适用。

| 材料与实读范围 | 已有工作 | 对本项目的限制 |
|---|---|---|
| Siek、Vitousek、Cimini 和 Boyland，[Refined Criteria for Gradual Typing](https://drops.dagstuhl.de/storage/00lipics/lipics-vol032-snapl2015/LIPIcs.SNAPL.2015.274/LIPIcs.SNAPL.2015.274.pdf#page=11)，SNAPL 2015，第 284 页图 6 和定理 5 | 在给定演算和精度关系下，项的精度降低时，已有类型判断仍可成立，结果类型可以更宽 | 放宽类型能否继续通过检查早有理论讨论。V14 切换捕获参数类型并删除表达式断言，涉及 TypeScript 的赋值控制流。我们没有建立上述精度关系在这些改写中的对应，不能据此声称反驳该定理 |
| Lee、Ul Hassan 和 Hindle，[Mining Type Constructs Using Patterns in AI-Generated Code](https://arxiv.org/pdf/2602.17955#page=3)，[MSR 2026 Mining Challenge](https://softwareprocess.es/homepage/papers/2026-leemsr2026-types/)，摘要及第 3 页 RQ1 和 RQ2 | 比较代理和人类提交的 TypeScript 拉取请求，统计 any 的增减及类型断言等结构的使用 | 语法出现次数和改动方向已经有人研究。这里同一个参数即使都写成 any，是否保留表达式断言也能改变后续诊断。该观察不涉及作者身份和代理效果 |
| [TypeScript Handbook 的 Assignments](https://www.typescriptlang.org/docs/handbook/2/narrowing.html#assignments)，文档 | 编译器在赋值后参考右侧类型收窄左侧变量，声明类型与某个使用点的类型可以不同 | 赋值收窄本身是已知机制。P1012 中 any、Error 以及返回点的实际类型以锁定编译器的[实测记录](mechanism.csv)为准 |
| [Ultracite 的工程调查](https://www.ultracite.ai/research/type-escape-hatches)，关于 any 用途与断言的分类，非同行评议论文 | 作者把给捕获异常写 any 以读取属性列为实际用途，并说明部分分类由模型完成 | 仅找到 catch 中的 any 或 as 不能说明独特性。分类频率与本批按升级前输入筛选的结果不可直接比较 |

## 结论边界

[V13](../v13/README.md) 发现的是放宽参数掩盖后续新读取的诊断，这一方向与 [Hu 等人的 FSE 2025 论文](https://doi.org/10.1145/3715729)明显重合。V14 在另一个项目看到相反方向。后续代码依赖原断言所给出的类型，删除它会让返回点多一个诊断。即使参数已是 any，保留断言仍能消除这个差异。两项都只属机制证据。

继续验证时应分别记录是否放宽了参数、是否删除了提供类型信息的表达式，以及后续编辑是否改变了该值的去向。对每一处记录两种方向的诊断差和无差异结果。不能把所有 any、断言和告警抑制都视作同一干预。
