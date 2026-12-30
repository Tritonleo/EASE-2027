# V20　请求被取消，同样通过编译的两个版本走向不同回调

在 [ChumsInc/chums-ducks 的一次升级](https://github.com/ChumsInc/chums-ducks/commit/cf29bf93102dc745ba4ed885abafbe64b99db50d)中，TypeScript 从 4.3.5 升至 4.4.2。开发者改了四个请求函数。**给 fetchJSON 传入带对象原因的原生取消信号时，开发者版成功返回 undefined，备选版和升级前版本进入失败回调。** 同一提交的两种修法均为零诊断，53 份类型声明逐字节一致。在 Node 18、Node 26、Deno 均观察到这一结果，不涉及跨上下文加载。

[事前筛选](protocol.md) · [逐提交复核](review.csv) · [原工程编译](build.csv) · [运行前登记](inputs.md) · [主试验](pairs.csv) · [追加登记](runtime.md) · [跨运行时结果](cross.csv) · [复现步骤](reproduce.md)

## 调用者看见了什么

[升级前的函数](https://github.com/ChumsInc/chums-ducks/blob/d603cd38bcd89e14417f3d2abe967bf36d449d04/src/utils/fetch.ts#L60-L68)在 catch 中记录消息后拒绝 Promise。[开发者的新函数](https://github.com/ChumsInc/chums-ducks/blob/cf29bf93102dc745ba4ed885abafbe64b99db50d/src/utils/fetch.ts#L60-L71)只在异常满足 `err instanceof Error` 时拒绝。其余情况记录日志，异步函数执行到结尾，Promise 以 undefined 兑现。

下面是可传给真实入口的一个本地输入。完整观测用独立进程检查了原生 fetch、回调、返回值和拒绝原因的同一性，见[调用记录](invoke20.mjs)。

~~~js
const controller = new AbortController()
controller.abort({kind: 'navigation'})
const url = 'data:application/json,%7B%22ok%22%3Atrue%7D'
const outcome = await fetchJSON(url, {signal: controller.signal}).then(
  value => ['fulfilled', value],
  reason => ['rejected', reason === controller.signal.reason]
)
~~~

测试数据由研究者构造。取消通过原生 AbortController 触发。没有替换 fetch、制造额外 throw 或调用外部服务。Node 单上下文普通 ESM 加载时，为网页模块补充 self 指向 globalThis 的别名。校验模块载入前后 fetch 及相关类的身份。Deno 直接使用已有 self。所有运行均调用导出的函数，未运行完整前端或桌面应用。

| fetchJSON 的输入 | 开发者 A | 备选 S1 和历史 H | 适用环境 |
|---|---|---|---|
| 用对象取消 | 成功，值为 undefined | 拒绝，原取消对象 | 三个运行时 |
| 用字符串取消 | 成功，值为 undefined | 拒绝，原字符串 | Node 26.13.1、Deno 2.2.12 |
| 用字符串取消 | 拒绝，TypeError | 同 A | Node 18.20.8 |
| 默认取消 | 拒绝，AbortError | 同 A | 三个运行时 |
| 正常 JSON | 成功，读到对象 | 同 A | 三个运行时 |
| 残缺 JSON | 拒绝，解析错误 | 同 A | 三个运行时 |

预先登记的主输入是 Node 26 上的**字符串取消**。原生 fetch 直接拒绝并保留字符串。Node 18 对字符串给出 TypeError，恰好走入两版共有的拒绝分支。这个差异帮助区分“发生取消”和“收到非 Error 的拒绝原因”。[追加试验](cross.jsonl)分别在调用前和刚取得 Promise 后取消，字符串及对象的分支都与各自预先取消时一致。没有测量更晚到达的取消。

## 把触发条件和修法分开

[直接父和升级提交的文件清单](sources.csv)及[依赖记录](packages.csv)显示锁定版本发生跨越。相邻提交即首次修改。原配置 strict 开启，保留原有 skipLibCheck。对四个导出请求函数逐一替换，仅改变一个处理块。第五处 buildPath 生成文本，不是请求函数。它在处理块外新加的返回类型标注也保留在所有升级版中。

| 版本 | TypeScript | 全工程诊断 | 与 A 比较 |
|---|---|---|---|
| A，开发者提交 | 4.4.2 | 0 | 基准 |
| S1、S3、S4，分别还原 fetchJSON、fetchPOST、fetchDELETE 的旧块并标注 any | 4.4.2 | 各 0 | 各自产物 JS 有变，全部 53 份声明一致 |
| S2，单独还原 fetchHTML 并标注 any | 4.4.2 | 0 | 声明也改变，返回类型从 A 的 `Promise<string \| undefined>` 收窄为 `Promise<string>` |
| U1 至 U4，分别原样还原旧块 | 4.4.2 | 各 1 条 TS2571 | JS 与对应 S 完全相同 |
| H，升级前直接父 | 4.3.5 | 0 | 用于比对历史行为，其他源文件和依赖也有变化 |

A 和 H 的目标 JS 和声明分别匹配各自提交内自带的 dist 文件，比较时统一换行。**行为分歧来自控制流修改**，单加 any 不改变同一段源码的 JS。备选方案保留了这些输入下的历史行为，不能由此推断维护者意图或修复优劣。

[主试验 130 条观测](observations.jsonl)含 10 条原生基线和 120 条库调用。四个入口各五种输入，20 组中 8 组分歧，均为字符串或对象取消。[补充试验 168 条观测](cross.jsonl)只测 fetchJSON，三个运行时各七种输入、四种入口或版本、两轮逆序。全部 21 组重复稳定，10 组出现回调分歧。两次试验有重合，不合算比例。整套重跑后四份运行文件逐字节一致。

## 如何找到这个项目

1. [先固定检索规则](https://github.com/Tritonleo/Malleable-Software-Research/commit/f0b08e4)。[8 次检索](queries.csv)返回 [614 条提交记录](frame.csv)，3 次被标记为可能不完整。仅取各查询第一页。排除跨库同 SHA 的 447 条、旧项目或旧账号 23 条、同账号后续命中 52 条、自动标题 14 条和 fork 2 条。[冻结的 76 条提交](selected.csv)来自不同账号。
2. [锁定样本后](https://github.com/Tritonleo/Malleable-Software-Research/commit/7753948)才读取补丁。[初筛](screen.csv)中 26 条无匹配 TS 文件，5 条无筛查词，2 条超过 8 MiB，余 43 条。按规则复核 25 条第一优先级和 5 条第二优先级。其余 13 条不递补。
3. [211 条文件记录](compare.csv)含 207 对前后文件和 4 个新增文件。核验 Git 对象前缀。207 条可按块顺序和外层函数名作初筛，4 条结构变化，后者与新增文件仅重合一条。D058、D062 与 D057、D060 的纳入文件分别完全相同。重复模板不另算。[逐条记录](review.csv)为本轮执行者复核，未独立盲评。D056 虽有可疑重抛，缺令牌在更早的版本查询就已失败，未运行实际下载。
4. 只对 D015 恢复工程并做动态对照。[先登记原始输入](https://github.com/Tritonleo/Malleable-Software-Research/commit/48328c5)，看到 Node 26 的结果后才[登记版本与取消时机复核](https://github.com/Tritonleo/Malleable-Software-Research/commit/9c135b0)。其他未执行项目保留不确定性。

这是继 [P308](../v16/README.md) 后另一个真实升级项目中的控制流反例。四个请求函数共享同一提交和机制，只计**一个独立项目**。定向检索偏向提交者主动提及异常处理的改动。不能将它并入 V17 的随访分母，不能据此估计故障率，也没有证据表明 2021 年的真实用户在浏览器中遇到了该问题。
