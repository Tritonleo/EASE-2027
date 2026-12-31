# V23　P076 成为第三个项目级回调反例

**缺少仓库上下文时，声明返回 `Promise<number>` 的同一个函数，开发者版拒绝，另两种均通过类型检查的修法却成功返回 undefined。** 差异可以在本地进程里触发。没有运行 Action 工作流、向服务发送请求或修改任何远端资源。没有证据表明正常托管运行会缺少这个上下文。

[筛选规则](protocol.md) · [执行前的 P076 方案](p076-plan.md) · [构建结果](build.csv) · [开关对照](option.csv) · [运行对照](pairs.csv) · [逐轮记录](observations.jsonl)

## 1　样本从哪里来

- V20 剩余 13 个合格补丁逐项检查，未验证出新案例。D054 改了 Axios 判断，未找到符合要求的原生离线输入。D040、D048、D063 的 diff 与 D038 重复。详见[逐项判断](review.csv)。
- 另查本地 V8、V9 中升级记录有效且旧配置严格的项目，包括补查组。只检查跨版提交本身的 TS/TSX 改动。[32 条记录](local.csv)里 31 条可读，P027 缺对象，9 条命中启发式筛查。P218 等 5 条的差异文件摘要相同。人工核对后选出 P076。项目在旧研究里已出现，这是新验证的第三个独立项目，不能当作新盲测样本。筛选是在看到旧样本结果后追加，可能遗漏上下文不足的改动。
- 新公开检索只保留[原始顺序和公开标识](search.csv)与[冻结顺序](frame.csv)。在 [6 个组合](protocol.md)后附 `committer-date:2021-08-26..2022-08-25 is:public`，每组返回 21、50、18、10、50、50 条。中途遇到服务限流，暂停后完成检索。199 条记录经 [freeze.py](freeze.py) 留下 48 个账号，可能含同 SHA 和非 TypeScript 提交。已在旧缓存找到第三例，本轮止于冻结，未提取这批新补丁。不能将其记作 48 个已验证项目或阴性结果。

## 2　单点比较

[sepulsa/post-integration-action 的升级提交](https://github.com/sepulsa/post-integration-action/commit/62fec880948ed81c288c61d9d211ea2aede42fed)于 2021-12-03 把锁定 TypeScript 从 4.3.5 升到 4.5.2。原配置严格。[目标函数](https://github.com/sepulsa/post-integration-action/blob/62fec880948ed81c288c61d9d211ea2aede42fed/src/environment.ts)在准备参数时读取仓库上下文，旧版遇到异常就记录警告并返回其 status。开发者改为只对 RequestError 返回 status，其他异常继续抛出。

| 版本 | 唯一目标块的处理 | 原配置编译 | 缺仓库上下文 |
|---|---|---|---|
| H | [升级前直接父](https://github.com/sepulsa/post-integration-action/blob/188016edcfbb7167cd48191375dab75c850e6ab0/src/environment.ts)，旧工具链 | 零诊断 | 兑现，undefined |
| Hnew | H 原树和依赖，仅切换到新编译器 | 全工程 6 条，目标处 2 条 | 仅静态 |
| U | 在升级提交恢复旧块 | TS2345、TS2571 | 仅静态 |
| A | 开发者提交 | 零诊断 | 拒绝，普通 Error |
| S | 在 U 的捕获参数标注 any | 零诊断 | 兑现，undefined |
| T | 在 U 中给日志参数断言 Error，读取状态的表达式断言 RequestError | 零诊断 | 兑现，undefined |

从[源码清单](sources.csv)恢复 A、H 各 8 个实现文件以及配置、包清单和锁文件。两套[依赖清单](packages.csv)各 62 项，共 75 份不同的已校验归档。恢复实际导入所需依赖、顶层类型包、编译器及其传递依赖。未运行安装脚本，也没有启用额外的 skipLibCheck。**原配置不发布声明。** 编译成功后，另用相同配置加 `--declaration --emitDeclarationOnly` 得到八份声明，A、S、T、H 逐文件一致。这里的声明是额外观测，不代表项目实际发行的接口文件。U、S、T 的 JS 相同，A 不同。

补充的事后对照固定 TypeScript 4.5.2，只切换 `useUnknownInCatchVariables`，不发射 JS。Hnew 从 6 条降至 0，U 从 2 条降至 0。说明目标诊断来自这个选项。不能由此推断开发者为什么选择重抛。

## 3　运行结果和限制

[调用者](caller.ts)仅加载库模块。原始依赖 @actions/github 5.0.0 在没有仓库信息时，其 repo 读取器会抛出普通 Error。每轮先检查无仓库、无事件、读取器抛出对应错误和[权限](environment.json)，再把本地占位字符串和合成键交给函数。参数求值在调用远端方法前中断，堆栈第一帧和警告均对应该读取器。四个版本都记录相同警告。普通 Error 没有 status，旧逻辑读到 undefined，成功回调被调用。A 将它重新抛出。空字符串对照在进入处理块之前就遇到本地参数检查，四版均拒绝。

每个条件按 A、S、T、H 和反序各一轮，共 16 个进程。首次事前自检发现 H 的调用者编译器不同，在运行前将所有调用者固定为 4.5.2，各库仍使用预定版本。首次运行的栈包含转义路径，归档只将本机目录规范为 `<run>`，重新执行。另从新目录重建源文件和依赖，两次最终构建表、环境、配对表与原始记录均逐字节相同。

[真实调用位置](https://github.com/sepulsa/post-integration-action/blob/62fec880948ed81c288c61d9d211ea2aede42fed/src/entries/teardown.ts)等待这个 Promise，忽略成功值，对 Error 有失败处理。这里仅静态检查该调用位置。完整入口有其他依赖与外部操作，未验证它能在相同条件下到达这里。不能据此宣称工作流误报成功或产生了业务损失。相较 [P308 和 D015](../v22/README.md)，P076 新增了第三个项目，提供的是另一种错误来源，回调方向与 P308 一致。

## 4　核验

仓库根目录运行第一行只读取档案。后续步骤需要原 V8 缓存和已校验的依赖缓存。默认不下载，若原有包缺失则停止。构建指定的输出目录须为新目录。调用者运行需要 Node 26.13.1，实验机为 Windows x64。

~~~powershell
py -3.12 -I -B -S -X utf8 study/scope/v23/check.py
py -3.12 -I -B -S -X utf8 study/scope/v23/prepare.py ../../work
py -3.12 -I -B -S -X utf8 study/scope/v23/build.py ../../work ../../work/v23/reproduction
py -3.12 -I -B -S -X utf8 study/scope/v23/observe.py ../../work/v23/reproduction
py -3.12 -I -B -S -X utf8 study/scope/v23/option.py ../../work/v23/reproduction
py -3.12 -I -B -S -X utf8 study/scope/v23/check.py ../../work/v23/reproduction
~~~
