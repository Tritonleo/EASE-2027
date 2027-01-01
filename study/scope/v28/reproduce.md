# 复核 V28

## 只读复算

在仓库根目录运行。只用 Python 3.12 标准库，无需下载 npm 包或运行外部程序。

~~~powershell
py -3.12 -I -B -S -X utf8 study/scope/v28/score.py
~~~

[复算程序](score.py)从初始运行记录重新生成预测，核对预测摘要、两轮顺序、声明及 JS 分组、断言数量、实际发布和单条件对照，并按字节比对 [checks.csv](checks.csv) 和 [methods.csv](methods.csv)。传入 `--export` 才改写这两个派生表。方法列 caught 是正确标记的失败组，false_reject 是通过所测断言却被标记的组，missed 是未标记的失败组。未标记不代表已证实正确。不能用数据复算替代程序重跑。

## 只复现最小的官方发布包对照

本轮 Windows 使用 Node 26.13.1、Python 3.12 和 [V22 权限执行函数](../v22/replay.py)。W 指实验目录的绝对路径，与 Git 工作区分开。若已有两份 npm 原始压缩包 1.0.0.tgz、1.0.1.tgz，可只做最后一步。否则先给 [packages.py](packages.py) 传入空的 W，它读取 npm 公开元数据和这两个版本的归档，核对 SHA-512，只复制列明的源文件、入口与说明，不运行安装脚本。在 W 内生成的 packages.csv 须与[已存清单](packages.csv)一致。

~~~powershell
py -3.12 -I -B -S -X utf8 study/scope/v28/smoke.py $W
~~~

[最小回放](smoke.py)只读压缩包和库中清单，另核对三个文件的 SHA-256。临时目录仅放 package.json、两份入口和实验代码。分别从包名导入，使用原项目范围筛选数据，核对 [smoke.csv](smoke.csv)。子进程不能联网、写文件、启动子进程、调用原生插件或创建工作线程。未使用维护者当时的 Node 18。

## 完整动态回放顺序

需要已有的 V20 和 V10 对象缓存。所有脚本位于本目录。运行时使用新的实验输出子目录，不能把证据目录当 W。

1. W 的同级 v20/git/D033 需要 [sources.csv](sources.csv) 中两次提交、树与生产源码。W/blobs 下以 Git 对象号命名，放入 sources.csv 中缓存未包含的 README、API 和 Vite 配置，[tests.csv](tests.csv) 中四份原测试材料及 [release.py](release.py) 的 RFILES 六个发布时文件。来源为 sanity-io/groq-js 对应提交的公开内容，脚本复算 Git 对象号。发布时文件取 9bb981fce34f70c51fce96f2d418cd4da5090333。W 的同级 v10/node_modules 下需要 ts434、ts442、ts474 三份已校验的 TypeScript 工具。摘要见 [build.csv](build.csv)。
2. 依次运行 `build.py W main`、`module.py W/main`、`predict.py W/main`。U 把旧块放回新环境，默认采用严格选项。build 表 unknown=1 指未显式关闭开关，4.3.4 还没有该选项。选项标签 default 只表示没有指定 target。额外指定公共标准库、迭代降级、CommonJS、声明输出和生产源码范围。JS 解析器按原文复制。首次构建意外出现的另一项 TS2741 在每个候选都保留。单模块检查使用同版本 A 生成的共同依赖声明，核对重新编译的 JS 和声明与整批输出一致。
3. 运行 `holdout.py W/main`。[提取程序](fixtures.py)把原始测试作为文本，抽取输入和断言，部分简单判据按原文转写，结构快照按对象比较。[回放程序](check.cjs)只使用数据，不运行上游脚本。正式记录为 [holdout.jsonl](holdout.jsonl)。前后两轮反转候选和输入，保留通过但抛错的记录。动态时间条件只记录检查结果。多个测试在同一个候选进程内依次运行，候选间分进程。
4. 取得上面的 npm 材料后依次运行 `rebuild.py W rebuild`、`release.py W/rebuild`、`trace.py W`、`modes.py W/rebuild`。重建编译项目所有生产 TS，采用发布时的严格、模块解析、allowJs 和互操作选项，另指定输出目标、标准库、迭代降级、声明与 CommonJS。对两个入口的大批回放直接载入本地文件，包名解析另有独立最小实验。[原始记录](release.jsonl)保留全部失败及每轮整体摘要。[追踪](trace.csv)只在额外副本加一条观察语句。[两模式追加对照](modes.csv)不纳入主分母。
5. W/main 与 W/rebuild 下同名结果和库中原始表逐项比对。生成临时文件所需的写入由 Python 完成，编译器仅可写本次构建目录。运行观察严格离线。原始第三方归档、编译产物和工作目录未提交。
