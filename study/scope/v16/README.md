# V16　同为零诊断，Promise 走了不同的回调

[执行前登记](protocol.md) · [编译结果](build.csv) · [逐输入对照](pairs.csv) · [调用代码](caller.ts) · [完整进程记录](observations.jsonl)

**最小复现**　在当前目录准备内容为 `{}` 的 fixture.json，使用 [bblacey/ezlo-hub-kit 的公开 API](https://github.com/bblacey/ezlo-hub-kit/blob/404d7b9bcedbeccb43e29532d5f51fd7ecf5adf9/src/EzloHub.ts#L126-L138) 调用以下表达式。调用者由研究者编写，真实的 [ConfigFileResolver](https://github.com/bblacey/ezlo-hub-kit/blob/404d7b9bcedbeccb43e29532d5f51fd7ecf5adf9/src/CredentialsResolvers/ConfigFileResolver.ts) 读取文件，找不到名为 demo-hub 的记录。模块、函数和异常均未替换。

~~~ts
EzloHub.createHub("demo-hub", new ConfigFileResolver("./fixture.json")).then(
  (hub: EzloHub) => record("fulfilled", hub),
  error => record("rejected", error)
)
~~~

开发者修法将 Error 传给失败回调。模拟修法将 Error 传给了标注为 EzloHub 的成功回调。两版在 TypeScript 4.4.2 下都无诊断，全部 5 份声明文件内容相同，公开方法都声明返回 `Promise<EzloHub>`。两版调用端也都在 strict 下无诊断，产生同一份 JS。

## 三个真实快照和一个替代方案

| 版本 | 来源和处理 | TypeScript | 库诊断 | 缺少设备记录时的结果 |
|---|---|---|---|---|
| H | [升级前](https://github.com/bblacey/ezlo-hub-kit/tree/9e0e0614a385cd59b6fe16fc3aca3e12222cdfcc)，保留 return err | 4.3.5 | 无 | fulfilled，值为 Error |
| U | [升级提交](https://github.com/bblacey/ezlo-hub-kit/commit/da39a48fafa2471cd4fdcab88c5d813894308f07)，原样保留 return err | 4.4.2 | TS2322 一条 | 仅作静态对照 |
| A | [后续真实修改](https://github.com/bblacey/ezlo-hub-kit/commit/404d7b9bcedbeccb43e29532d5f51fd7ecf5adf9)，throw err | 4.4.2 | 无 | rejected，原因为 Error |
| S | 以 A 为基准，将这一处改回 return err 并标注 catch(err: any) | 4.4.2 | 无 | fulfilled，值为 Error |

从 H 到 U，仓库树只改了锁文件，锁文件依赖表只变了 TypeScript。U 到 A 改动 package.json 和 EzloHub.ts，后者只把 return err 改成 throw err。主比较 A 与 S 共用相同项目配置、包元数据及依赖。U 与 S 发出的五个 JS 文件内容一致。H 与 S 部分 JS 字节不同，在所测输入上的回调走向一致。

在 async 函数内，返回一个普通 Error 对象会使 Promise 成功兑现，抛出它则使 Promise 拒绝。升级后捕获变量的类型是 unknown，直接把它作为 EzloHub 返回会触发 TS2322。加 any 让编译器接受该返回值。**回调分歧来自保留 return 与改为 throw 的选择**，any 注解编译时会被擦除。这个例子也将延续旧行为与对齐开发者选择区分开来。

## 输入与终点

- 主输入为空对象，补充输入为缺少文件和残缺 JSON。三者均由真实读取器产生 Error，在设备发现之前失败。同一输入的错误正文一致，三次比较均为 A 进入失败回调、S 和 H 进入成功回调。调用端主动接收两类回调，因此进程均正常退出。
- 正常对照只调用读取器的 credentials，读入一条合成记录，三个版本均取得相同设备编号。未验证真实设备连接成功路径，也未使用真实配置文件、令牌或网络。
- 每种输入依次对 A、S、H 和反向顺序各运行一遍，共 24 个全新进程。每版本重复记录一致。保留 stdout、stderr、退出码与回调，临时工作目录在堆栈、缺文件消息及其 JSON 表示中统一写成 `<run>`。初次核验发现 JSON 转义后的绝对路径未被替换，修正路径处理后完整重跑。回调和对象判断未依赖该处理。
- [V10](../v10/review.csv) 已记录此处修改。查阅过源码，因已知返回与抛出不同而专门选择它。三种输入是同一个项目、同一个位置的一种机制，不能当成三个独立发现。S 是构造的备选方案。真实历史提交和本地可触发的差异均可核验，未查证线上用户曾遭遇此故障。此例独立于 [V15](../v15/README.md)，不改动 V12 的分母。

## 复现

在仓库根目录执行。第一行只查已有材料，第二行重新编译和运行，将缓存中 replication 目录的 7 个结果文件与存档逐项比较。--record 会改写存档。本机复用旧缓存、另从空缓存获取源码和依赖的两次复跑均与存档一致。

~~~powershell
py -3.12 -B -S -X utf8 study/scope/v16/test_v16.py
py -3.12 -B -S -X utf8 study/scope/v16/run16.py ../../work/v16
~~~

[环境](environment.json)为 Windows x64、Node v26.13.1、Python 3.12.10，另需 Git 和 curl。支持复用同级 v10 Git 缓存。冷启动可设置 V5_SSH=1 使用已配置的 Git SSH。取回[锁定源码](sources.csv)与[53 个包路径](packages.csv)，包含两个编译器、运行时依赖闭包、全部顶层 @types 和嵌套版本。按历史锁文件的 integrity 校验，并记录归档 SHA-256。省略无关开发工具，不运行安装脚本、CI、设备发现或第三方服务。按原 tsconfig 构建全部 src 的 CommonJS 主入口，仅指定 LF 和纯文本诊断。调用者独立使用 4.4.2 编译，含 H 的调用者。运行进程限制为临时树只读，禁用网络、写出及子进程。不同平台或 Node 版本的原始栈和系统报错可能有差异。
