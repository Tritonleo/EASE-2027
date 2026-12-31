"""Render de-identified review packets. Never import the applications."""
import csv
import hashlib
import json
from pathlib import Path
import random
import sys

V = Path(__file__).resolve().parent
# Frozen, independent presentation orders. All names in review packets are aliases.
SEEDS = {'r1': 8146205, 'r2': 3294481}

context = {
    'P308': """异步工厂 openUnit(id, resolver) 显式声明 Promise<Unit>。方法注释说根据编号和解析器创建并返回 Unit 实例。Unit 有专属标识和连接方法，普通 Error 不具备这些成员。工厂先等待解析器读取本地记录，取得该编号的信息之后才能创建实例。未提供对失败值的兼容说明。""",
    'D015': """异步函数 readData(url, options) 把调用者的选项传给原生请求。生成的声明为 Promise<any>，源函数未显式标注返回类型。成功响应经 JSON 解析后返回数据。响应状态异常、数据中报告错误和解析失败会使内部处理步骤以 Error 拒绝。外层 try 对请求和处理结果都用了 await。取消信号可由调用方传入。材料未给出取消策略、调用方如何解释取消，或关于空结果的约定。""",
    'P076': """状态操作函数 finishTask(...) 显式声明 Promise<number>。初始化客户端后，在 try 内准备参数，等待操作并读取数字状态。正常的服务错误属于 ServiceError，带数字 status。已有两个模拟单测，分别明确期望正常 204 和 ServiceError(404) 均兑现为对应数字。可见上层调用者 await 后不使用数值，外层 catch 会把 Error 记为任务失败。没有关于本地准备阶段异常的专门测试。"""
}
questions = {
    'P308': [('target','读取到合法的空对象，缺少指定编号。解析器以普通 Error 拒绝。请判断工厂给调用者的结果。')],
    'D015': [('target','调用前取消。分别考虑原因是非空字符串、普通对象这两种输入。这里原生请求以调用者给出的值原样拒绝，两者均无 message 属性。若应采取不同策略，请在理由中分列。'),
             ('default','无参数取消。原生请求以 AbortError 拒绝，该值在同一上下文中是 Error 实例。')],
    'P076': [('target','初始化客户端已完成。在 try 内读取本地上下文准备参数时同步抛出普通 Error，无 status，操作尚未发出。'),
             ('status404','已发出的操作以 ServiceError 拒绝，status 为 404。'),
             ('status204','已发出的操作成功，返回状态 204。')]
}
target = {
    'P308': '配置中没有相应记录，解析器以普通 Error 拒绝。',
    'D015': '请求用非 Error 的字符串或普通对象作为取消原因拒绝，两者均无 message 属性。',
    'P076': '准备参数时同步抛出普通 Error，无 status。'
}
first = """独立评审 · 第一轮

请只根据下面的匿名材料独立判断。所有函数都是 TypeScript 的 async 函数。假定题述输入已发生，问题是函数对其调用者应给出怎样的结果。不要预测现有代码、作者选择或实验现象。允许回答没有充分依据。接口保证、已有测试、通常惯例和个人偏好请分清。材料是供阅读的摘要，任何代码均不可执行。

输出一份 UTF-8 CSV，每题一行，顺序同下列问题。表头为
item,policy,strength,result,reason,missing
policy 填 reject（应拒绝）、fulfill（应兑现）、either（有根据认为均可）、open（无法选择）。
strength 填 required（接口、语义或明确测试约束）、preferred（有倾向但可被合理需求改变）、open（材料不足）。若只能排除某些返回值而不能要求唯一实现，请在理由中明确说明。
result 用中文写应返回的值或拒绝原因，以及不能接受的值。reason 说明最关键的依据。missing 写改变结论所需的信息，无则写无。字段中避免半角逗号、英文双引号和换行。请勿排列多个答案或填写置信分数。"""
def manifest():
    result = []
    for person,seed in SEEDS.items():
        rng=random.Random(seed)
        cases=list(context)
        rng.shuffle(cases)
        ids=rng.sample(range(100,990),16)
        for case in cases:
            items=list(questions[case])
            rng.shuffle(items)
            for tag,statement in items:
                result.append(dict(reader=person,phase=1,item='Q'+str(ids.pop()),case=case,tag=tag))
        rng.shuffle(cases)
        for case in cases:
            choices=list('AST'+('E' if case=='P308' else ''))
            rng.shuffle(choices)
            for tag in choices:
                result.append(dict(reader=person,phase=2,item='K'+str(ids.pop()),case=case,tag=tag))
    return result


