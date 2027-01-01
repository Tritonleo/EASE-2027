# V25　同一个取消，库和调用者分别做了什么

**第四种修法 F 在 12 个取消条件下都拒绝并原样传回原因。商品搜索收到其中的非 Error 值，仍可能把取消处理为成功的空列表。** 唯一找到的外部直接传信号用法是无参取消，实际锁定版与四种候选在这条路径都保留列表。尚无证据证明线上存在列表误清空，也没有找到足以裁定所有自定义取消的项目要求。

[检验方案](protocol.md) · [修改差异](F1.diff) · [逐条件对比](pairs.csv) · [状态记录](state.csv) · [修复评价方法](method.md) · [不同要求下的结果](policies.csv)

## 1　四个候选和两个参照

在 D015 的 [TypeScript 4.4 升级提交](https://github.com/ChumsInc/chums-ducks/commit/cf29bf93102dc745ba4ed885abafbe64b99db50d) 上，以开发者版 A 为起点，每次只改一个 catch。S 将旧块的异常参数标为 any，T 对旧块中读取 message 的值做局部类型断言。F 来自 [V24 两个独立 AI 评阅上下文的建议](../v24/README.md)，保留 unknown，先判断是否为 Error，再重抛原值。下标 1 至 4 分别代表 fetchJSON、fetchHTML、fetchPOST 和 fetchDELETE。

~~~ts
catch (err: unknown) {
    if (err instanceof Error) {
        console.error(err.message);
    } else {
        console.error(err);
    }
    throw err;
}
~~~

另列升级前直接父 H 和真实下游锁定的后续版本 L。H 使用 4.3.5，A、S、T、F 均使用 4.4.2。L 直接加载归档的 2.4.27 版 JS，含其他改动。H、L 不参与四候选选优。

[全工程构建](build.csv)的 14 个版本均为零诊断，各生成 53 份 JS 和 53 份声明。fetchJSON、fetchPOST 和 fetchDELETE 各自单点修改时，四候选的全部声明一致。fetchHTML 的 S2、T2、F2 将 A 的 `Promise<string | undefined>` 收窄为 `Promise<string>`，单独报告。各入口 S 和 T 的 JS 完全相同，不能当成两种独立运行机制。

## 2　先确认原生请求交出了什么

Node 26.13.1，使用原生 fetch 和本地 data URL。每个条件先独立运行原生请求。发起前的九种取消为无参、字符串、对象、null、false、0、空字符串、显式 Error 和显式 undefined。取得 Promise 后立即取消另测字符串、对象和 null。这里的“发起后”不代表服务端收到了请求。三个非取消对照为正常 JSON、残缺 JSON、有效 JSON 中的业务错误字段。

[原始记录](observations.jsonl)显示 12 个条件的原生请求都用 signal.reason 拒绝。无参和显式 undefined 都产生 AbortError。保留原因按同一进程内 `Object.is(拒绝值, signal.reason)` 判断，对象必须是同一实例。跨进程只比对分支、类型、名称、值或消息和这个布尔判据。原生请求正常时只读文本，库另有解析逻辑，不能将原生文本当作库的预期返回值。

| fetchJSON | 取消时拒绝 / 12 | 拒绝且原原因 / 12 | 非取消终点同 A / 3 | 全部终点同 H / 15 | 日志同 A / 15 |
|---|---:|---:|---:|---:|---:|
| A 开发者 | 3 | 3 | 3 | 6 | 15 |
| S1 参数 any | 12 | 10 | 3 | 15 | 6 |
| T1 局部断言 | 12 | 10 | 3 | 15 | 6 |
| F1 判断后重抛 | 12 | 12 | 3 | 13 | 1 |
| H 升级前 | 12 | 10 | 3 | 15 | 6 |
| L 真实锁定版 | 12 | 9 | 3 | 10 | 15 |

- A 在九个非 Error 条件中成功返回 undefined。S1、T1、H 两次遇到 null 时，读 message 产生新的 TypeError。F1 修正了这两处相对原生请求的偏离。[L 的原始记录](later.jsonl)显示，请求前的普通字符串、空字符串和请求后的普通字符串会变成新的 Error。
- 在四个入口各自的五项基础输入中，F 与 A 都只在字符串和对象取消时出现回调分歧。其余三项终点逐入口相同。其他入口未做十项扩展检查。[摘要表](metrics.csv)只统计 fetchJSON。
- F 的日志渠道或前缀变化使 15 项中仅 1 项与 A 的两路输出一致。记录任意异常值还需单独审查日志策略。没有检验所有对象、跨上下文异常或微任务顺序，不能据此认定可直接上线。

## 3　项目究竟约定了什么

**文档与历史。** [升级时的 README](https://github.com/ChumsInc/chums-ducks/blob/cf29bf93102dc745ba4ed885abafbe64b99db50d/README.md#L662-L669) 给出 RequestInit 和 `Promise<any>`，未指定取消结果。提交说明涉及 catch 参数类型。以 [V21 固定快照](../v21/repos.csv) 为界，在 240 个第一父链提交上恢复[文件历史](inventory.csv)。按路径与文件对象去重，筛查到的 493 份均可读。26 份文档中 23 份提到请求函数，未命中取消词。31 份测试中没有函数名命中，唯一取消词匹配为语言表的 SIGNAL。关键词和路径规则见 [contract.py](contract.py)，可能漏掉别名、外部测试、无关路径和非显式约定。

[源文件与发布文件时间线](timeline.csv)针对 fetchJSON 的 catch 片段做文本分类，两者转折一致。2021-08-27 升级时从直接读 message 改成仅 Error 分支继续拒绝。2022-03-24 的[后续改动](https://github.com/ChumsInc/chums-ducks/commit/8c8c8edbdc837d2bb0c9c87e73971e63e9c63701)恢复了对非 Error 值的拒绝，字符串包装成 Error。提交时 package.json 仍为 2.4.7，[变更日志](https://github.com/ChumsInc/chums-ducks/blob/d7bcbf1d7ef817b0cd5e1a7e9887ba02e89a8af4/CHANGELOG.md#L144-L149) 将其列入 2.4.8，说明侧重泛型。后续行为支持“拒绝”的解释，无法倒推 2021 年的原始意图。

**实际调用与时间。** 库内部的 [ItemDataList](https://github.com/ChumsInc/chums-ducks/blob/a387cdfcc94c5d60dd36a12eb02cc202233a35ec/src/components/ItemDataList.tsx#L46-L105) 于 2022-03-31 出现在该历史里，使用无参取消，此时已经有了字符串包装逻辑。另有 hook 直接调用原生请求，未经过 fetchJSON。

[V21 的 272 个外部直接调用记录](../v21/calls.csv)按文件版本计数。能对齐到 D015 同源文件及同 JS 的 2.2.0 版有 29 处，均未显式传 signal。唯一传 signal 的记录属于 [b2b-products](https://github.com/ChumsInc/b2b-products/blob/43da01f16d57559818f15fe431d56046b730e5bf/src/ducks/item-search/ItemDataList.tsx#L25-L40)，清理时使用无参 abort()，[锁定的请求实现](https://github.com/ChumsInc/chums-ducks/blob/c87ace00e010a2730508a968672613e41c046e9b/src/utils/fetch.ts#L55-L81) 为 L。详见[行号](caller.csv)和[依赖对齐](../v21/paths.csv)。未覆盖所有间接引用、私有项目或实际部署。

**历史环境。** [最小消费端](consumer.ts)在 H、A 各自的原编译选项和声明下均可传 signal，也能无参取消。八种带参写法逐一报 TS2554，读取 reason 报 TS2339，见[诊断](consumer.csv)。这限制了对历史 TypeScript 输入的推断，无法排除 JavaScript、其他类型环境或外部信号。[Node 的版本记录](https://nodejs.org/api/globals.html#abortcontrollerabortreason)也把可选 reason 列为 v17.2.0 和 v16.14.0 的新增能力。

**现代平台参照。** [DOM 关于取消的规则](https://dom.spec.whatwg.org/#abortcontroller-api-integration)与 [Fetch 算法](https://fetch.spec.whatwg.org/#fetch-method)为测试原样拒绝提供依据。这里把它作为包装库可以选择的目标。项目可以约定包装成 Error 或显式表示已取消，不能仅凭平台规则替它决定。

## 4　真实商品搜索逻辑收到这些值会怎样

用 V21 归档的三个转译模块和 Redux，在 Node 中执行[商品 API](https://github.com/ChumsInc/b2b-products/blob/43da01f16d57559818f15fe431d56046b730e5bf/src/api/item-searchAPI.ts#L31-L47)、[action 与 reducer](https://github.com/ChumsInc/b2b-products/blob/43da01f16d57559818f15fe431d56046b730e5bf/src/ducks/item-search/index.ts)。测试适配器把两个固定相对地址映射到本地 data URL，原样传递参数并返回库的 Promise，增加观察回调。只另补两个本地导入的扩展名。用虚构商品 KEEP 初始化列表，搜索 NEXT，再在派发返回后立即取消。下表给出最终结果和错误类别。

| 第二次请求 | A | S1、T1、H | F1 | L |
|---|---|---|---|---|
| 无参取消 | 保留，AbortError | 保留，AbortError | 保留，AbortError | 保留，AbortError |
| 字符串取消 | 保留，TypeError | 清空 | 清空 | 保留，Error |
| 对象取消 | 保留，TypeError | 清空 | 清空 | 清空 |
| null 取消 | 保留，TypeError | 保留，TypeError | 清空 | 清空 |
| 正常返回 NEXT | 更新 | 更新 | 更新 | 更新 |
| 成功返回空数组 | 清空 | 清空 | 清空 | 清空 |

**为什么 null 最能区分修法？** A 在库层成功返回 undefined，API 解构时失败。S1、T1、H 在库层就因读 message 失败。两条路径在应用层都走拒绝动作，保留 KEEP。F1 与 L 原样拒绝 null，商品 API 对非 Error 值返回空数组，成功动作把列表清空。相同的最终列表可以来自不同错误，正确传递原因也不能单独决定最终状态。清空是否符合产品需求仍未知。

共 36 组条件，正逆序各一次。和 [V21](../v21/states.csv) 共有的 20 组状态列完全一致。V21 采用 Deno、本机 HTTP、到达后取消。本次全程禁网，取消时机与模块加载方式均不同。没有启动应用界面或证明真实卸载时清理能命中这条路径。L 加无参取消最贴近已观察用法，其他版本替换和自定义输入属于对照实验。

## 5　复核

[主方案](protocol.md)先于 F 的测试。[后续版本](later-plan.md)、[历史类型检查](caller-plan.md)与[下游检查](state-plan.md)均为看到前序结果后追加，不能当成独立预测。两个新目录中重复构建和运行，[13 份归档文件](replication.csv)逐字节相同。每份含 330 条核心及扩展观测、30 条 L 观测和 72 条下游观测。反序重复、同源函数和多个条件均不增加项目数。

在仓库根目录运行只读复核。仅需 Python 3.12 标准库，无需 Node 或历史工作目录。

~~~powershell
py -3.12 -I -B -S -X utf8 study/scope/v25/score.py
py -3.12 -I -B -S -X utf8 study/scope/v25/test_v25.py
~~~

[复核程序](score.py)检查摘要、构建、消费端、历史、160 条 V22 对照、20 组 V21 状态及四张派生表。加 `--export` 可重算派生表。两次运行只保留一份相同内容和两列摘要，单靠仓库可复核内部一致性，不能独立证明重复执行过程。

[五项自测](test_v25.py)只写临时副本。一项从空表重算并逐字节比对。另四项验证复核程序会拒绝两轮摘要不符、保留列表但错误类别被改写、仍然拒绝但原因比对被改写、评价表虚报同时满足两项要求的记录。对两种观测改动还同步更新临时摘要，确保内容检查本身能识别矛盾。这里的错误类别检查来自已读过的调用者源码，用于复核记录，并不指定产品应该怎样对待取消。

重做动态实验需要本机 V20 的 full/A、full/H 和 V21 的 run、git 历史与锁定依赖。依次执行 [run25.py](run25.py)、[later.py](later.py)、[contract.py](contract.py)、[consumer.py](consumer.py)、[state.py](state.py)，各接相同的 work 根目录和一个新的输出目录，由首个脚本创建。Node 运行时权限见[环境记录](environment.json)，写入限构建临时目录。没有安装依赖、启动服务器或调用项目脚本。代码和历史缓存未重复打包。
