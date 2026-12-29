# V14　保留局部断言，还是给捕获参数加 any？

**在一个独立项目中，两种升级方案起初给出同样的诊断、JavaScript 和类型声明。约 210 天后，参数改为 any 并删除原断言的方案会多报一个 TS2322。** 开发者实际保留了原断言，没有引入这个错误。另一个可比项目的目标文件一年内未改。没有观察到对捕获变量的新增直接读取。

这次差异来自已有值的去向改变。它与 [V13 的 Yup 案例](../v13/README.md)方向相反。V13 中参数 any 会掩盖新增属性读取的诊断。V14 中只改参数不会多报错，删掉断言才失去后续赋值需要的类型信息。两条轨迹各来自一个项目，不足以推断哪种方案通常更好。

[取样与判据](protocol.md) · [升级前比较](forecast.csv) · [真实随访](windows.csv) · [编辑回放](replay.csv) · [类型与输出](mechanism.csv) · [查重](related.md)

## 一次真实改写中的差别

P1012 的 [Khafra-Bot 升级](https://github.com/KhafraDev/Khafra-Bot/commit/c9a81449dc32aa2fbce088f72c941fd80b6c705e)将 TypeScript 从 4.3.5 升到 4.4.2。工具函数 dontThrow 把异常作为二元组第一项返回。升级时保留了 Error 断言。第 51 次后续提交[重写了这个函数](https://github.com/KhafraDev/Khafra-Bot/commit/a7cbd1db105c06b690a2a23cac4a5effa3ceee2e)，增加了可选日志。异常先赋给局部变量 err，随后返回。err 的声明允许 Error 或 void，返回元组的第一项只允许 Error 或 null。

下面固定编辑后的工程、实际锁定的 TypeScript 4.6.3 及相同的旧依赖声明。四种主比较仅改变一个捕获变量及其直接断言。E 是看到结果后增加的机制检查。表中类型均来自编译器在对应表达式的实际判断。

| 改法 | 捕获参数 | 赋值右侧 | 返回元组首项 | 处理块诊断 |
|---|---|---|---|---|
| A　原代码，保留局部断言 | unknown | Error | Error | 无 |
| B　标注 any，保留局部断言 | any | Error | Error | 无 |
| C　标注 any，删除局部断言 | any | any | void 或 Error | 第 25 行 TS2322 |
| D　仅删除局部断言 | unknown | unknown | void 或 Error | 第 24、25 行 TS2322 |
| E　在 C 的返回位置加 Error 断言 | any | any | Error | 无 |

比较 **B 和 C** 可以排除只改捕获参数造成差异的解释。给 err 赋一个有 Error 类型的值后，返回时编译器能排除 void。赋给它一个 any 时，这个位置仍允许 void。E 消除了诊断，但不能说明被抛出的值在运行时一定是 Error。各改法在同一文件版本内生成的 JS 和声明一致，目标文件没有其他诊断。没有执行项目代码或验证运行时行为。

### 这个结论能经受哪些检查？

- [真实窗口](visits.csv)内逐次核对 81 个目标文件快照。P1012 的文件只改过一次。路径与函数名保持，处理块发生较大变化，自动匹配强度为弱。[单人复核](review.md)按相同用途保留。排除这次对应后，两库都没有可评估的后续编辑。P1102 的 [icq-notify-action](https://github.com/fabasoad/icq-notify-action/commit/1f829726472da2014c80900d0566912f45721557) 始终使用局部尖括号断言，未改文件不能用于估计再编辑效果。
- [回放](replay-conditions.csv)按[当时锁版](locks.csv)检验，编辑前 4.4.3 无差异，编辑后 4.6.3 出现上述差异。升级版 4.4.2 无法解析编辑后整个工程，固定升级版的两项整工程回放记为不可判定。仅用目标文件的严格工程复现差异，但各有未解析导入，单独列出。项目历史扫描的 4 份有解析错误的源文件版本均在目标外。
- [事后交叉检查](mechanism.md)固定 4.6.3，将编辑前后两个目标文件分别置于两个工程版本中。差异只随目标文件改变。固定编辑后工程时两个文件的未解析导入及其他诊断均为零。把新文件放回旧工程时有一个缺失导入，四种主改法受影响相同。这能区分目标文件与其他项目变动，不能把整个函数改写的效果归给单个历史语句。
- [独立命令行检查](cli14.py)手写一个合成例子，直接调用原版 tsc，绕过研究使用的编译器封装。4.4.2、4.6.3、5.1.6 的 [15 个条件](cli.csv)都复现上述诊断模式。它们不增加自然样本数。

## 从 210 个仓库到两次可比升级

先按 [7f8b387](https://github.com/Tritonleo/Malleable-Software-Research/commit/7f8b387) 确定取样和停止规则。GitHub [17 个检索窗口](queries.csv)返回 [1,060 条旧提交记录](frame.csv)，其中 8 个窗口标记为可能不完整，含全部用语窗口。执行历史重复、镜像、账户、标题与生态筛选后，保留 210 库，无剩余候补。[8b3c7b9](https://github.com/Tritonleo/Malleable-Software-Research/commit/8b3c7b9) 先提交旧样本，再查后续历史。

| 检索组 | 入选仓库 | 通过根配置和锁初筛 | 有效旧工程 | 有未标注捕获变量的仓库 | 未标注位置 | 直接断言仓库 | 直接断言位置 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 异常处理用语 | 15 | 1 | 1 | 1 | 13 | 1 | 1 |
| 版本 | 195 | 106 | 105 | 33 | 162 | 2 | 3 |

[初筛](screen.csv)后有一库配置报 TS5010。余下 [106 个旧工程](baseline.csv)按源文件、配置、清单和锁文件指纹只有 92 份不同输入，含未标注变量的 34 库有 32 份输入。[命中的 3 库](casts.csv)输入彼此不同，4 处都是 Error 断言。P1166 一库占两处，在规定窗口未检出符合条件的升级。检索偏向特定版本与用语，不能据此估计生态发生率。

- [主样本](history.csv)中两次升级的直接父仍有同一位置，文件对象未变。先按 [312c456](https://github.com/Tritonleo/Malleable-Software-Research/commit/312c456) 封存 [A 至 D 的比较](conditions.csv)。仅 D 在 P1102 读取 message 时出现 TS2571。初次恢复声明仍有三个导入未解析。[补查根选择器](sensitivity.md)后核验 [4 项旧锁包](root-packages.csv)，两个文件在 A 和 C 下均无诊断，JS、声明均一致。[d32422b](https://github.com/Tritonleo/Malleable-Software-Research/commit/d32422b) 提交[补查结果](root-conditions.csv)后查看升级后实现。
- [补查组](extension.md)在旧筛查少于 4 个命中仓库时启动。另 31 库里，8 库未检出跨版，4 库历史止于发布前，2 库无法在第一父链确认起点。[17 次升级](late/history.csv)中 P1184 与 P1069 输入相同，[16 个不同的升级直接父](late/identity.csv)均未检出直接断言。其余没有旧捕获位置的项目仍可能后来新增整个处理块。
- 升级窗口为 2021-08-26 至 2022-08-25，按根锁第一次从 4.3.x 进入 4.4 至 4.9 的稳定版取样。随访采用第一父提交链和 365×24 小时，两库均有覆盖终点的历史。两次升级和 30 天内均无处理块改动。全年后续提交数分别为 51 和 28。[配置记录](settings.csv)显示严格异常检查一直有效。没有独立评阅或开发者意图标注。

## 复现

在仓库根目录运行。第一条仅用 Python 3.12 标准库。完整回放还需要 Git、Node、npm 和公开源访问权限，沿用 V13 锁定的编译器。可选设置 `$env:V5_SSH='1'` 使用已配置的 GitHub SSH。

~~~powershell
py -3.12 -B -S -X utf8 study/scope/v14/test_v14.py
$cache = '.work/v14'
New-Item -ItemType Directory -Force $cache | Out-Null
Copy-Item study/scope/v13/package*.json $cache
npm.cmd ci --prefix $cache --ignore-scripts --no-fund --no-audit
py -3.12 -B -X utf8 study/scope/v14/rebuild14.py $cache
~~~

[重建脚本](rebuild14.py)按已保存的检索元数据重新选样，以固定历史指针抓取 Git 对象，先比对旧输入，再回放升级与后续。它只写缓存下的 replication 目录。可在缓存路径后指定阶段，依赖上游表的阶段需先完成上游。可单独指定 cli 来运行最小示例。客户项目不会被执行。复用本地缓存分阶段核对 **47 张表、3,036 行**，逐字节一致。表数包含空表，行数包含分阶段重复记录及探针。未做全量冷启动，未重新发起浮动搜索，未独立复核人工匹配。
