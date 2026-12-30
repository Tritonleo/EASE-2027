# V20 复现

本轮使用 Windows x64、Git、Python 3.12.10 标准库、Node 26.13.1 和随 Node 安装的 npm 11.20.0。以下在仓库根目录执行。离线检查不要求有第三方项目。其余命令会重建仓库内的相应记录，可在单独工作副本里执行。

## 离线检查

~~~powershell
py -3.12 -B -S -X utf8 study/scope/v20/test_v20.py
~~~

覆盖冻结样本的重复筛选、提交与文件次序、版本和构建判据、原始进程观测与汇总表的一致性。不会把未执行提交判为阴性，也不能代替对筛查理由的人工复核。

## 只复现 D015

先读 [inputs.md](inputs.md)。工作目录选新的短路径，避免旧的 node_modules 和编译产物。只需要仓库中的登记数据和脚本，**无需重搜 GitHub 或下载另外 75 个项目**。

~~~powershell
$v = 'study/scope/v20'
$cache = Join-Path $env:TEMP ('v20-' + [guid]::NewGuid().ToString('N'))
foreach ($step in 'restore20','build20','run20') {
    py -3.12 -B -S -X utf8 "$v/$step.py" $cache
    if ($LASTEXITCODE -ne 0) { throw $step }
}
Import-Csv "$v/pairs.csv" | Format-Table entry,input,A,S,H,diverge
~~~

1. [restore20.py](restore20.py) 只读取 Git 对象。直接父为 d603cd38，升级提交为 cf29bf93。保存源码、配置、两套 npm 锁和已提交目标文件的摘要。两版均执行 npm ci，关闭安装脚本、审计、可执行文件链接。早期尝试忽略 peer 依赖缺少 10 个依赖，未用其编译。正式恢复按原锁安装，A 为 788 个、H 为 827 个，另外 1 和 5 个缺项均为可选依赖。安装和下载需要联网。
2. [build20.py](build20.py) 使用 [positions.csv](positions.csv) 中预先解析的位置和摘要核对原文。按原配置整工程编译，不改 JSX、库或声明检查策略。在 dist 中增加仅用于 Node 模块识别的 package.json，内容仅设置 type 为 module，JS 不经再次转换。对照用产物不混用 node_modules。每个工程的依赖在其上一级目录。
3. [run20.py](run20.py) 启动普通 Node 子进程，使用本地 data: URL，不读取令牌或连接外部服务。先查原生基线，再运行 [invoke20.mjs](invoke20.mjs)。结果写入 observations.jsonl 和 pairs.csv。每个进程最后一行由脚本解析，前面的应用日志保留。环境缺失和模块加载失败使实验停止。

已从另一个空工作目录单独执行这三步，重新获取 Git 对象、安装原锁依赖、编译 10 个版本及执行 130 条观测。sources.csv、packages.csv、build.csv、observations.jsonl、pairs.csv 与初次运行逐字节一致。同一台机器的 npm 下载缓存可复用。本次检查验证独立重建流程，未增加独立样本。

## 追加复核

在同一终端继续。下列第一步下载固定的便携命令行运行时，在缓存内校验并解包，不更改全局安装。SHA-256 取自 [Deno 2.2.12 归档摘要](https://github.com/denoland/deno/releases/download/v2.2.12/deno-x86_64-pc-windows-msvc.zip.sha256sum)及 [Node 18.20.8 发布清单](https://nodejs.org/dist/v18.20.8/SHASUMS256.txt)。Deno 只允许读取缓存内文件，禁止运行时下载依赖。三个运行时的观测与 [runtime.md](runtime.md) 逐项对应。

~~~powershell
foreach ($step in 'engines20','cross20') {
    py -3.12 -B -S -X utf8 "$v/$step.py" $cache
    if ($LASTEXITCODE -ne 0) { throw $step }
}
py -3.12 -B -S -X utf8 "$v/test_v20.py"
~~~

## 复核定向检索

[frame20.py](frame20.py) 从公开提交检索页提取 [frame.csv](frame.csv)。从该 CSV 重算样本用离线检查即可。在线重新检索时返回排序、镜像、缺失和总数可能改变，应在单独副本中比较 [queries.csv](queries.csv) 摘要，不能用新结果覆盖原批次。原搜索响应含作者信息，未入库。

从已提交的 [selected.csv](selected.csv) 开始，screen20.py 将补丁缓存在工作目录的 patch 子目录，按 [protocol.md](protocol.md) 列出前 30 项。inspect20.py 需在缓存目录的同级 v14/node_modules/ts494 放置 TypeScript 4.9.4，沿用此前筛查环境。脚本从提交及其第一父取文件，对照补丁内的对象 ID 前缀。按块次序和作用域粗配，[clauses20.cjs](clauses20.cjs) 只做标准化转译。结构变化单列。该步骤不代表实际配置编译。若上游项目已不可读，保留缺失信息。命令如下。

~~~powershell
foreach ($step in 'screen20','inspect20') {
    py -3.12 -B -S -X utf8 "$v/$step.py" $cache
    if ($LASTEXITCODE -ne 0) { throw $step }
}
~~~
