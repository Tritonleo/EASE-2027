# 可塑软件的持续维护研究

**主线问题**　用户表达一次个性化需求后，软件怎样在多次升级中保留偏好、吸收上游改进，并减少需要用户重新确认的次数？

当前优先推进 [EASE 分支中的课题 A](https://github.com/Tritonleo/Malleable-Software-Research/tree/EASE)。该分支负责 TypeScript 升级的实证研究、补实验和 EASE 2027 短文。默认分支 `main` 保留共用实验、历史证据和其余待研究方向。

## 主线待研究课题

| 方向 | 课题 | 下一项验证 |
|---|---|---|
| 用户定制与维护成本 | H　跨版本持续维护 | 使用独立工作流，测偏好保留、更新吸收、撤销和人工时间 |
| 用户意图 | G　何时需要询问用户 | 先独立复核 Ruff 需求，记录有分歧的范围解释 |
| 行为验证 | F　静默丢失与合并信号 | 配对不同实现，核验用户许可的行为差异 |
| 适配方法 | E　缩小兼容例外范围 | 对照全局设置、参数标注、局部断言和类型判断 |
| 后续演化 | B　当次一致、后来分歧 | 独立复核 P348 和 P1012 的两种机制 |
| 评价方法 | C　升级观察窗口，D　依赖恢复 | 在其他工具和构建环境中复验。服务于短文 A 的对照随 EASE 分支维护 |

[八个论文选题与优先级](paper/topics/README.md) · [三批升级数据复算](paper/topics/evidence.md) · [EASE 补实验与 ICSE 路线](paper/topics/roadmap.md)

[早期 Click 短文计划](paper/plan.md) · [Click 结果表](paper/evidence.md) · [实验审查](研究进展.md) · [复现指南](study/README.md) · [长期研究设计](study/下一轮设计.md)

## 历次实验与证据

**[V14 局部断言与后续赋值](study/scope/v14/README.md)**　从 210 个新仓库中找到两次可比升级。两库都保留了原断言。一库的目标文件全年未变。另一库在约 210 天后改为先赋值再返回。回放中，给捕获参数加 any 并删掉断言会多报 TS2322，保留断言则通过。这个差异与 V13 中隐藏新诊断的方向相反。仅有一次人工确认的改写，不能比较总体优劣。[同一编译器下的交叉对照](study/scope/v14/mechanism.csv) · [相关研究](study/scope/v14/related.md)

**[V13 升级后的再编辑](study/scope/v13/README.md)**　追踪三批 20 库 101 处首次修改。一年内 72 处初始未标注位置仅 3 处再改，共 4 次，没观察到新增诊断差异。29 处显式 any 中有两处再改，换成 unknown 时都多出诊断，其中一处发生在升级后 155 秒。另一个项目升级时保留旧表达式断言或放宽整个参数都没有子句诊断，约 104 天后的新读取只在保留局部断言时得到提示。[同库的两个位置](study/scope/v13/case.csv) · [与 FSE 2025 的重合](study/scope/v13/related.md)

**[V12 定位与改法的区别](study/scope/v12/README.md)**　18 个项目共 126 处，30 天内 108 处可判定。命中 40 处、误选 1 处、漏选 2 处。5 个 ioBroker 项目贡献 35 个命中。40 处命中只有 12 处实际给参数加 any。事后在 9 个提交内回放真实修改和局部放宽，诊断摘要均相同，30 处参数类型不同。两个同账户、同旧签名的项目生成了不同的 JS。[分项目结果](study/scope/v12/projects.csv) · [同提交回放](study/scope/v12/replay-groups.csv) · [查重及下一步](study/scope/v12/related.md)

**[V11 从类型声明到实际修改](study/scope/v11/README.md)**　20 个新项目共 98 处预报，30 天内 96 处可评价。恢复直接导入后命中 11 处、误选 3 处、漏选 4 处，11 处命中里有 5 处实际给参数加 any。额外追踪形参没有引出新包。事后恢复 Node 声明时，同一库内三个返回 Buffer 的漏选位置出现诊断。[实际改法](study/scope/v11/actions.csv) · [相关方法查重](study/scope/v11/related.md)

**[V10 用升级前代码定位真实改动](study/scope/v10/README.md)**　在读取升级后的实现之前，冻结 12 库 67 处预报。补回直接依赖的声明后，30 天内命中 44 处实际改动中的 38 处。一个项目贡献了其中 34 处。按库内相同的旧处理块合并后命中 7/13，排除该项目后为 4/10。命中的 38 处里只有 1 处实际加了 any。[逐库结果](study/scope/v10/projects.csv) · [六处漏选复核](study/scope/v10/misses.md)

**[V9 局部例外、首次使用与真实改动](study/scope/v9/README.md)**　去重后追踪 10 条新升级轨迹。3 个项目出现 7 处读到异常变量的新增代码，全局和局部两种处理均未产生不同诊断。在两个旧代码有诊断差异的项目里，探索性回放只放宽 37 处中的 8 处就能复现全局关闭的诊断摘要，224 个 JS 输出文件均保持不变。开发者还使用了类型判断和移除异常包装。[按位置核对](study/scope/v9/actual.md) · [依赖缺失的影响](study/scope/v9/dependency.csv)

**[V8 用真实新增代码检验例外范围](study/scope/v8/README.md)**　从升级前的 104 个仓库 ID 追踪出 15 条跨版历史，合并相同轨迹后为 14 条。只有两个项目出现符合条件的新位置。7 处变量类型均不同，诊断差异为 0。6 处未读异常变量，1 处先做了类型断言。两个旧输入会出现诊断的项目实际选择了先判断类型再访问属性。[按实际锁版复核](study/scope/v8/uses.csv) · [查重和下一轮](study/scope/v8/related.md)

**[V7 全局例外和局部例外](study/scope/v7/README.md)**　19 个仓库、488 对源码文件。两个定向找到的项目沿相反方向调整了例外的作用范围。在支持该选项的版本下，两种处理都能让现有代码的目标诊断归零，对同一个新增位置却给出不同结果。另按锁版复核 9 个升级项目的 307 对文件，仅 1 个项目出现目标诊断。未获得可独立评价的长期偏好标签。[配对实验](study/scope/v7/scope.csv) · [查重与下一批设计](study/scope/v7/related.md)

**[V6 从包清单追踪 32 个独立仓库](study/scope/v6/README.md)**　9 个项目有可验证的根依赖跨版。主组在 giget 观察到升级后 56 秒才单独重排。另在补查 CommonJS 设置时找到 ember-template-lint 的评审依据。作者建议先写入旧值控制改动、日后再移除。可见的 136 次后续主线提交中该设置始终保留。原主组没有新增旧值的项目，补查案例单列。[相近工作与下一轮判定](study/scope/v6/related.md)

**[V5 独立升级样本与 30 天跟踪](study/scope/v5/README.md)**　从 40 个仓库抽取的升级中，21 个有可核实的根版本和静态设置，全部由机器人发起 PR。没有项目在升级时新增 es5，无法估计后续撤销率。另有一个项目在配置没变的情况下，过了 23 小时才统一重排源码。若仅根据升级当天的旧文本推断偏好，就会误读这条历史。[补充查重与下一轮取样](study/scope/v5/next.md)

**[V4 升级时和后续合入的对照](study/scope/v4/README.md)**　两个定向找到的项目在升级 Prettier 时写入旧默认值，随后另行删除。对同一批 189 份旧输入，固定旧值与跟随新默认在升级时分别匹配 189 和 147 份，删除设置后分别匹配 146 和 187 份。另一个按升级选出的主样本没有观察到真实目标位编辑。两条历史能说明验收时点影响结论，无法估计发生率或推断个人意图。[相近工作与下一批取样设计](study/scope/v4/next.md)

**[V3 结果与复现](study/scope/v3/README.md)**　Ruff 的 40 条混排请求里有一项值得独立复核。两个适配在 14 个起点输入上完全一致，只有受控改变默认空行时才观察到不同要求。尚未查看 Ruff 后续版本的行为。另一组 Black 实验覆盖五版，47 条输入出现格式变化，均未改变目标方法的换行。优先选择改过的测试文件可帮助定位一般差异，是否能帮助识别真实的偏好分歧仍待验证。

**[V2 实验结果与复现](study/scope/v2/README.md)**　四库 10 项公开需求完成两轮回放。主分析 7 项、跨支 3 项，原始探针未观察到官方输出改变。扩展到 yamllint 的 596 个输入、11 个稳定版本，定位到一次可以用字段解释的诊断文字变化，并单独修复了一个首版已有的导出缺陷。尚无新样本证明需要额外询问用户。

此前的 Click 开发集里，两种解释符合全部旧记录，在升级后给出不同要求。已有四版本判据能发现默认命令的偏好丢失。新批次需先独立确认两种范围解释是否同时成立，再打开新版本。[追加查重与下批设计](study/scope/v2/followup.md)

[相关研究与重叠判断](study/scope/related.md) · [诊断与复现](study/scope/README.md) · [下一轮实验设计](study/scope/protocol.md) · [候选发行版](study/scope/frame.csv)

## 新项目验证

从三个新项目纳入六项公开需求。两项在原版已经满足，四项配对比较源码编辑和调用端适配。源码分支实际尝试 21 次升级，其中 1 次合并冲突、20 次干净合并，另有 3 个后继未执行。20 次干净合并均通过约定的行为检查，调用端适配的 24 次升级均通过。四项定制的原版探针输出在整个窗口内都没有变化，现有数据尚不足以判断静默丢失有多常见。

事后另取 Markdown 3.4.4 的上游测试，发现图片路径能区分新旧版。两项 Markdown 定制在修复后都正确保留了路径和偏好。该输入只用于补测。

[新批次结果与局限](validation/REPORT.md) · [逐项需求](validation/tasks.md) · [复算与原始记录](validation/README.md)

## 一个容易漏掉的回归

用户希望在命令行帮助页看到默认关闭的开关。两个实现通过了同一套起点检查。从 Click 8.0.4 升到 8.1.0 时，一个遇到了文本冲突，另一个顺利合并，却丢掉了 `[default: False]`。开关的实际执行值和普通数值提示都没变。

| 起点实现 | 只合并 | 冲突时修复 | 冲突或偏好失效时修复 |
|---|---:|---:|---:|
| 直接修改显示条件 | 2/6 | 6/6 | 6/6 |
| 复制局部上下文 | 2/6 | 2/6 | 6/6 |

表中是首次失效前连续合格的升级次数。研究者在了解历史后构造了这对实现，各组使用同一个固定修复。它们共享一项需求和六次发布转换，不能据此推算现实中的失败比例或模型修复率。详见[逐版记录](study/click_pair_results/trace.csv)。

## 快速核验

在仓库根目录用 Python 3.12 执行下列命令，只读已存证据，核对表格与逐版记录是否一致。无需安装模型或下载源码。

```powershell
py -3.12 -B -X utf8 study/short.py --check
py -3.12 -B -X utf8 validation/audit_v1.py
py -3.12 -B -X utf8 validation/release_check.py
py -3.12 -B -X utf8 study/scope/diagnose.py
py -3.12 -B -X utf8 study/scope/test_design.py
py -3.12 -B -S -X utf8 study/scope/v12/test_v12.py
py -3.12 -B -S -X utf8 study/scope/v13/test_v13.py
py -3.12 -B -S -X utf8 study/scope/v14/test_v14.py
py -3.12 -B -S -X utf8 paper/topics/compare.py --check
py -3.12 -B -S -X utf8 paper/topics/test_compare.py
py -3.12 -B -X utf8 study/scope/frame.py
```

要实际回放 Click 的两种实现和三条维护路径，需要 Git、Python 3.12 及所列依赖。下面的 PowerShell 命令会把新结果放入 `.work/`，保留已提交的结果。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -B -X utf8 study/run.py --part short
```

完整实验还包括 tqdm、python-slugify、Rich 和 pytest，安装步骤及发行包校验见[复现指南](study/README.md)。原始回放与模型生成记录见[预实验说明](PREEXPERIMENT.md)。

## 研究范围与时间

[EASE 2027 Short Papers and Emerging Results](https://conf.researchr.org/track/ease-2027/ease-2027-short-papers-and-emerging-results) 的 Short Papers 类别是本轮目标。官方摘要截止日为 **2027 年 2 月 22 日**，全文截止日为 **3 月 1 日**，均为 AoE。全文上限 6 页，包含图、表、参考文献和附录。当前处于研究验证阶段。

EASE 研究编译诊断能否定位实际修改，以及诊断相同的方案会保留哪些不同的类型约束。长期 ICSE 研究计划引入独立任务集，评估保存意图与行为边界对自主维护成功率、人力与推理成本的影响。早期证据和新的验证样本分别报告。

本仓库用于公开开发。双匿名投稿需要单独准备匿名复现材料。第三方快照保留原始许可，项目与文件来源见[清单](upstream/manifest.json)和[核验记录](study/provenance.csv)。
