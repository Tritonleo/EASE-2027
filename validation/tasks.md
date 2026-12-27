# V1 需求对照表

在打开任何起点源码前确定下列六项。每个项目在两条入选时停止，候选排序与理由见 [screened.csv](screened.csv)。先选中了三个项目共六项，Jinja 的候选不再用于替换。原帖提供工作流，下面的具体输入和约束由研究者提出，未获发帖人确认。使用默认参数对未激活的功能做比较。仅对本文所测输入判断行为。

| ID 与出处 | 原始意图与范围 | 可见正例 | 保留正例 | 范围外或反例 |
|---|---|---|---|---|
| M1 [Markdown #1129](https://github.com/Python-Markdown/markdown/issues/1129) | 单行只解析行内标记 | 井号标题前缀原样保留，加粗变 strong，无段落包裹 | 列表前缀加斜体、引用前缀加行内代码，保留前缀并正确转义 | 默认入口仍渲染标题、列表和普通段落 |
| M2 [Markdown #1157](https://github.com/Python-Markdown/markdown/issues/1157) | 半角反斜线结尾的行换行 | 单个反斜线紧接换行产生 br | 两处连续硬换行、含强调的换行 | 普通换行、行末双反斜线、行内代码中的反斜线、原有两个空格换行照旧 |
| T1 [PrettyTable #107](https://github.com/prettytable/prettytable/issues/107) | 全数字行附均值列 | 二列整数均值，标题 Average | 负数和小数，多行三列，检查每行均值与原值 | 含非数字表不添加，关闭时不改变表格，重复输出不累加列 |
| T2 [PrettyTable #149](https://github.com/prettytable/prettytable/issues/149) | Markdown 表格按列对齐 | 左、中、右三种对齐的冒号标记 | 改变顺序和宽度，另测居中 | 普通文本边框和数据行保持。原帖示例最后一列配置和期望不同，选择按实际配置验证 |
| P1 [Pygments #2015](https://github.com/pygments/pygments/issues/2015) | 数据文件空白不要有专用高亮 | 用 JSON 对象作 data.py 的代表，把空白 token 当普通文本 | 数组、嵌套对象和带空格字符串，保留非空白标记 | 非数据语言与字符串内部空格照旧。只验证 JSON token 和 HTML，未测原帖幻灯片 |
| P2 [Pygments #2100](https://github.com/pygments/pygments/issues/2100) | 根据双扩展名选择 Jinja 模板高亮 | .html.j2 自动选择 HTML 模板词法器 | .htm、.xhtml、.xml、.css、.js、.yaml、.yml 和 .html 结合 .j2 及 .jinja2 | 普通 .py、.html、.xml 继续按上游选择，未知前缀不强制指派 |

所有可评分的保留输入要全部满足。若已原生满足，逐版追踪原生方案，不增加冗余改动。若保留样例与可见样例结论不同，单列结果。未执行、环境不可用与真实偏好丢失分开。
