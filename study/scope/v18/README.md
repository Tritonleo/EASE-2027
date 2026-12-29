# V18　P1159 在原生 Electron 中未复现分歧

在原项目锁定的 Windows x64 Electron 13.2.3、内置 Node 14.16.0 上，开发者版和备选版各两轮通过全部 37 项原测试。额外检查主进程与隔离渲染预加载脚本的两个入口、四种输入，**16 组中未见返回、异常或文件内容分歧**。升级前版本在这 16 组的观测也相同。

[事前方案](protocol.md) · [原测试逐项记录](specs.jsonl) · [完整原生观测](native.jsonl) · [逐输入对照](pairs.csv) · [环境和文件摘要](environment.json) · [V17 跨上下文结果](../v17/README.md)

## 如何解释结果

[同一处真实修改](https://github.com/de-luca/electron-json-config/commit/14da114fc55a66004823cac169f533e9e9a39415)给缺文件判断增加了 instanceof Error。每个进程另外读取一份确实不存在的文件，得到原生 ENOENT，并检查它在调用环境中是否为 Error。

| 加载环境 | ENOENT 通过当前 instanceof | 开发者 A | 备选 S 与升级前 H |
|---|---|---|---|
| Electron 主进程 | 是 | 创建文件并返回 | 同 A |
| Electron 隔离渲染预加载脚本 | 是 | 创建文件并返回 | 同 A |
| V17 普通 Node | 是 | 创建文件并返回 | 同 A |
| V17 手工 vm 与 Jest | 否 | 抛错，文件仍不存在 | 创建文件并返回 |

渲染进程启用 contextIsolation，模块及其文件系统调用都在 preload 中执行。这个条件没有产生 V17 那样的宿主错误与调用端构造器不一致。不能用“开启上下文隔离”直接预测分歧。V17 的反例仍适用于已测的跨上下文调用，**现有证据不支持原项目的默认 Electron 环境存在该故障**。未覆盖其他系统、Electron 版本、网页主世界、其他加载器或真实用户会话。

## 两层验证

1. 用 [V17 构建](../v17/P1159/build.csv)还原 A、S、H 并核对源码、依赖和编译输出。U 只作编译检查。取回 A 的原锁测试依赖，调用 electron-mocha 10.1.0 的 CLI main，使用 ts-node 10.2.1 注册器和原有的全部 spec。原测试层只跑 A 和 S。增加路径检查与 JSON 报告器，保留断言，不运行 npm 生命周期脚本。每次运行 16 个套件、37 项测试，无失败、无跳过。四次启动为同一组测试的技术重复。
2. 使用已编译的 [utils.read 与公开 factory](read18.js)，每个输入和入口有各自的文件路径及工厂缓存键。A、S、H 各两轮，逆序复测，两个环境共 12 个独立进程、96 条入口观测。缺文件时写入空对象，有效文件读回字段，残缺 JSON 抛 SyntaxError，目录抛 EISDIR。对实际内容再从进程外核对。渲染进程只加载空白本地页面，禁用页面 Node 集成，开启此旧版工厂依赖的 remote 模块，不加载外部页面。

## 初次启动问题和处理

最初把测试进程的 Windows 配置路径整体替换成临时路径，Electron 初始化时无法解析 appData，产生了错误窗口。终止本次测试进程后，保留系统标准配置路径变量，将应用 profile、临时目录和数据分开重定向。后续运行通过 Windows 私有桌面启动，不切换用户桌面，创建失败则停止，禁止回退到交互桌面。早期渲染观测有一次退出早于页面加载完成，现等待 IPC 结果和页面加载均完成。所有失败尝试均未计入结果。修正后整套运行两次，4 份结果文件逐字节一致。测试记录去除耗时、绝对路径和运行日期。

## 复现

第一行使用标准库核对已存证据。第二行会启动历史 Electron，需要 Windows x64、可创建私有桌面的普通交互会话、Python 3.12、Node 26、npm、Git 和 curl。启动前验证 [Electron 发行包摘要](https://github.com/electron/electron/releases/download/v13.2.3/SHASUMS256.txt)，使用独立缓存。不要把私人文件放入缓存。代码通过 CLI 传入本地文件，不需要打开网页。

~~~powershell
py -3.12 -B -S -X utf8 study/scope/v18/test_v18.py
py -3.12 -B -S -X utf8 study/scope/v18/run18.py .work/native/v18
~~~

可设置 V5_SSH=1 使用已配置的 GitHub SSH。默认写入缓存中的 replication 并核对存档。--record 仅用于维护结果。已在本机复用缓存验证，未在独立设备上复现。
