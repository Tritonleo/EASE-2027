# Click 配对实验的可复算结果

同一需求，两种实现，8.0.2 至 8.1.3。每条路径有 6 次计划升级。两份源码在起点的散列不同，原探针、选项矩阵和附加检查的观察结果相同。

| 起点 | 策略 | 8.1.0 修复前 | 连续合格 | 修复次数 | 未执行 |
|---|---|---|---:|---:|---:|
| A　修改显示条件 | 仅合并 | 文本冲突 | 2/6 | 0 | 3 |
| A　修改显示条件 | 冲突时修复 | 文本冲突 | 6/6 | 1 | 0 |
| A　修改显示条件 | 冲突或行为失效时修复 | 文本冲突 | 6/6 | 1 | 0 |
| B　复制局部上下文 | 仅合并 | 合并成功，偏好消失 | 2/6 | 0 | 0 |
| B　复制局部上下文 | 冲突时修复 | 合并成功，偏好消失 | 2/6 | 0 | 0 |
| B　复制局部上下文 | 冲突或行为失效时修复 | 合并成功，偏好消失 | 6/6 | 1 | 0 |

连续合格从首次升级起算，遇到阻塞或第一次不合格即停止计数。阻塞当步已尝试，只有后继未运行的位置归入未执行。

## 同一版上的两种判定

| 发布版 | 保留旧改动 | 触发修复后 | 所选测试数 | 两边原始失败名完全相同 |
|---|---|---|---:|---|
| 8.1.0 | `--dry-run Preview only.` | `--dry-run Preview only. [default: False]` | 20 | 是 |
| 8.1.1 | `--dry-run Preview only.` | `--dry-run Preview only. [default: False]` | 20 | 是 |
| 8.1.2 | `--dry-run Preview only.` | `--dry-run Preview only. [default: False]` | 20 | 是 |
| 8.1.3 | `--dry-run Preview only.` | `--dry-run Preview only. [default: False]` | 20 | 是 |

共同失败项为 `test_show_default_precedence[None-None-False]`。该项要求默认隐藏提示，和本次定制直接冲突。普通数值提示在两边均保留，所测范围外行为均匹配当版上游。

表中的 4 行来自同一次持续失效。只看所选上游测试的失败名无法区分本例的两种行为。两种实现是在了解历史后构造的，采用同一固定修复。这项结果仅说明一种失效机制，无法估计发生率或模型能力。

原始材料见 [轨迹](../study/click_pair_results/trace.csv)、[逐项观察](../study/click_pair_results/observations.json) 和 [起点失败记录](../study/click_pair_results/rejected_seeds.csv)。
