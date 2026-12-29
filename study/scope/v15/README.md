# V15　相同诊断，错误报告有差异

[执行前登记](protocol.md) · [编译记录](build.csv) · [逐输入比较](pairs.csv) · [进程记录](observations.jsonl) · [另一种机制，P308](../v16/README.md)

在 [V12 的 9 组回放](../v12/replay-groups.csv)中，专门选择发出不同 JS 的两组。两个 Action 来自同一账户，使用同一类错误处理模板。通过真实入口触发的变化都限于错误类型前缀。其余 7 组未做动态测试。

## 建立对照

- [P622](https://github.com/tspascoal/keyvault-mapper/commit/4ab6877346ad3f249a9418dc15929203c34255ce) 和 [P743](https://github.com/tspascoal/increment-version-action/commit/fdb0a401377e1083448ad280a8e8823d99a3d2b8) 的完整 src 都由原 tsconfig 和锁定的 TypeScript 4.7.4 编译。恢复运行时依赖闭包及 @types/node，省略无关测试、打包、开发工具，未启用 skipLibCheck。使用 LF 发射。未运行 npm 安装脚本或 CI。
- **A** 是开发者修改。捕获 Error 时将对象交给 @actions/core 1.9.1，其他值传 String(error)。**S** 是研究者构造的替代修法，保留父版本的 error.message，只给 catch 参数标注 any。**U** 原样还原到父版本的 src/main.ts，只做编译对照。其余源码、依赖和选项保持不变。
- 对每个项目，A 与 S 的 tsc 均退出 0，标准输出与标准错误均为空。U 各有一条 TS2571。六次编译按 V12 路径规则汇总的所有 JS 文件摘要均匹配旧记录。U 与 S 发出的 JS 一致。
- **B** 和 **P** 是当前提交与直接父提交的 action.yml 所指向的 dist/index.js。无注入输入使用 A、S、B、P 顺序及其逆序各跑一次。每次单独启动进程，保留完整退出码、stdout 与 stderr。14 个输入上 A 与 B、S 与 P 的三项原始观测全部一致。历史提交还包含依赖变化，因果比较限于 A 与 S。

## 结果

| 输入 | 个数 | A 与 S 的观测 |
|---|---:|---|
| 取自两个原测试工作流的正常输入 | 2 | 相同，分别输出两个键名及版本 1.2.4 |
| 构造的正常映射和版本后缀输入 | 2 | 相同，均成功 |
| 直接调用 setFailed，绕过 catch | 3 | 相同，均失败 |
| 由库或程序自身抛出异常 | 7 | 均失败，A 多出 Error 4 次、SyntaxError 2 次、TypeError 1 次。去掉对应前缀后 stdout 完全一致 |

例如令 P622 的 operation 为 keys，map 为单个左方括号。下方是两个进程分别发出的真实错误命令，退出码均为 1。

~~~text
::error::SyntaxError: Unexpected end of JSON input
::error::Unexpected end of JSON input
~~~

14 个无注入输入的退出码、输出命令和 stderr 均未发现 A 与 S 的差异。两次顺序下结果稳定。异常输入由研究者构造，原测试工作流只提供成功对照。7/14 描述本次输入集合，不能解释为用户遇到差异的概率。

## 注入探针单列

每库各 5 项，替换第一次 getInput 调用，仍使用原 setFailed。抛出字符串或数字时 S 记录空错误，A 保留内容。抛出带 message 的普通对象时 S 保留正文，A 记录 [object Object]。抛出 null 时 S 在访问属性时再次抛出 TypeError，A 报告 null。抛出普通 Error 时只差前缀。这些值未被证明能够经自然入口到达，不能将二次异常当作真实故障案例。合计 112 次无注入启动和 40 次探针启动。技术重复不增加独立项目数。

## 复现

在仓库根目录运行。第一行只使用已保存的材料，第二行重新编译并运行，比较 7 个数据文件。默认输出在缓存的 replication 目录。保留 --record 给维护实验记录时使用。本机复用旧缓存、另从空缓存获取源码和依赖的两次复跑均与存档一致。

~~~powershell
py -3.12 -B -S -X utf8 study/scope/v15/test_v15.py
py -3.12 -B -S -X utf8 study/scope/v15/run15.py ../../work/v15
~~~

[环境](environment.json)为 Windows x64、Python 3.12.10、Node v26.13.1。需 Git、curl、Node 和 Python。可复用同级 v12 缓存。冷启动从 GitHub 与 npm 恢复[提交文件](sources.csv)和[锁定包](packages.csv)，可设置环境变量 V5_SSH=1 走已配置的 Git SSH。项目运行进程只获测试目录读取权限和最小环境，拒绝网络、写出及子进程。仅提供[合成输入与工作流样例](inputs.jsonl)，不传递工作流机密。日志中临时目录前缀替换为 <run>。原 action.yml 声明 Node 12，此处测量本地 Node 26 的进程输出，未验证托管运行器界面、线上记录或历史事故。跨版本重放须检查引擎报错文本和栈信息。