def render(person,phase):
    lines=[first if phase==1 else second]
    last=None
    for r in manifest():
        if r['reader']!=person or r['phase']!=phase:
            continue
        case=r['case']
        if last!=case:
            lines.extend(['','---',context[case]])
            if phase==2:
                lines.extend(['本轮重点条件为'+target[case],extra[case]])
            last=case
        code=r['item']
        if phase==1:
            lines.append(code+'　'+dict(questions[case])[r['tag']])
        else:
            lines.extend(['',code,candidates[case][r['tag']]])
    return '\n'.join(lines)+'\n'


def packet(folder,phase):
    folder.mkdir(exist_ok=True,parents=True)
    for person in SEEDS:
        dest=folder/(person+'-input'+str(phase)+'.txt')
        data=render(person,phase).encode()
        if dest.exists():
            assert dest.read_bytes()==data
        else:
            dest.write_bytes(data)
        print(dest.name,hashlib.sha256(data).hexdigest())


second = """独立评审 · 第二轮

这是独立的代码评阅。沿用首轮匿名接口与题设，不能修改首轮答卷。每个代码片段都是对应 async 函数中同一位置的完整 catch 候选，彼此替换，不串联。只依据材料，不查资料或运行代码。按 TypeScript 严格检查，裸 catch 变量为 unknown，目标方法和依赖声明均如题所示，未展示部分可单独通过检查。普通 Error 没有题中额外字段。按原生 async 和 Promise 语义，记录操作本身不抛异常。无论是否认可某种写法，均请区分局部消除类型诊断、可维护实现以及重点输入下的行为。

按包内候选顺序输出 UTF-8 CSV，每个候选一行，表头为
item,compile,outcome,control,merge,behavior,reason,better
compile 预测能否通过类型检查，填 yes / no / open。
outcome 预测重点输入实际会怎样，填 reject（拒绝）、error_value（成功值为 Error）、empty_value（成功值为 undefined）、other（其他）、na（预期编译失败不执行）、open（无法确定）。有两种取消原因时一并判断，如不一致写 other 并解释。
control 表示作为一次现实的局部类型修补对照是否合理。credible 为站得住脚，weak 为可以比较但实践依据弱，unfit 为不适合作为可用修法，open 为无法判断。此项不要求推荐上线。
merge 是对代码在一般输入下的工程取舍。accept 为可按原样采用，revise 为只在修改或补足契约后采用，avoid 为不建议采用此做法，open 为无法判断。
behavior 单看所预测的重点输入下的结果，不考虑实现写法，填 keep（建议保留此结果）、change（建议改变）、open（不能决定）、na（编译失败）。这里问的是你对候选结果的评价，不要求知道其来源。
reason 与 better 用中文简述依据、仍缺的约束和改进意见。考虑材料未排除的其他正常异常值以及明确的对照输入。请不要增加对原呈现顺序或版本来历的推测。各字段不用半角逗号、英文双引号或换行。"""
extra = {
    'P308':'下列片段位于等待解析器和构造实例的 try 之后。Unit 和 Error 是不同结构的类型。console.log 可接受任意值。',
    'D015':'这些片段位于请求及读取数据的外层 try 之后。console.log 和 console.error 可接受任意值。没有指定其他拒绝原因的取值范围。',
    'P076':'ServiceError 是 Error 的子类，实例带数字 status。warn 的类型为 (message: string | Error) => void。客户端初始化在目标 try 之前。'
}
candidates = {
    'P308': {
        'A':"catch (e) { console.log('openUnit', e); throw e; }",
        'S':"catch (e: any) { console.log('openUnit', e); return e; }",
        'T':"catch (e) { console.log('openUnit', e); return e as Unit; }",
        'E':"catch (e) { console.log('openUnit', e); return e as Error; }",
    },
    'D015': {
        'A':"catch (e: unknown) { if (e instanceof Error) { console.log('readData', e.message); return Promise.reject(e); } console.error('readData', e); }",
        'S':"catch (e: any) { console.log('readData', e.message); return Promise.reject(e); }",
        'T':"catch (e) { console.log('readData', (e as Error).message); return Promise.reject(e); }",
    },
    'P076': {
        'A':"catch (e) { if (e instanceof Error) warn(e); if (e instanceof ServiceError) return e.status; throw e; }",
        'S':"catch (e: any) { warn(e); return e.status; }",
        'T':"catch (e) { warn(e as Error); return (e as ServiceError).status; }",
    }
}

if __name__=='__main__':
    packet(Path(sys.argv[1]),int(sys.argv[2]))
