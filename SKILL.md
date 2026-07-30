---
name: service-customer
description: Audit, repair, validate, and package a project for delivery with evidence-backed reproducibility checks. Use for “交付前检查”“交付级检查”“准备交付”“项目交付优化”“复现性检查”“删掉客户两个字”“去 AI 味”, legacy references to service_customer, repository handoff, accepted-run freezing, cross-machine or remote-GPU reproducibility, and final delivery of Python, R, MATLAB, machine-learning, simulation, data-analysis, paper-reproduction, or mixed projects with Chinese Markdown documentation.
---

# service-customer — 证据驱动的项目交付验收

把仓库整理成可理解、可运行、可核验、可追溯的交付物。不要把“文件看起来整齐”当作完成；最终结论必须标明实际执行到哪一级，并指向证据。

随附 Python 工具仅使用标准库，要求 Python 3.10 或更高版本。

## 1. 硬性约束

1. 先扫描，后修改。不得在用途不明时删除、覆盖、移动或批量改名。
2. 保留使用者已有改动。先检查 Git 状态；只修改任务范围内文件，不覆盖无关脏工作树。
3. 复现和证据优先于整洁。被入口、配置、数据流程或 accepted run 引用的文件必须保留。
4. 删除或移动前解析精确目标并说明影响。优先依赖 Git 历史；不要默认把大文件再次塞进仓库内的 `archive/`。
5. 正式交付边界内的第一方 Markdown 不得出现内部沟通口吻，如“客户电脑”“交付给客户”。按上下文改为“本地环境”“目标环境”“项目交付”“使用者”。第三方、引用和历史证据不要机械改写；若它们进入交付包，单独说明。
6. 不泄露凭据、私钥、个人用户名、主机名、绝对个人路径或受限数据。扫描只能报告位置和类型，不回显秘密正文。
7. 文档中的命令、路径、数字、表格和图片必须对应真实文件。不能用“静态检查”冒充“实际运行”。
8. 不承诺跨硬件逐位一致。记录 seed、随机性来源、验收容差和不可控差异。
9. 报告正文突出最终推荐版本和必要基线/消融；失败和负结果保留在证据账本或归档中，不抹除来源。
10. 不因为文件名含 `final` 就认定它是最终产物，也不因为含 `tmp`、`test` 就直接删除。以引用关系、运行证据、哈希和使用者确认判断。

## 2. 先选择交付画像

识别项目类型、交付边界和验收目标，再加载对应参考文件：

- 所有项目：读取 [references/project-profiles.md](references/project-profiles.md)。
- 科研、机器学习、统计分析或论文复现：再读取 [references/scientific-ml.md](references/scientific-ml.md)。
- Windows 与 Linux 混合、远程 GPU、多主机、断点续训或远程回传：再读取 [references/windows-linux-remote.md](references/windows-linux-remote.md)。
- 输出最终验收表和 accepted-run 清单：读取 [references/delivery-report-schema.md](references/delivery-report-schema.md)。

至少确认：正式源码、正式文档、数据、权重、结果、历史材料分别是否进入交付包；哪些内容因许可证、体积、隐私或权限必须单独传递。

## 3. 证据等级

只能声明已实际达到的最高等级：

| 等级 | 含义 |
| --- | --- |
| `PASS_STATIC` | 结构、编码、路径、语法、引用和文档命令静态检查通过 |
| `PASS_SMOKE` | 在小样本或安全参数下实际运行通过 |
| `PASS_FULL` | 在声明环境中完成完整流程并核验产物 |
| `PASS_ACCEPTED_ARTIFACT` | 已有 accepted run 的源码、数据、权重、预测和指标经哈希/重算核验 |
| `NOT_RUN` | 未执行，说明原因和建议命令 |
| `BLOCKED` | 缺数据、权重、许可证、硬件、凭据或外部权限 |
| `FAIL` | 已执行且失败，保留失败证据与修复建议 |

`PASS_ACCEPTED_ARTIFACT` 不等于从零训练得到 `PASS_FULL`。静态语法通过也不等于入口可运行。

## 4. 执行流程

下面的 `scripts/*.py` 指本 skill 随附工具。默认在 skill 目录执行，`<repo>` 替换为目标项目的绝对或相对路径；输出文件需要进入目标项目时显式写成 `<repo>/...`。

### Step 1：建立只读基线

1. 列出顶层结构、正式入口、文档、环境文件、数据、权重、结果、日志和大文件。
2. 执行 `git status -sb`、查看远端与最近提交；不是 Git 仓库时明确记录。
3. 使用跨平台扫描器，不依赖目标机一定存在 `grep`、`find` 或 `awk`：

```bash
python scripts/audit_repo.py <repo> --json-output <repo>/delivery-audit.json --markdown-output <repo>/delivery-audit.md
```

4. 输出基线评估：项目画像、正式边界、当前可运行入口、accepted run 候选、P0/P1/P2 风险和未掌握的信息。此步骤不修改项目。

### Step 2：制定最小修复方案

