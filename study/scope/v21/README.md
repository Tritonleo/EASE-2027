# V21　取消请求会清空真实应用的商品列表吗？

**没有证实 D015 在真实版本和原有调用方式下导致错误的业务状态。** 找到了使用同一请求文件的下游，也找到了把取消信号传到请求函数的下游。两者没有重合。商品搜索回放显示，改变取消原因或依赖版本，确实能改变实际的 Redux 列表。

[取样方案](protocol.md) · [应用与库的源文件](sources.csv) · [运行前登记](inputs.md) · [状态表](states.csv) · [逐次输出](observations.jsonl)

## 下游取证

- 公开 npm 包名接口查询返回 404，不能据此推断过去未发布过。GitHub 默认分支对完整包名的搜索仅返回一个导入和一个变更日志，包名加 AbortController 未命中。提交检索返回 4 条。组织目录接口限流后，以公开仓库搜索取得 [74 个仓库及固定提交](repos.csv)。历史锁文件中有旧账号路径，实际版本按 Git 对象确认。
- [历史扫描](scan.csv)覆盖 4,983 条可达提交记录，对 28,587 份源码或依赖元数据文件内容做关键词筛查。按库内文件版本计数，仓库间可重复。含包名的有 22 库，包括库自身。[直接调用](calls.csv)共 272 个文件版本内的调用点，来自 15 库、98 个仓库与文件对象组合。其中 69 处没有传入可选配置，202 处是未带 signal 的固定配置，1 处显式传入 signal。不同修改版本可能重复同一逻辑，不能当作 272 个独立使用者。
- 将导入与同一快照的根锁对齐。[14 库有直接调用与历史锁版本相连](paths.csv)，4 条文件版本内的调用未在第一父链上同时匹配依赖，不推定版本。[快照表](snapshots.csv)将相同依赖指针和相同命中文件集合合并，留首个提交和出现次数。离线核查发现 website-menus 和 b2b-products 各有一份相同文件，计数已按仓库和对象共同匹配，修正两行，传入信号的调用数不变。
- [wo-shipping](https://github.com/ChumsInc/wo-shipping/tree/eed575cc599315361559078a54ee155868a06f62) 和 [direct-labor](https://github.com/ChumsInc/direct-labor/tree/16b602241d1e308dd91ad60f12cb61399685bce8) 的部分历史提交锁定 [2.2.0](https://github.com/ChumsInc/chums-ducks/commit/38ec1aef688b9b87f33418353c15bff63fe6cbd7)。[版本核对](versions.csv)确认其请求源文件和生成 JS 的 Git 对象均与 V20 的 2.1.0 相同。已查直接调用未传取消信号。仅做静态检查，未执行这些应用。
- 只有 [b2b-products 的商品搜索](https://github.com/ChumsInc/b2b-products/tree/43da01f16d57559818f15fe431d56046b730e5bf/src/ducks/item-search) 直接传入信号。其锁指向 [2.4.27](https://github.com/ChumsInc/chums-ducks/blob/c87ace00e010a2730508a968672613e41c046e9b/dist/utils/fetch.js)。这一版本会继续拒绝非 Error 对象，并把字符串包装成 Error。它已经改变了 D015 的处理方式。

检索以同一组织公开仓库为主。按已识别的 ES 模块直接导入和调用检查，可能遗漏动态引用、间接转发、其他组织、私有应用及不可见历史。锁文件只能确认源码快照声明的依赖，不能证明当时部署的产物。

## 商品搜索的 40 次本地回放

实际组件 ItemDataList 在清理时调用无参 abort()。回放从 itemSearchAction 开始，经过 [loadItemSearchAPI](https://github.com/ChumsInc/b2b-products/blob/43da01f16d57559818f15fe431d56046b730e5bf/src/api/item-searchAPI.ts) 和真实库函数，最后运行[项目的商品搜索 reducer](https://github.com/ChumsInc/b2b-products/blob/43da01f16d57559818f15fe431d56046b730e5bf/src/ducks/item-search/index.ts)。先用虚构商品 KEEP 填充列表，再搜索 NEXT。收到第二次本机读取请求后，在服务返回前取消。每个条件两轮逆序，各用独立进程。两轮完全一致。

| 第二次请求 | 真实锁定 L，2.4.27 | 替换为 D015 开发者 A | V20 备选 S1、升级前 H |
|---|---|---|---|
| 无参取消，组件原有方式 | 拒绝，保留 KEEP | 拒绝，保留 KEEP | 拒绝，保留 KEEP |
| 传对象取消，额外条件 | 成功，列表变空 | 解构失败，保留 KEEP | 成功，列表变空 |
| 传字符串取消，额外条件 | 拒绝，保留 KEEP | 解构失败，保留 KEEP | 成功，列表变空 |
| 成功返回 NEXT | 列表变为 NEXT | 列表变为 NEXT | 列表变为 NEXT |
| 成功返回空结果 | 列表变空 | 列表变空 | 列表变空 |

表中成功、拒绝指 Redux 动作的 resolved 或 rejected。所有回放结束时 loading 均为 false。对象取消时，A 在库内返回 undefined，API 层取 result 触发 TypeError，进入失败处理。S1、H 和 L 把对象向上传递，API 层遇到非 Error 会返回空数组。应用随后派发成功动作，列表被覆盖，结果与真正的空响应相同。**库的成功分支在上层可能变成失败，反向也成立。**

使用 Deno 2.2.12、原锁 TypeScript 4.7.3、Redux 4.2.0 和 redux-thunk 2.4.1。只转译三个原始模块，按入口映射切换请求函数。未编译或运行整套前端，未渲染组件，未证明界面一定会在请求进行中触发清理。记录的是内存切片，未接触真实服务、账号或业务数据。测试没有直接改写原始应用逻辑。替换版本和自定义取消原因均为研究条件，缺少据此认定实际故障的业务约束及可达性证据。

## 离线复核

在仓库根目录仅运行以下检查。它只读取归档表格与日志，无需网络或第三方代码。

~~~powershell
py -3.12 -B -S -X utf8 study/scope/v21/test_v21.py
~~~

归档包括 Git 摘要、[依赖摘要](packages.csv)、[转译摘要](emit.csv)和观测。发货清单的附加设想已停止，未执行。
