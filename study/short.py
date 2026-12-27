"""Build the EASE pilot table directly from the paired release trace, offline."""
import argparse
import json
from itertools import takewhile
from pathlib import Path

from audit import check, check_pair, compare, read_csv

HERE = Path(__file__).resolve().parent
FROZEN = HERE / 'click_pair_results'
REPORT = HERE.parent / 'paper' / 'evidence.md'
ARMS = {'expression': 'A　修改显示条件', 'local_context': 'B　复制局部上下文'}
POLICIES = {'git': '仅合并', 'on_conflict': '冲突时修复', 'on_behavior': '冲突或行为失效时修复'}
SIGNALS = {'conflict': '文本冲突', 'silent_loss': '合并成功，偏好消失'}


def render(pair):
    check_pair(pair)
    rows = read_csv(pair / 'trace.csv')
    obs = json.loads((pair / 'observations.json').read_bytes())
    paths = {
        (a, p): sorted((r for r in rows if (r['arm'], r['policy']) == (a, p)),
                       key=lambda r: int(r['step']))
        for a in ARMS for p in POLICIES
    }
    tags = [r['tag'] for r in paths['expression','git']]
    check(len(set(tags)) == len(tags) == 7, 'Release sequence')
    for path in paths.values():
        check([r['tag'] for r in path] == tags, 'Unpaired release sequence')
    for i in range(len(tags)):
        check(len({p[i]['reference'] for p in paths.values()}) == 1, 'Inconsistent upstream')
    pre = [r['step'] for r in paths['local_context','git'][1:] if r['before'] == 'silent_loss']
    check(pre, 'Missing loss on the frozen chain')
    first = int(pre[0])
    check(paths['expression','git'][first]['before']=='conflict', 'Different first exposure')
    check(all(r['after']=='ok' for p in paths.values() for r in p[:first]), 'Earlier failure')
    lines = [
        '# Click 配对实验的可复算结果', '',
        f'同一需求，两种实现，{tags[0]} 至 {tags[-1]}。每条路径有 {len(tags)-1} 次计划升级。'
        '两份源码在起点的散列不同，原探针、选项矩阵和附加检查的观察结果相同。', '',
        '| 起点 | 策略 | '+tags[first]+' 修复前 | 连续合格 | 修复次数 | 未执行 |',
        '|---|---|---|---:|---:|---:|'
    ]
    for (a, p), path in paths.items():
        steps = path[1:]
        prefix = len(list(takewhile(lambda r: r['after']=='ok',steps)))
        repairs = sum(r['action']=='repair' for r in steps)
        stopped = sum(r['after']=='stopped' for r in steps)
        signal = SIGNALS[path[first]['before']]
        lines.append(f'| {ARMS[a]} | {POLICIES[p]} | {signal} | {prefix}/{len(steps)} | {repairs} | {stopped} |')
    lines.extend(['', '连续合格从首次升级起算，遇到阻塞或第一次不合格即停止计数。'
                  '阻塞当步已尝试，只有后继未运行的位置归入未执行。', '',
                  '## 同一版上的两种判定', '',
                  '| 发布版 | 保留旧改动 | 触发修复后 | 所选测试数 | 两边原始失败名完全相同 |',
                  '|---|---|---|---:|---|'])
    names = set()
    for t in range(first, len(tags)):
        stale = paths['local_context','on_conflict'][t]
        fixed = paths['local_context','on_behavior'][t]
        u, v = (obs[r['result']]['legacy'] for r in (stale, fixed))
        ref = obs[stale['reference']]['legacy']
        check(u['tests']==v['tests']==ref['tests'] and u['failed']==v['failed'] and u['failed'],
              'Test outcomes no longer match')
        check(not u['visible'] and v['visible'] and u['extra'] and v['extra'], 'Changed observations')
        check(u['controls']==v['controls']==ref['controls'], 'Changed controls')
        names.update(u['failed'])
        lines.append(f"| {tags[t]} | " + "`" + ' '.join(u['sample'][0].split()) + "`" +
                     ' | ' + "`" + ' '.join(v['sample'][0].split()) + "`" +
                     f" | {u['tests']} | 是 |")
    lines += ['', '共同失败项为 ' + '、'.join("`"+s+"`" for s in sorted(names)) +
              '。该项要求默认隐藏提示，和本次定制直接冲突。'
              '普通数值提示在两边均保留，所测范围外行为均匹配当版上游。', '',
              f'表中的 {len(tags)-first} 行来自同一次持续失效。'
              '只看所选上游测试的失败名无法区分本例的两种行为。'
              '两种实现是在了解历史后构造的，采用同一固定修复。'
              '这项结果仅说明一种失效机制，无法估计发生率或模型能力。', '',
              '原始材料见 [轨迹](../study/click_pair_results/trace.csv)、'
              '[逐项观察](../study/click_pair_results/observations.json) 和 '
              '[起点失败记录](../study/click_pair_results/rejected_seeds.csv)。', '']
    return '\n'.join(lines)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--pair', type=Path, default=FROZEN)
    ap.add_argument('--out', type=Path, help='Write Markdown to this file.')
    ap.add_argument('--check', action='store_true', help='Check both the frozen records and the paper table.')
    args = ap.parse_args()
    report = render(args.pair)
    if args.check:
        if args.pair.resolve() != FROZEN.resolve():
            compare(FROZEN, args.pair)
        check(REPORT.read_text(encoding='utf-8') == report, 'Paper table differs from trace')
        print('EASE evidence matches the frozen trace.')
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_bytes(report.encode('utf-8'))
    elif not args.check:
        print(report)