按“必须修复 / 建议修复 / 需使用者裁决”分类。每项写清：目标文件、改动、验证方式、失败回退和是否影响 accepted run。

优先处理：凭据与个人路径、损坏命令、缺失入口、数据/权重来源不明、文档与结果不一致、覆盖正式产物的风险。整理目录和措辞排在其后。

### Step 3：收敛正式入口和交付边界

1. 为源码、数据、权重、结果和历史材料指定唯一权威入口或清单。
2. README 保持轻量，但文档数量服从项目需要；允许 reproduction guide、technical report、data card、model card、API 文档并存，禁止多个互相冲突的权威说明。
3. 至少提供一个经过验证的安装路径。只有实际检查过时才提供第二套 conda、pip、Docker、renv 或 MATLAB 路径。
4. 入口应支持 `--help`、显式数据/输出目录、非覆盖默认值、清晰失败提示和可用的 smoke 模式。
5. 代码、数据、权重和结果按许可证、隐私、体积和更新频率分包；对不入库内容提供来源、放置位置、大小和校验值。

### Step 4：验证文档命令和运行路径

先静态检查所有正式 Markdown 命令块：

```bash
python scripts/check_doc_commands.py <repo>
```

它必须拦截损坏的 `+ --arg` 拼接、错误续行符、缺失脚本、明显损坏的 PowerShell venv 路径和不完整代码围栏。

默认只检查 README、`docs/` 和正式报告等第一方入口；只有使用者明确要求审查归档、第三方或数据目录中的 Markdown 时才增加 `--all-markdown`。

然后按风险逐级验证：

1. 对入口执行 `--help` 或等价无副作用探针。
2. 执行环境、数据、权重和输出自检。
3. 执行小样本 smoke test，写入独立临时输出目录。
4. 只有时间、硬件、数据和授权允许时执行完整流程。
5. 文档中确需自动执行的安全命令块，在围栏前加 `<!-- delivery-check: run -->`，再显式运行：

```bash
python scripts/check_doc_commands.py <repo> --execute-tagged
```

不要自动执行安装、下载、删除、远程连接、训练或发布命令。

### Step 5：冻结 accepted run 与核验清单

生成机器可读清单：

```bash
python scripts/build_delivery_manifest.py <repo> --output <repo>/delivery-manifest.json --evidence-level PASS_STATIC
python scripts/verify_delivery_manifest.py <repo> <repo>/delivery-manifest.json
```

清单至少记录：Git 分支/提交/脏状态、相对路径、字节数、SHA256、环境描述文件、外部 artifact、证据等级和生成时间。科研项目还应记录数据划分、seed、硬件、软件栈、模型选择规则、checkpoint、预测、指标和置信区间来源；缺失事实写 `not recorded`，不得事后猜测。

### Step 6：交付收尾

1. 重新运行扫描、命令检查、manifest 验证和适用测试。
2. 用 `git diff` 确认没有无关改动、秘密和大文件误入。
3. 输出最终验收表；每条包含状态、证据路径和限制。
4. 明确列出未达到的更高等级，不以“全部通过”掩盖 `NOT_RUN` 或 `BLOCKED`。

## 5. 文档质量规则

- 默认使用中文说明，命令、参数、路径、包名和代码标识保持原样。
- 用事实、数字、限制和操作步骤替代空泛形容词。不要通过机械禁词误伤“鲁棒性”“机制分析”等有技术含义的表达。
- 每组关键命令写明：目的、工作目录、命令、预期产物、成功标志、失败排查。
- Bash、PowerShell 和 CMD 分开给出；不得把不同 shell 的续行符混用。
- 正式结果只指向一个 accepted run；旧结果明确标为对照、负结果、历史或未采用方案。
- 数据和权重说明包含来源、访问条件、再分发限制、目录结构、校验方法和离线方案。

## 6. 最终输出

最终答复必须包含：

1. 改动摘要和正式入口。
2. 验收等级与实际执行命令。
3. 通过项、失败项、`NOT_RUN`、`BLOCKED` 及原因。
4. accepted run 与 manifest 路径。
5. 未纳入交付包的内容及获取方式。
6. 删除、移动、归档或外部传输行为及可恢复性。

不要引用不存在的技能名称。需要文档、PDF、演示文稿、表格、GitHub 或科研写作能力时，仅在当前会话确实提供相应技能或工具时调用；否则执行安全的基础检查并披露边界。

## 7. 反模式

- 未看清目标就递归删除、批量移动或覆盖结果目录。
- 把 `.gitignore` 当成已移除历史提交中的大文件或秘密。
- 把归档目录当垃圾桶，导致仓库体积继续增长。
- 在本机通过一次就声称跨平台或跨 GPU 完全复现。
- 只校验脚本存在，不校验 Markdown 命令是否已经损坏。
- 把不同主机、不同源码哈希或不同数据版本的断点拼接成同一次实验。
- 修改 accepted 结果后仍沿用旧 manifest 或旧报告数字。
- 为“去 AI 味”进行无上下文全局替换。
