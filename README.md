# EASE 2027 Short Paper

*What Matching Diagnostics Miss in TypeScript Upgrades*

**当前优先研究课题 A**　TypeScript 升级时，编译诊断能找到多少后来被改动的代码？当两种改法产生相同的诊断，维护工具还能据此决定采用哪一种吗？

[研究交接](HANDOFF.md) · [补实验与报告思路](paper/topics/roadmap.md) · [三批数据复算](paper/topics/evidence.md) · [其他研究方向与 ICSE 主线](https://github.com/Tritonleo/Malleable-Software-Research/tree/main)

## 目前有哪些证据

| 问题 | 已有观察 | 需注意的限制 |
|---|---|---|
| 定位哪些位置 | [V10](study/scope/v10/README.md)、[V11](study/scope/v11/README.md)、[V12](study/scope/v12/README.md) 共 291 处旧位置，271 处能判断 30 天结果。93 处可判定候选中，89 处改过 | 20 处结局未知。两个项目贡献 59 个命中 |
| 维护者怎样改 | 89 个命中里，18 处首次给捕获参数加了 `any` | 按位置计算为 20.2%，按命中项目等权为 39.1%。实际选择不能代替正确性判断 |
| 相同诊断遗漏了什么 | [V12 同提交回放](study/scope/v12/alternatives.md)里，9 组的诊断摘要相同，42 处中有 30 处参数类型不同 | 7 组仍有未解析模块，两个 JS 差异来自同一模板 |
| 错误文本会变吗 | [V15](study/scope/v15/README.md) 重跑 P622、P743 的真实入口。14 组无注入输入中，7 组仅差错误类型前缀，退出码与输出命令均相同 | 两库共用模板。另有 10 组人工异常探针，单列报告 |
| 调用者会走不同分支吗 | [V16](study/scope/v16/README.md) 重跑 P308。两种修法均为零诊断，声明一致。读取空对象时，开发者版进入失败回调，加 any 并保留旧返回语句的版本把 Error 交给成功回调 | 从 V10 已知修改中定向选取的一个案例，未计入 V12。输入为本地构造，不能推断生产故障率 |
| 在预先固定的新样本中能复现吗 | [V17](study/scope/v17/README.md) 的 14 个新账号项目里，P1159 在跨上下文加载下出现返回建文件与抛错的分歧，Jest 也复现。P1026 在 153 天后的维护中改变 Promise 成败及回调 | 普通 Node 加载 P1159 未见差异。P1026 不计为 30 天升级修复。两个共账号项目单列 |
| P1159 在原生 Electron 下也会分歧吗 | [V18](study/scope/v18/README.md) 还原 Windows Electron 13.2.3。两个方案各两轮通过 37 项原测试，主进程与隔离渲染预加载脚本共 16 组对照均未见分歧 | 两个环境的缺文件异常均通过当前的 `instanceof Error`。只对已测入口和输入成立 |
| 盲评会改变定位结果吗 | [V19](study/scope/v19/README.md) 两份 AI 盲评覆盖 70 处、82 对片段。14 个新账号项目的 30 天结果不变，选中 7 处、命中 5 处、漏选 1 处、观察不足 1 处 | 两位评阅者使用同一模型。P1163 第 126 天的修改使一年窗口多 1 处漏选 |
| 单一上下文中还有其他控制流分歧吗 | [V20](study/scope/v20/README.md) 的 D015 在升级同一提交修改 fetchJSON。两版均为零诊断，53 份声明一致。以对象为原因取消请求时，开发者版成功返回 undefined，保留旧逻辑的版本拒绝 Promise。三个运行时均复现 | 定向检索，独立于 V17。四个函数只计一个项目。使用现代运行时与本地输入，未验证 2021 年实际部署 |
| 换成局部断言还能复现吗 | [V22](study/scope/v22/README.md) 在 P308 和 D015 共 24 个条件下复验。通过编译的局部断言版与参数 any 版的回调、载荷一致。两例的主要分歧都保留 | 断言和 any 发出的 JS 相同。P308 更保守的 Error 断言不能编译，D015 的 fetchHTML 声明有差异。新一轮只测 Node 26 |
| 第三个项目是否有同类现象 | [V23](study/scope/v23/README.md) 在 P076 缺仓库上下文时，三种修法均为零诊断，警告文本相同。开发者版拒绝，两个备选版都成功返回 undefined | 8 份声明是额外导出的。只执行本地函数，不代表托管工作流的结果 |
| 旧行为应当保留吗 | [V24 两轮 AI 盲评](study/scope/v24/README.md) 中，两位评阅者均建议纠正 P308 和 P076 的成功值，倾向保留 D015 非 Error 取消时的拒绝语义。D015 三种写法都需要改动 | 使用同模型的两个独立上下文。D015 的取消策略仍需业务契约支持 |
| 拒绝并保留原因就够了吗 | [V25 第四种修法](study/scope/v25/README.md) 在 fetchJSON 的 12 项取消下都原样拒绝。传 null 时，上层却把它处理为成功的空列表。只看列表又会漏掉其他方案的次生异常 | 已找到的真实用法为无参取消，各版都保留列表。自定义原因是额外条件，未证实线上故障 |
| 这一问题和已有工作有多近 | [V26 文献对照](study/scope/v26/README.md) 对照 17 篇相关工作，发现静态检查、异常比较和调用方观测均有先例。建议检验它们分别漏掉哪些差异 | 定向检索无法证明首创。三个已有项目只能用于设计，尚缺独立验证 |
| 多观察一步能区分多少修法 | [V27 独立取样](study/scope/v27/README.md) 新增 5 个项目来源、6 处。29 组中成功或失败分支分开 1 组，完整结果分开 9 组，加调用动作分开 10 组。排除主动注入后为 3/22 | 只有 X009 完整编译，常规条件 2/9 出现错误字段差异。4 项是局部机制，暂无独立依据证明方法提高修复准确率 |
| 能找到确实发布过的错误吗 | [V28 发布包对照](study/scope/v28/README.md) 在 groq-js 1.0.0 上复现 12/55 项原断言失败，1.0.1 为 0/55。只替换一个判断也能消除这些失败。按项目要求选对了修法，直接运行说明书示例与旧行为对照同样选对 | 来自一个项目，输出目标不同结果不同。没有锁定历史编译器，不能计作确定的 4.3 至 4.4 升级事件 |

## 优先工作

1. 继 [V28](study/scope/v28/README.md) 之后，从其他项目检验实际发布入口。优先找有明确升级版本和独立断言的项目，检验运行示例与旧行为对照都漏掉、完整方法能裁决的问题，保留未决和阴性结果。
2. 安排独立的人类评阅者复核误选、漏选、弱对应和成批修改。保留未改位置和无法判定的记录。
3. 继续检查 [V17 的逐事件记录](study/scope/v17/review.csv)中尚未触达的异常路径。将 P1159 的跨上下文分歧和原生测试结果并列报告。
4. 汇总依赖恢复、时间窗口和项目集中度对结论的影响。当前处于补实验阶段。

## 本地核验

在仓库根目录执行以下命令。下列检查只读本地记录。完整动态复现见 [V15](study/scope/v15/README.md)、[V16](study/scope/v16/README.md)、[V17](study/scope/v17/reproduce.md)、[V18](study/scope/v18/README.md) 和 [V20](study/scope/v20/reproduce.md)。

~~~powershell
py -3.12 -B -S -X utf8 paper/topics/compare.py --check
py -3.12 -B -S -X utf8 paper/topics/test_compare.py
py -3.12 -B -S -X utf8 study/scope/v15/test_v15.py
py -3.12 -B -S -X utf8 study/scope/v16/test_v16.py
py -3.12 -B -S -X utf8 study/scope/v17/test_v17.py
py -3.12 -B -S -X utf8 study/scope/v18/test_v18.py
py -3.12 -B -S -X utf8 study/scope/v19/test_v19.py
py -3.12 -B -S -X utf8 study/scope/v20/test_v20.py
py -3.12 -B -S -X utf8 study/scope/v21/test_v21.py
py -3.12 -I -B -S -X utf8 study/scope/v22/check.py
py -3.12 -I -B -S -X utf8 study/scope/v23/check.py
py -3.12 -I -B -S -X utf8 study/scope/v24/score.py
py -3.12 -I -B -S -X utf8 study/scope/v25/score.py
py -3.12 -I -B -S -X utf8 study/scope/v27/score.py
py -3.12 -I -B -S -X utf8 study/scope/v28/score.py
~~~

[短文征稿](https://conf.researchr.org/track/ease-2027/ease-2027-short-papers-and-emerging-results) · [官方日程](https://conf.researchr.org/dates/ease-2027)　摘要截止 2027 年 2 月 22 日，全文截止 3 月 1 日，均为 AoE。六页包含参考文献。公开开发记录与双匿名评审材料分开维护。

本分支继承主线的代码与实验数据，便于回放。其他课题在 [main](https://github.com/Tritonleo/Malleable-Software-Research/tree/main) 跟进。第三方快照保留原始许可，来源见[清单](upstream/manifest.json)和[核验记录](study/provenance.csv)。
