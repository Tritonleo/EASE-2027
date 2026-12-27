# V1　新项目的跨版本验证

[研究结果](REPORT.md) · [事先规则](plan.md) · [逐条需求与原帖](tasks.md) · [起点说明](freeze.md) · [首次事件表](summary.csv) · [逐版数据](results/trace.csv)

## 快速核验

在仓库根目录执行。前两条检查 V1 及补测，最后一条检查单独的 Click 机制案例。只需要 Python 3.12 标准库。

~~~powershell
py -3.12 -B -X utf8 validation/audit_v1.py
py -3.12 -B -X utf8 validation/release_check.py
py -3.12 -B -X utf8 study/short.py --check
~~~

核验覆盖抽样顺序、排除分母、起点记录、版本链、评分、测试缺口、撤销、补充实验和汇总表。离线核验使用已保存的哈希和观察值，不能代替访问上游或重新执行。

## 从发行包重跑

验证环境为 Windows 11、Python 3.12.10、Git 2.49.0.windows.1。使用单独虚拟环境，与 Click 所用的 pytest 8 分开。需要 git 和 curl。下载命令会缓存 21 份 wheel 和 21 份源码分发包，使用 [版本清单](window.csv) 的 SHA-256 校验。回放会执行历史第三方源码、测试与插件，请在可丢弃的隔离环境中运行。每次指定空闲输出路径。

~~~powershell
py -3.12 -m venv .venv-v1
$python = '.\.venv-v1\Scripts\python.exe'
& $python -m pip install -r validation/requirements.txt
& $python -B -X utf8 validation/releases_v1.py .work/cache
& $python -B -X utf8 validation/run.py .work/cache .work/run-v1
& $python -B -X utf8 validation/followup.py .work/cache .work/extra-v1.json
& $python -B -X utf8 validation/audit_v1.py --run .work/run-v1 --extra .work/extra-v1.json
& $python -B -X utf8 validation/release_check.py .work/cache .work/release-check.json
~~~

最后两步重新评分并逐字节比较八个主实验文件和两个补充文件。release_check.py 从已校验的 3.4.4 发行包读取图片路径用例，比较 3.4.3 和 3.4.4。运行器也可加 --probes-only 快速调试，这种输出不含上游测试，不能通过完整核验。生成器通过 --write-summary 指定新表路径。复现请使用已提交的版本清单，无需重新选样。

## 可选来源核查

~~~powershell
& $python -B -X utf8 validation/lineage.py .work/cache .work/lineage-v1.csv
& $python -B -X utf8 validation/screen.py .work/fresh-screen
~~~

第一条使用已下载的 wheel 和 GitHub 标签归档、相邻提交对比 API，核验定制目标文件的字节及提交祖先。标签或 API 分页可能随时间变化，原始记录见 [lineage.csv](lineage.csv)。第二条重新从 GitHub 取样，可能受到限流和 issue 更新影响。原始正文只留在本地，公开表只含编号、链接、时间、哈希和判定。counts.csv 的 screened 及 frame.csv 的 read 表示进入候选列表。是否完成资格判定以 [screened.csv](screened.csv) 为准。

## 如何读原始数据

- observations.json 存储官方、源码或适配器的同版观察，另存撤销观察。step 0 是起点。official 的 unmet 表示原版尚未提供约定偏好。各任务的实际输入及可见顺序在 probe_v1.py 中。
- trace.csv 的 visible 是第一个正例，held 是剩余全部正例，boundary 是与同版原版比较的对照。eligible 是三者的合取。miss 从 0 计数。冲突或未执行时留空。withdrawn 只在有定制的可运行版本比较。changed 表示整个目标文件的字节经换行标准化后有变化。
- suites.json 按项目和版本存官方子集，按任务和版本存源码分支的结果。tests 是收集数，含跳过。added_failures 只在测试名集合摘要和跳过项相同的同版比较中计算。适配器行复用官方测试，不代表对适配器的覆盖。缺失不会折算成零。
- summary.csv 逐需求、逐实现报告连续合格的升级次数、首次事件、尝试与可评分分母。trigger_disagreement 是可见正例与独立输入及边界合取的分歧次数。样例由同一执行者设计，未做独立盲评。
- followup.json 的 M2 是文档位置干预及恢复结果，P1 是按版本比较的额外 JSON 测试及 JSON-LD 反例。两者均为事后补测。
