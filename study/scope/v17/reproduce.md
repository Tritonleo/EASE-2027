# V17 本地复核

在仓库根目录执行。PowerShell 示例按 Windows x64、Python 3.12.10、Node 26.13.1 和 npm 11.20.0 编写。完整运行需 Git、curl、npm 及公共源码访问。可选用已配置的 GitHub SSH，设置 `$env:V5_SSH='1'`。首次获取的是固定提交和 npm 包，运行输入不含真实凭据。不运行第三方项目安装脚本、测试命令或工作流。

## 只读检查

~~~powershell
py -3.12 -B -S -X utf8 study/scope/v17/test_v17.py
~~~

涵盖选位、分层、窗口、22 条复核、全量基线、编译、两轮顺序、回调、文件状态与 Jest 结果。检查不访问网络，不启动被测程序。

本机复核记录如下。静态阶段复用原 V14 缓存，重建的 17 张表均逐字节一致。两项主进程实验分别从原缓存和空缓存重建，各自 7 个文件均与存档一致。Jest 复用固定工具安装重跑，12 个进程的观测文件一致。没有把复跑计为新增项目。

## 单独复现两个运行时案例

建议使用独立的短路径缓存。运行脚本在同级 v14 目录寻找既有 Git 对象，缺失则按固定提交取回浅历史。**单独跑动态复现不需要先跑 V14**。默认输出到 v17 缓存的 replication 目录，与存档逐字节比较。维护用的 --record 才会写回仓库。若另行全量重建 V14，使用独立缓存，避免混用浅历史。

~~~powershell
$v = 'study/scope/v17'
$c = '.work/runtime/v17'
py -3.12 -B -S -X utf8 "$v/run17.py" $c P1159
py -3.12 -B -S -X utf8 "$v/run17.py" $c P1026
~~~

- [构建](build17.py)从锁文件验证包的 integrity，记录来源和 SHA-256。提取普通 JS、类型与配置，按原 tsconfig 编译，指定 LF 和纯文本诊断。记录所有编译 JS 与 d.ts 的相对路径和内容摘要之汇总，不比较源映射。AST 的 UTF-16 区间仅替换目标 catch。U 与 S 的 JS 相同，A 与 S 的目标 JS 不同。
- P1159 恢复所有顶层 @types、Electron 声明及其嵌套 Node 声明，另恢复历史编译器。Electron 的可执行程序未安装。P1026 恢复运行依赖、顶层 @types、测试导入及必要传递依赖。完整编译二者原项目包含范围，实际执行目标导出函数，未运行整个应用。
- [调用端](run17.py)只传最小系统环境。Node 权限基础配置禁止网络和写入，按案例额外开放临时数据目录写权限或网络权限。P1026 的进程有网络权限，实验代码仅访问本机动态端口，监听器核验客户端地址、方法、路径和请求体。对照共用两轮，每一轮按顺序启动并发独立进程，第二轮逆序。每轮真实等待约 60 秒。保留输出和状态，将随机本机端口和 Node 警告中的进程号分别替换为 `<loopback>` 与 `<pid>`。不同 Node 版本或系统的诊断、告警和目录读取行为可能变化。
- 环境、清单和原始记录分列在 [P1159](P1159/) 与 [P1026](P1026/)。同一主机重复一致只能说明本次条件下可复现。每轮替换临时目录，未做跨设备或操作系统验证。

## Jest 条件

~~~powershell
$j = "$c/runner"
New-Item -ItemType Directory -Force $j | Out-Null
Copy-Item "$v/runner/package*.json" $j
npm.cmd ci --prefix $j --ignore-scripts --no-bin-links --no-fund --no-audit
py -3.12 -B -S -X utf8 "$v/runner17.py" $c
~~~

[脚本](runner17.py)重新编译并核对 JS 摘要。每次复制未修改的产物和项目清单，运行固定版本 Jest 的 Node 测试环境，禁止网络，只可写临时文件和临时缓存。保留测试输出的 JSON 与进程状态，不将 Jest 的耗时进度文本作为观测。

## 重建筛查和随访

先按 [V14 复现说明](../v14/README.md)建立完整 .work/v14 缓存。本次使用此前已建好的 V14 历史。下列步骤重建 17 张表，其中手工复核依据是固定的 [review.csv](review.csv)。回放没有重新做独立标注。

~~~powershell
$old = '.work/v14'
foreach ($stage in 'forecast17','follow17','emit17','score17') {
    py -3.12 -B -S -X utf8 "$v/$stage.py" $old
    if ($LASTEXITCODE -ne 0) { throw $stage }
}
Get-ChildItem .work/v17/replication -File -Filter '*.csv' | ForEach-Object {
    if ((Get-FileHash $_.FullName).Hash -ne (Get-FileHash "$v/$($_.Name)").Hash) { throw $_.Name }
}
~~~

第一步复用 V12 的预报和直接返回检测。第二步只给跟踪器原位置、源文件和标识，跟踪最长一年，再按时间戳截取 30 天。第三步对可配对的位置以升级时 TypeScript 作统一的单文件转译筛查，使用 ES2019、CommonJS、去注释。该筛查不证明语义等价，也不代替真实提交的整库编译。最后按人工复核表重算全部基线和重叠记录。标记 1 表示确有局部修改，0 表示复核为未改，留空表示不确定。窗口不足且未观察到修改也算未知。
