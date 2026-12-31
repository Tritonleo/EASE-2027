# V22　改用局部类型断言后，两例的回调分歧仍成立

[执行前方案](protocol.md) · [20 个构建](build.csv) · [24 个输入条件](pairs.csv) · [192 条原始观测](observations.jsonl) · [第三个项目 P076](../v23/README.md)

本轮只在 Windows、Node 26.13.1 上实际运行。每个输入按开发者 A、参数 any 版 S、局部断言版 T、历史 H 和反序各跑一次。U 为升级后还原旧块但不作标注的诊断对照。除 H 用项目原有 TypeScript 4.3.5 外，其他版本均为 4.4.2。使用锁定依赖和原工程编译选项。每个断言版本都恢复原处理块，只修补触发诊断的表达式。

| 位置与触发输入 | 开发者 A | 局部断言 T | 显式 any 版 S 与历史 H |
|---|---|---|---|
| P308，配置中没有目标设备 | 拒绝，Error | 兑现，值为 Error | 同 T |
| P308，缺文件或 JSON 残缺 | 拒绝，Error | 兑现，值为 Error | 同 T |
| D015，发起请求前用字符串或对象取消 | 兑现，值为 undefined | 拒绝，保留原取消原因 | 同 T |
| D015，默认取消 | 拒绝，AbortError | 同 A | 同 A |

**P308 的断言有代价。** [原提交和输入](../v16/README.md)将直接返回错误改成抛出错误。本轮 T 使用 `return err as EzloHub`，在严格调用者中，声明为 `Promise<EzloHub>` 的成功回调实际收到 Error。更保守的 E 使用 `return err as Error`，得到 TS2740，未运行。A、S、T 的 5 份声明文件和调用者 JS 一致。正常输入只检查读取器，不触发设备发现。这个实验不能证明任意类型断言均能消除诊断，更不能把 T 当作正确修复。

**D015 的变化只涉及读取属性。** [原方案](../v20/inputs.md)的主入口是 fetchJSON，主输入为字符串取消。T 将日志中的读取改成 `(err as Error).message`，仍按原逻辑直接拒绝。四个入口逐一修改，每次只改一处。A、S、T 全部零诊断。fetchJSON、fetchPOST、fetchDELETE 的 53 份声明一致，三入口各五个输入中，6 个发生回调分歧，9 个相同。fetchHTML 的 S2、T2 均把 A 的返回类型从 `Promise<string | undefined>` 收窄为 `Promise<string>`，另有 2 个输入发生分歧，不计入同声明证据。没有把前一轮 Node 18 和 Deno 的观测算作 T 的新运行。

**能排除的解释。** 所有五个位置的 U、S 和 T 均发出同一份 JS，A 与之不同。控制流差异来自处理逻辑的选择。只看这两个案例，换用局部断言后仍能复现现象。S 和 T 的独立编译能验证现象对类型写法的敏感性，无法增加独立机制数。以 H 为参考会保留已存在的旧行为，包括 P308 的异常成功值，因此保留历史行为本身不保证正确。

## 核对与复跑

[检查程序](check.py)按原始记录重建每轮回调、值或错误、日志和顺序。144 条 A、S、H 记录均与 V16、V20 一致，48 条 T 记录与同输入的 S 记录一致。首轮汇总未按入口编号查找 U，修复下标后从头重跑。所有表均来自完成的一轮。未相加成故障率。

在仓库根目录可用以下命令。第一行只读归档。复跑依赖同级工作区原 V10、V16 和 V20 缓存，使用新的输出目录。V16 从既有 Git 对象和校验过的包恢复。V20 在依赖目录旁使用独立临时目录，不改原编译产物。程序不能自行联网补包。行为进程权限见[环境](environment.json)。

~~~powershell
py -3.12 -I -B -S -X utf8 study/scope/v22/check.py
py -3.12 -I -B -S -X utf8 study/scope/v22/replay.py ../../work ../../work/v22-reproduction
py -3.12 -I -B -S -X utf8 study/scope/v22/check.py ../../work/v22-reproduction
~~~
