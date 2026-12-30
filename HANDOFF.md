# EASE 分支研究交接

**优先推进课题 A**　*What Matching Diagnostics Miss in TypeScript Upgrades*。短文集中回答定位与改法两个问题。先完成实验核验，暂缓写稿。独立课题 B 至 H 和历次研究交接见 [main](https://github.com/Tritonleo/Malleable-Software-Research/blob/main/HANDOFF.md)。

## 从这里接续

1. 阅读[复算说明](paper/topics/evidence.md)和[短文实验计划](paper/topics/roadmap.md)。[旧 Click 方案](paper/plan.md)属于早期材料，当前投稿方向以课题 A 为准。
2. [V15](study/scope/v15/README.md) 已回放 [V12](study/scope/v12/replay-groups.csv) 中 P622、P743 两个同模板项目，真实入口只见错误类型前缀差异。另从 V10 已复核的改动选出 [P308](study/scope/v16/README.md)，用真实读取器确认零诊断、同声明下的 Promise 成败分支差异。三种本地错误输入属于一个机制。复核时比较历史版本 H、开发者 A、构造修法 S 和未修正 U，不合并 V10 与 V12 的分母。
3. V10 至 V12 仍需人类独立复核。为评阅者准备不含原预测和原标签的材料。记录对应强度、首次修改形式、分歧和无法判断项。区分按仓库、提交、旧签名和位置计算的结果。
4. [V17](study/scope/v17/README.md) 已登记并随访 V14 补查的 16 库。70 处中 66 处来自新账号，4 处来自同账号的 P1110、P1176。P1159 属于 30 天首次修改，差异依赖跨上下文加载。P1026 的超时分支来自第 153 天的后续修改。两例不能相加估计发生率。其他未解封样本仍留在主线。
5. [V18](study/scope/v18/README.md) 已用原生 Electron 13.2.3 回放 P1159。主进程和隔离渲染预加载脚本的 16 组对照都没有复现分歧。引用 V17 时需交代错误对象的来源和加载条件，不能据此断言存在原生应用故障。
6. [V19](study/scope/v19/README.md) 对 V17 全部 70 处完成两份同模型、独立上下文的 AI 盲评。30 天结果不变。一年分析保留原判读并同时报告[复算表](study/scope/v19/sensitivity.csv)。[P1163 的裁决](study/scope/v19/adjudication.csv)只确认局部修改，无法作为新的运行时反例。人类评阅仍待开展。
7. [V20](study/scope/v20/README.md) 定向检索锁定 76 个账号、复核 30 条提交，独立项目 D015 在从 4.3.5 升至 4.4.2 时改变了请求取消行为。fetchJSON 的 A 和 S1 都零诊断，声明相同。以对象取消时，A 走成功回调，S1 和 H 走失败回调。Node 18、Node 26 和 Deno 均复现。字符串取消在 Node 18 上无分歧。下一步检查真实调用方是否依赖取消传递，记录有无信号传入、成功值用途及失败回调。不能从构造输入直接推断生产影响。

## 证据范围

- [三批次比较](paper/topics/comparisons.csv)是对已知结果的事后复算。原预测来自 V10 至 V12，[V13 的首次修改](study/scope/v13/anchors.csv)仅用于核对改法，不增加独立样本。
- V17 在 70 处检验了此前事后选定的四码基线。它与诊断条数变化、逐码比较选位一致。未观察到改动并不能证明维护者认可现状。
- V20 单列。四个请求函数属于同一个改动模板，fetchHTML 的声明不同。P308 和 D015 展示了两个方向的 Promise 分歧，两者的取样方式不同。
- C 的观察窗口和 D 的依赖恢复仅作为短文的稳健性分析。B 的长期双向分歧另在主线跟进。
- 核验命令及截至交接时的主要数字见[分支首页](README.md)。公开仓库含可识别信息，匿名投稿需要另做复现材料。
