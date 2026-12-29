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

## 优先工作

1. 独立复核 [P308 的调用者与结果](study/scope/v16/pairs.csv)，分别判断保留旧行为、满足公开返回类型和复现开发者改法。继续查找独立项目时先固定纳入规则。
2. 独立复核误选、漏选、弱对应和成批修改。保留未改位置和无法判定的记录。
3. 复核 [V17 的逐事件记录](study/scope/v17/review.csv)，关注未能离线触达的异常路径及 P1159 在原生宿主里的适用条件。
4. 汇总依赖恢复、时间窗口和项目集中度对结论的影响。当前处于补实验阶段。

## 本地核验

在仓库根目录执行以下命令。下列检查只读本地记录。完整动态复现见 [V15](study/scope/v15/README.md)、[V16](study/scope/v16/README.md) 和 [V17](study/scope/v17/reproduce.md)。

~~~powershell
py -3.12 -B -S -X utf8 paper/topics/compare.py --check
py -3.12 -B -S -X utf8 paper/topics/test_compare.py
py -3.12 -B -S -X utf8 study/scope/v15/test_v15.py
py -3.12 -B -S -X utf8 study/scope/v16/test_v16.py
py -3.12 -B -S -X utf8 study/scope/v17/test_v17.py
~~~

[短文征稿](https://conf.researchr.org/track/ease-2027/ease-2027-short-papers-and-emerging-results) · [官方日程](https://conf.researchr.org/dates/ease-2027)　摘要截止 2027 年 2 月 22 日，全文截止 3 月 1 日，均为 AoE。六页包含参考文献。公开开发记录与双匿名评审材料分开维护。

本分支继承主线的代码与实验数据，便于回放。其他课题在 [main](https://github.com/Tritonleo/Malleable-Software-Research/tree/main) 跟进。第三方快照保留原始许可，来源见[清单](upstream/manifest.json)和[核验记录](study/provenance.csv)。
