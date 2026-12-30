# D015　第一次运行前登记

从 76 条提交按[方案](protocol.md)选出前 30 个复核，见 [screen.csv](screen.csv) 和 [compare.csv](compare.csv)。D015 的 npm 锁在同一提交从 4.3.5 到 4.4.2，原配置 strict，处理块从直接拒绝 Promise 改为仅在 err instanceof Error 时拒绝。它有一个无需外部网络即可通过真实 API 触发的输入，即给请求传入已取消的 AbortSignal。D056 另有可能的字符串重抛，但核对源码发现版本查询先检查令牌，缺令牌只会产生 Error，不能离线进入预想的下载分支。D033 没有原锁。

## 主终点

主位置取源码顺序第一个导出函数 fetchJSON。主输入为调用者在发起请求前用 AbortController.abort("navigation") 取消，传 signal 给函数。使用本机 Node 的原生 fetch 和 data:application/json 本地数据，普通单上下文 ESM 加载编译结果。该库面向网页，Node 中若无 self，仅令 self 指向 globalThis。保留 Web API 本身，检查依赖载入后仍使用宿主原生 fetch。不覆盖请求函数、异常或处理函数。此为现代运行时下的真实取消条件，不能据此推断 2021 年的部署行为。

- 首先对每种输入单独检查原生 fetch 的完成状态。若当前宿主将字符串转换为 Error 或拒绝此输入，照实记录。另测带原因对象的取消 `{kind: "navigation"}`。取消原因由公开 API 传入，无直接 throw 或伪造请求。
- 正常 JSON、无参数取消、残缺 JSON 用于对照。取消和 JSON 解析错误若为 Error，预计均拒绝。正常输入预期均成功。fetchHTML 对残缺文本应直接返回原文。
- 四个导出函数 fetchJSON、fetchHTML、fetchPOST、fetchDELETE 各自用同一套输入。后面三个是机制复核。对 POST 使用固定空对象。四个函数同一库、同一模板，合计最多一个独立案例。buildPath 是路径文本辅助函数，不计入请求分歧。
- A 使用原工程，S1 至 S4 每次只还原指定位置并加 any，U1 至 U4 原样还原只作编译对照。H 用直接父提交及原版本。先验证原工程 A、对应 S 编译结果，非零诊断单列。每个组合独立进程，按 A S H、H S A 两轮。记录成功或失败回调、返回值类型、是否收到同一取消原因、异常种类和运行版本。预期非 Error 取消在 A 成功并返回 undefined，在 S 与 H 拒绝。未运行和加载失败不算行为结果。
