# npm 客户端升级的相近研究

本次针对 npm 依赖升级、机器人提交、客户端恢复以及行为差异检索。此前的[配置演化和升级诊断](../v4/next.md)、[时间窗口和机器人研究](../v5/next.md)继续适用。这些是有针对性的工作对照，不保证穷尽所有研究。

|工作及阅读位置|已有结果或方法|对实验设计的影响|
|---|---|---|
|Rombaut、Cogo、Adams 与 Hassan，[There’s no Such Thing as a Free Lunch](https://doi.org/10.1145/3522587)，[作者稿](https://sailresearch.github.io/sail-website/data/pdfs/2023_Theres_no_Such_Thing_as_a_Free_Lunch_Lessons_Learned_from_Exploring_the_Overhead_Introduced_by_the_Greenkeeper_Dependency_Bot_in_Npm.pdf)，RQ2、RQ3|分析 93,196 个 Greenkeeper 工单，区分回退到旧依赖、仅改依赖声明和修改其他文件。RQ3 报告 56% 的解决提交只改依赖规格文件。|只统计源码和依赖是否同一提交改动已有先例。需要区分退回旧版本、在新版显式选择旧选项、尚未重排三种机制。三者都可能保留旧文本。|
|Venturini 等，[I depended on you and you broke me](https://arxiv.org/pdf/2301.04563)，RQ1–RQ3|以 npm 客户端构建中实际表现出来的破坏为对象，跟踪依赖提供方与使用方的恢复方式和时间。|不能把等待重排的时间叫做恢复时长。V6 不运行项目构建，未验证构建故障或用户受到损失。|
|Jayasuriya 等，[Understanding the Impact of APIs Behavioral Breaking Changes on Client Applications](https://doi.org/10.1145/3643782)，[方法和结果](https://kblincoe.github.io/publications/2024_FSE_behavioral.pdf)，FSE 2024|自动更新 Java 依赖，利用客户端的测试失败与错误判断行为破坏。属于 [V2 已有研究](../v2/followup.md)，本轮再次核对其评价对象。|同一份输入与固定选项只用来核对输出机制。还需要独立的本地标准，才能把差异判成错误。|

## 对可塑软件问题的约束

配置是否显式写入、引擎实际输出、已提交源码、维护者是否愿意接受四者分别观察。可塑软件面临的具体问题是，同一个旧输出可能由默认行为、用户选择或未执行工具造成。能用根设置和可重现的输出解释的样本不能被计为“需要询问用户”。仅靠升级时间和文件重排不能确立这篇短文的创新性。
