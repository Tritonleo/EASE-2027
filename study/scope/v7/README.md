# V7　全局例外和局部例外对哪些代码生效

**两个仓库在相反方向上迁移了例外。** 在支持目标选项的同一编译器版本下分别回放每个项目，保留现有代码的目标诊断为零，可以同时对应两种不同的处理。其一对所有未标注的位置关闭新规则。其二只对指定位置保留旧行为。给两种处理加入完全相同的新位置，诊断就能区分它们。这里的“零”仅指本轮追踪的 TS2571，不代表能通过构建。

[事前设计](protocol.md) · [讨论判读](coding.csv) · [追溯方案](supplement.md) · [复核方案](validation.md) · [机制拆分](mechanism.md) · [查重与下一批设计](related.md)

## 一、把同一份代码放在两种配置下

[TypeScript 4.4](https://www.typescriptlang.org/docs/handbook/release-notes/typescript-4-4.html#defaulting-to-the-unknown-type-in-catch-variables-useunknownincatchvariables) 在 strict 下把未标注的 catch 变量从 any 改为 unknown。项目可设置 useUnknownInCatchVariables=false 关闭，也可只在某处显式标注 any。在支持选项的版本下，固定源码后只切换该选项。下表每格是直接落在目标变量上的 TS2571 位置数。

| 项目及比较版本 | 代码状态 | 全局关闭 | 跟随严格默认 | 局部 any 数 |
| --- | --- | ---: | ---: | ---: |
| D03 web-xforge · 4.6.4 | 删除全局例外前 | 0 | 14 | 0 |
| 同上 | 删除全局例外后 | 0 | 0 | 5 |
| D02 front-end · 4.4.3 | 添加全局例外前 | 0 | 0 | 2 |
| 同上 | 添加全局例外后 | 0 | 2 | 0 |

[逐项对照](scope.csv) · [变量类型](catches.csv) · [来源文件散列](units.csv) · [新增位置、模块和断言对照](ablation.csv)

- **D03 从全局缩到局部。** [升级 Angular 的提交](https://github.com/sillsdev/web-xforge/commit/d208fd59bafa51bc93e59a933e71f641a4a3e4cc)把 ClientApp 的锁版从 4.3.5 改到 4.6.4，并关闭新选项。升级当天的代码在省略选项时有 16 处目标诊断。38 天后，第 52 次第一父提交[移除设置](https://github.com/sillsdev/web-xforge/commit/95c70b41b3579d1b8f1b3e9acb90a41cbae873d0)，并在两份文件的五处加上 any。移除前的代码此时有 14 处潜在诊断。对齐两侧 237 份源码，除这些标注外内容一致。14 个有变量的 catch 中，5 个保留 any、8 个从 any 转为 unknown、1 个原来就是显式 unknown。该项目合入消息回顾了控制升级改动量的原因。不能据此推断第一次关闭时已计划何时移除。
- **D02 从局部扩大到全局。** [加入 false 的 PR](https://github.com/Best-Markdown-Editor/front-end/pull/49)同时删除两处 any。对齐 31 个文件，源码只有这两处标注变化。**合入时锁版仍是 3.7.5**，该版本不认识新选项，配置解析得到 TS5023。去掉该开关做单独检查，该版本还会对原来的两个标注报 TS1196。30 分 56 秒后的[下一次提交](https://github.com/Best-Markdown-Editor/front-end/commit/a06fdbfab9606efb0f17f2d4b68c600572ee3213)才锁定 4.4.3，保留 false。表中 D02 两行都是用这个新版本对旧、新输入做的对照。原先两处显式 any 变为隐式 any，另外两处在新版本下本可以是 unknown，也一起变成 any。原分支只见这一次后续提交，无法判断长期态度。
- **新增位置。** 在两个项目各自的比较版本下，用虚拟文件加一个未标注、直接读取异常 message 的 catch。全局关闭时得到 any 和 0 条目标诊断，跟随严格默认时得到 unknown 和 1 条。探针说明两种处理的适用范围不同，不能当作真实的未来需求。D03 和 D02 均来自选项名富集组，不能估计项目总体比例。

## 二、先按升级抽样，能观察到什么

检索与筛选细节见 [queries](queries.csv)、[frame](frame.csv)、[selected](selected.csv)、[anchors](anchors.csv)。不同组分别报告。候选以第一父提交为旧树，API 的基线提示有 6 个与第一父不一致。共 19 个不同的 GitHub 库 ID，未标记为 fork，不保证统计独立。

| 组 | 检索总量 / 读入条数 | 入样仓库 | 初筛配对文件 | 旧输入 / 新输入新增诊断位置 |
| --- | ---: | ---: | ---: | ---: |
| U　宽泛版本标题，要求有两端补丁号 | 130 / 100 | 1 | 40 | 0 / 0 |
| E　完整补丁号追加查询 | 2,266 / 100 | 8 | 97 | 1 / 1 |
| D　标题提及目标选项 | 36 / 36 | 10 | 351 | 40 / 11 |

初筛每库最多 40 对，共 488 对。只统计强制 strict=true、隔离单文件时在 4.4.4 省略开关下新增且同版本关闭时消失的未标注变量 TS2571，与 4.3.5 交叉对照。D 的计数包含平台代码、测试样例及缺少导入时的误报。不要将两列之差视作修复数。U、E 全为机器人发起，D 全为个人账户发起。检索第一页、标题与自动升级偏差限制了推广。

[锁文件](locks.csv)证实 U 的 1 个项目从 4.3.5 升到 4.4.3，E 的 8 个从 4.3.5 升到 4.4.2。只看根清单文本会漏掉 E04、E05 的纯锁文件版本变化和 E06 的 client 子包。9 个仓库均未改动所查 tsconfig 文件，D 组有 4 库共 7 条路径修改目标项。D01 已有 strict，写入 true 没有改变按 4.4 计算的值。D02 是唯一新增 false 的仓库。D03 在删除 false 后恢复默认。D07 写入 4 个 true。

[取消 40 份上限并采用锁版](expanded.csv)后，U 有 162 对，E 有 145 对，共 307 对，包含初筛的 137 对。共 9 个未标注变量。仍只有 E02 出现目标诊断。这里按路径列出整个仓库的可分析文件，强制严格模式只测潜在影响，不能把每个文件归到同一个实际编译单元。

### E02　在配置不变时改源码

[升级](https://github.com/omjadas/toggl-data-studio-connector/pull/230)后的 365 天有 140 次主线提交。第 26 次还在直接读取未标注异常的 message，第 27 次距升级 141 天，在[更新 ESLint 依赖的提交](https://github.com/omjadas/toggl-data-studio-connector/commit/cd69e445c469d4afaa785319b79ca990abc433ed)中同时标注 unknown 和使用 as Error。根 tsconfig 一年内未变。用第 26 次输入和锁定的 4.5.4，单独施加两种改动，合计未标注与显式 unknown 上的目标诊断。

| 处理 | 跟随严格默认 | 全局关闭 |
| --- | ---: | ---: |
| 原代码 | 1 | 0 |
| 只加 unknown | 1 | 1 |
| 只加 as Error | 0 | 0 |
| 两者都加 | 0 | 0 |

只计未标注变量会把第二行误算成解决了问题。真正消除这条诊断的是类型断言，它[不会检查运行时的值](https://www.typescriptlang.org/docs/handbook/2/everyday-types.html#type-assertions)。期间编译器多次升级，未逐次重放所有中间版本，不能断言 CI 连续失败 141 天或该提交专门为迁移而做。

## 三、讨论能否告诉我们目标

[证据索引](evidence.csv)记录 19 份标题及正文、14 条普通评论、4 条行内评论的时间、链接和摘要散列。仅 1 份标题及正文、12 条普通评论和 4 条行内评论符合严格时间门槛。PR 更新时间晚于合入不代表正文确实被编辑，只表示无法证明当时已经是现存文本。未覆盖整条评审总结、关联议题和私下讨论。单次探索性判读中，合入前只在 D01、D02 看到目标动作或赞同，**没有可确认的阶段性安排或长期限制**。没有独立双人标签，也没有偏好预测准确率。

D01 的[临时方案讨论](https://github.com/calcom/cal.diy/pull/1033#discussion_r734814427)在 allowJs 那一行，[目标选项](https://github.com/calcom/cal.diy/pull/1033#discussion_r734732287)只得到赞同。D03 和 [D06 的现存说明](https://github.com/denoland/deno/pull/12547)都回顾了过渡安排，严格时间口径分别超出 3 秒和 1 秒。另查已封存的合入消息，D03 确认先减少升级改动，D06 确认先前有关闭行为。D06 的 LSP 文件在[升级提交](https://github.com/denoland/deno/commit/935133f53af2b0efab5d22effff1239dc0e36147)加入 false，在第 303 次后续主线提交移除。Deno 是平台方，Rust 文件内的设置单列。两条都因后来的行动被找到，不能拿来评价当时能否提前判断。

## 四、误差与复现

- [初筛](summary.csv)中 D03 的两处文件有 15 → 1 个诊断。按 4.4.4 和 4.6.4 分别固定编译器，只加载 auth.service.ts，残留位置都为 1。再提供定义 CommandError 的 command.service.ts，都变为 0。单文件丢失了 instanceof 所需的本地类型。D06 等其他隔离结果未逐一修正。
- [本地模块复核](local.csv)包含 11 个快照、1,048 个文件与快照组合、68 种版本和配置组合，包含选项被拒绝的行。将目标 src 下所有 .ts 和 .tsx 放进虚拟文件系统，保留本地相对引用、路径映射及编译器自带标准库。按文件后缀区分测试，没有安装第三方项目依赖。D03 移除设置时仍有 1,177 条模块解析诊断，D02 首次支持设置时有 151 条。诊断计数受解析条件限制。未运行仓库代码、构建、插件或 CI。配置抽取只递归解析能找到的相对 tsconfig，外部、缺失、错误或循环保留未知。
- [时间窗](windows.csv)和[变更](events.csv)使用合入为起点及第一父提交时间，方向和起点见预设及追加记录。events 只记录指定路径，字符串匹配不代替配置解释。D03、D06 逆向，D02、E02 正向。D02 原分支后续活动不足，E02 有跨越观察期的历史。
- 运行环境为 Python 3.12、Node 26、Git。使用真实锁版与固定控制版共七个编译器，依赖见 [package-lock.json](package-lock.json)。从仓库根目录运行下面的 PowerShell。离线测试只读归档表。完整重放以已冻结的 Git SHA 为输入，使用独立缓存，默认经 HTTPS 读 Git，本机已配置 SSH 时可设置环境变量 V5_SSH 为 1。

```powershell
py -3.12 -B -X utf8 study/scope/v7/test_v7.py
$cache = '.work/v7'
New-Item -ItemType Directory -Force $cache | Out-Null
Copy-Item study/scope/v7/package*.json $cache
npm.cmd ci --prefix $cache --ignore-scripts --no-fund --no-audit
py -3.12 -B -X utf8 study/scope/v7/verify7.py $cache
```

本机复用 Git 对象重新运行并逐行比对 17 张结果表。verify7.py 将新表写到缓存内的 verify 目录。原始 API、评论和客户源码留在本机缓存，不入库。动态搜索结果和 PR 文本可能变化，不能保证重新检索得到同一页。抽样、身份与讨论的原始采集由 sample7.py 和 discussion7.py 实现，人工语义判读没有自动真值。
