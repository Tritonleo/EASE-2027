# V2 阶段 A　先按需求选样

依据 [559b6ec 中的方案](../protocol.md)。未打开本批软件包和后续源码。四库检索总计 4,447 条，按协议各取 100 条，按哈希排序。进入每库前 30 的 120 条中，47 条作资格决定、10 条入选、37 条排除、73 条保留。候选通过批量查看脱敏标题及正文片段、针对可能入选的记录展开正文来筛选，有些片段已显示但未作资格决定。没有使用状态、后续评论或升级结果。仅一名执行者，尚无独立盲评。编号在 V2 内独立使用。

| ID | 工作流及出处 | 文本证据与操作化边界 |
|---|---|---|
| S1 | [SQLFluff #4106](https://github.com/sqlfluff/sqlfluff/issues/4106) | TSQL 中检查列名小写，略过 AS 别名。采用正文第一句的用户目标。后文描述了 aliases 和 column_aliases 的预期，不能直接等同于第一句。 |
| I1 | [isort #1901](https://github.com/PyCQA/isort/issues/1901) | 多名称导入逐项分行并加末尾逗号。原帖示例缺左括号，验收补齐为合法语法，单项是否强制换行待区分。 |
| I2 | [isort #1968](https://github.com/PyCQA/isort/issues/1968) | 默认跳过的 venv 目录恰为 Python 源码包时也要排序。普通虚拟环境与明确排除的目录仍应跳过。 |
| I3 | [isort #1908](https://github.com/PyCQA/isort/issues/1908) | 首选同模块别名导入与其他导入同组，备选只要求非别名合组。 |
| Y1 | [yamllint #407](https://github.com/adrienverge/yamllint/issues/407) | 希望导出 Checkstyle 格式。只测离线 XML 文件中的位置、级别和规则等，不声称完成 SonarQube 接入。 |
| Y2 | [yamllint #404](https://github.com/adrienverge/yamllint/issues/404) | 键名检查，原文允许多种约束。固定 snake_case 作一项实例。 |
| Y3 | [yamllint #340](https://github.com/adrienverge/yamllint/issues/340) | 显式开始标志之后及结束标志之前各有且仅有一个空行。 |
| M1 | [MkDocs #3069](https://github.com/mkdocs/mkdocs/issues/3069) | 用户要在属性文档中用一行表达类型与说明。未提供文档插件信息。只用自造的源码文本做静态提取，不执行原帖代码。 |
| M2 | [MkDocs #3060](https://github.com/mkdocs/mkdocs/issues/3060) | 原文以四空格为变通，要求两空格缩进也产生正确的列表层级。 |
| M3 | [MkDocs #2492](https://github.com/mkdocs/mkdocs/issues/2492) | 文件夹、文件名显示为阿拉伯文字而非十六进制编码。外链截图未能取得，无法确定指的是磁盘、页面链接还是浏览器地址栏。分开记录可离线观察的磁盘路径及页面链接，不替用户裁决浏览器行为。 |

[计数和查询](counts.csv) · [抽样框](issues.csv) · [顺序与判断](decisions.csv)。原文在本地缓存，记录哈希为只含编号、标题、正文的规范 JSON 的 SHA-256。当前更新时间与早期状态存在差异的 issue 可能被排除。
