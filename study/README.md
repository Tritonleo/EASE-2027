# 实验复现指南

[短文计划](../paper/plan.md) · [结果审查](../研究进展.md) · [长期研究](下一轮设计.md)

从仓库根目录运行。原版记录在 results/，首轮 Windows 复现在 reproduction/。归档材料和新运行目录分开保存。

## 环境

本地验证环境为 Windows 11 x64、Python 3.12.10、Git 2.49.0.windows.1。建议使用独立环境。下列命令适用于 PowerShell，Linux 可用 python3.12 创建环境并将解释器路径换成 .venv/bin/python。历史代码只应在可信的隔离环境中执行。

~~~powershell
py -3.12 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r study\requirements.txt
~~~

## 选择运行范围

~~~powershell
# 只核对已提交的短文结果表，无网络请求
& $py -B -X utf8 study\short.py --check

# 实际重跑配对实验，比较 9 份记录并核验论文表格
& $py -B -X utf8 study\run.py --part short

# 重跑三个早期案例及 Click 双向干预
& $py -B -X utf8 study\run.py --part legacy

# 重跑全部实验。首次运行需要 curl 和网络下载 14 个带锁定散列的发行包
& $py -B -X utf8 study\run.py --fetch

# 有缓存后可离线重跑新增实验
& $py -B -X utf8 study\run.py --part pilot

# 核查已提交的完整数据，另写审计汇总
& $py -B -X utf8 study\audit.py --out .work\audit-check
~~~

run.py 默认将新结果存到 .work/run-日期-时间，缓存为 .work/wheels。可用 --out 指定新的结果目录，--cache 指定已有缓存。脚本不会写入已存在的运行目录。默认离线，只有显式指定 --fetch 才会取缺失的发行包。Windows 启动器为原始脚本和子进程设置了 UTF-8。

预实验回放不需要模型权重。生成记录和可选推理流程见[预实验说明](../PREEXPERIMENT.md)。短文实验使用固定修复，不对自主修复能力作推断。

## 数据与脚本

| 文件 | 用法 |
|---|---|
| [short.py](short.py) | 从逐版轨迹和行为观察中计算[短文结果表](../paper/evidence.md)，并与已提交版本比对 |
| [audit.py](audit.py) | 核对 9 个结果文件、轨迹外键、判据、模型输出、快照及新增实验，遇到不一致返回失败 |
| [audit/](audit/) | 逐链合格数、首次事件、目标文件是否变化、模型尝试和输出比较 |
| [boundary.py](boundary.py) | 用匹配原轨迹散列的 Click 源码补跑 18 种上下文与选项组合，另在 slugify 临时副本中注入超范围改动 |
| [click_pair.py](click_pair.py)、[click_pair_results/](click_pair_results/) | 两个满足显式选项保护条件的修订起点、旧版默认参数造成的失败尝试、逐版记录和冲突片段 |
| [diagnostics/](diagnostics/) | 新检查的原始结果。Click 的两种语义、slugify 完整期望与实际参数、pytest 的更新检查 |
| [sources.py](sources.py) | 按原始标签下载源码归档，逐文件校验包内子集并查相邻祖先。另支持按固定查询发现候选需求 |
| [provenance.csv](provenance.csv) | 原实验 21 个标签的独立核验。archive 与 compare 字段是证据链接 |
| [screening_plan.json](screening_plan.json)、[frame.csv](frame.csv)、[screening.csv](screening.csv) | 筛选规则、检索到的 22 个编号与 13 个可初筛条目的决定。按 repo 和 number 关联 |
| [protocol.md](protocol.md) | 在查看新发布序列之前写下的验收约定 |
| [releases.py](releases.py)、[wheels.csv](wheels.csv)、[lineage.csv](lineage.csv) | 发行包选择、散列锁定、标签提交和祖先核验。source_match 只对照 rich/syntax.py 或 _pytest/main.py |
| [pilot.py](pilot.py)、[measure.py](measure.py) | 生成研究者编写的两个插件和一个源码版本，按发布顺序三方合并源码，按版本和实现另启解释器运行 |
| [pilot_results/](pilot_results/) | 每版源码差异、合并记录、Rich 高亮检查及 pytest 全部返回值与汇总 |
| [update_check.py](update_check.py) | 单独在命令行验证指定配置文件后是否真的找到并通过了测试 |

## 可选的外部取证

以下命令需要网络，会下载源码归档或请求 GitHub API。无需提供账号或令牌。对比接口可能受限，归档和已取回的响应会缓存。冻结的数据不会被以下命令覆盖。

```powershell
& $py -B -X utf8 study\sources.py provenance ..\p1-provenance
& $py -B -X utf8 study\releases.py ..\p1-wheels --lock study\wheels.csv --history
& $py -B -X utf8 study\sources.py screen ..\p1-screen-new
```

最后一条重新查询当前可见 issue，标题、更新时间和删除状态日后会变动。冻结样本以本目录的 CSV 为准。原始初筛文本仅保留在本地，未纳入公开仓库。文件里可能有代码片段，只作为公开需求材料阅读。取证脚本只比对源码，不执行 issue 中的命令。

## 如何读数

- `chains.csv` 的 prefix 从升级第一步算起，blocked 是维护失败，stopped 是后继未执行。right_censored 为 1 表示观察期内没有看到首个失效。
- `click_boundary.csv` 的 context_on 表示按版本解释默认开启的上下文。option_protected 表示任何显式选项都须与未定制的同版本相同。两种解释都保留。
- `click_pair_results/trace.csv` 的 reference、result 对应同目录 observations.json 的记录号。被阻塞或停止的步骤没有 result。该实验的触发器实际执行原始 probe.py，只读取 visible 作决策。评分另含选项矩阵和上下文继承检查。
- `slug_boundary.csv` 的 legacy_ok 完整复算旧判据。new_ok 还要求所有非分隔符参数和长输入的结果与原版一致。
- `pytest.csv` 的 enabled 指是否传入新选项。原版只在空目录上额外试一次该选项。原版每版 8 次，三个实现每版各 14 次。summary.csv 的两个 fail 字段为空表示该解释下已测场景都合格。关掉选项时仍加载对应实现。
- `update.csv` 中 distinguishes 为 1 表示本项行为确实能区分相邻原版，matches 为 1 表示候选版和同版官方一致。检查属于事后补测。
