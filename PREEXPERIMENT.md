# Paper 1 ｜ 预实验复现指南

先读 [研究方案与结果](Paper1.md)。本目录保留早期工程预实验，含 21 份带原许可的精简源码快照、上游测试子集、模型输出、维护脚本及逐版结果。本实验不含模型权重。当前推荐入口见[短文复现指南](study/README.md)。

## 从记录重放

在仓库副本的根目录下运行。已验证 Linux、Python 3.12.14、Git 2.56.1。建议在隔离环境中执行历史代码。需要可用的 Git 命令和带 lzma 的 Python 3.12。安装依赖后全程离线，不需要 GPU 或模型下载。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python replay.py
.venv/bin/python isolate.py
diff -rq results reproduction
```

`replay.py` 分别重放三条维护路径，`isolate.py` 做 Click 的双向干预。结果默认写入 `reproduction/`，原始结果位于 [results](results)。Linux 下最后一条命令静默退出表示一致。也可以使用 `--out` 指定新的空目录。重复运行会替换该目录中本程序的同名输出文件。

### 读懂输出

- [trace.csv](results/trace.csv) 共 63 行数据。每行是一种策略的一个版本，含 9 行起点、54 个计划升级位置。这 54 个位置共享 18 个真实版本转换。不要当成 54 个独立观测。
- `git` 只做三方合并。`on_conflict` 在有冲突时采用已记录修复。`on_behavior` 另外在用户可见检查失败时触发修复。全部修复都限于预实验中已知的位置。
- `before` 表示修复前的状态。`clean` 表示合并成功且触发检查通过。`silent_loss` 表示合并成功但用户触发检查失败。它可能在多版持续。`conflict` 表示文本冲突。
- `after` 记录该步结局。`ok` 表示通过本实验的判据，`failed` 表示仍有行为失败，`blocked` 表示冲突无法继续，`stopped` 表示该链已经停下。停止后的格子无测试数据。
- [observations.json](results/observations.json) 含实际输出、对照行为、所选测试数量和失败名。用 CSV 的 `reference`、`before_key` 和 `after_key` 分别查原版、合并后与决策后的记录。相同代码在同一版本只测一次。
- [isolate.csv](results/isolate.csv) 只用于验证 Click 的两行规则。加入规则和删除规则是干预后构造的版本。最后一行保留上游对显式选项策略的处理。
- `*.diff` 相对于同标签的官方源码。`*.conflict.txt` 展示发生三方冲突的片段。

### 判据和局限

`probe.py` 在独立进程中导入目标快照。每个案例设置一个修复触发检查 `visible`，另有 `extra` 和 `controls` 仅作评价。Click 调用 CliRunner，python-slugify 调用 CLI 入口，tqdm 调用进度显示函数。可在 `replay.py` 查看上游测试的具体筛选器和 `OVERLAP` 中列出的三条预期不一致。未删改原测试。

| 项目 | 上游测试子集 | 与定制直接矛盾的上游断言 |
|---|---|---|
| Click | 8 或 20 个选项测试 | 8.1.x 的 `test_show_default_precedence[None-None-False]` 要求默认不显示 |
| python-slugify | 72 或 73 个测试 | `test_defaults` 要求命令行默认分隔符为连字符 |
| tqdm | 4 个格式测试 | `test_format_interval` 要求短时间省略小时 |

`raw_failures` 原样记录所有失败名，`unexpected` 另外统计除表中断言之外的失败。意图和范围是结合示例指定的，附加评价也由同一实验设计者编写，尚未经独立盲审。代码只支持三个已知案例。若出现陌生修复点、快照散列变化或测试环境错误，程序可能中止。

## 可选一　从 GitHub 重新导出源码

```bash
git clone https://github.com/pallets/click.git clones/click
git clone https://github.com/tqdm/tqdm.git clones/tqdm
git clone https://github.com/un33k/python-slugify.git clones/slug
.venv/bin/python snapshots.py clones rebuilt
diff -u upstream/manifest.json rebuilt/manifest.json
```

[snapshots.py](snapshots.py) 按标签解析实际提交，检查相邻祖先关系，只导出必要的 Python 包、上游测试文件和原许可。每版具体 SHA、日期、源码链接和快照内容摘要位于 [manifest.json](upstream/manifest.json)。回放时校验摘要，默认读取包内 `upstream/`。源码版权和许可见各压缩包中的 `LICENSE.rst`、`LICENCE` 或 `LICENSE`。

## 可选二　重跑本地推理

本次使用 [Qwen2.5-Coder-1.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF)，Q4_K_M，CPU 4 线程，温度 0，种子 42，上下文 1024，单次最多 80 个输出 token。模型文件约 1.12 GB。下载后的 SHA-256 由程序核对。建议使用独立环境，有可用的 GCC、G++ 和构建工具。

```bash
python3.12 -m venv .inference
CC=gcc CXX=g++ CMAKE_BUILD_PARALLEL_LEVEL=4 CMAKE_ARGS="-DGGML_NATIVE=OFF -DGGML_CUDA=OFF -DLLAMA_CURL=OFF -DCMAKE_POLICY_VERSION_MINIMUM=3.5" .inference/bin/python -m pip install llama-cpp-python==0.3.9
curl -fL -o model.gguf https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF/resolve/main/qwen2.5-coder-1.5b-instruct-q4_k_m.gguf
.inference/bin/python model_edits.py model.gguf new-initial.json
.inference/bin/python retry.py model.gguf new-retry.json
.inference/bin/python retry.py model.gguf new-multiline.json --multiline
```

本次共生成 5 + 3 + 3 条输出。第一轮 [generations.json](generations.json) 的两条 tqdm 输出被采用。第二轮 [retry.json](retry.json) 中 Click 修复在代码围栏处被换行停止条件截断。第三轮 [multiline.json](multiline.json) 保留完整输出，采用其中两条 Click 赋值和一条分隔符常量。第 2、3 轮的两个起点赋值相同。代码去掉 Click 修复的 Markdown 围栏，未更改其中的语句。

**安全与可复查性。** 新生成文件只作比较。回放代码匹配固定、已检查过的语句，不会自动运行任意模型回复。即使温度为 0，不同后端也可能有数值差异。此处的模型仅补全已定位片段。新生成任务、跨文件搜索及自主诊断都需要额外实现。
