---
name: service_customer
description: Use this skill when the user is preparing a project for delivery and wants a delivery-grade review, cleanup, optimization, and documentation polish. Triggers include "交付前检查"、"交付级检查"、"准备交付"、"项目交付优化"、"复现性检查"、"删掉客户两个字"、"去 AI 味"、"check before delivery"、"polish the repo for handoff"、"make this reproducible on another machine"。Applies to Python / R / MATLAB / 深度学习 / 机器学习 / 通信仿真 / 数据分析 / 论文复现 / 工程部署等任何以中文 Markdown 文档交付的项目。
version: 1.0.0
---

# service_customer — 交付前的项目体检与优化

这个技能用于在项目最终交付前，对仓库做一次系统化的"体检 + 优化 + 文档打磨"，让接收方在自己的电脑上能尽量顺利复现，并让所有 Markdown 读起来像真人写的、清晰、可执行。

## 0. 启动前的硬性约束

执行该技能时**必须**遵守以下约束。任何一条违反都属于失败。

1. **不得一上来就大规模删除文件。** 先扫描结构、识别用途，再判断保留 / 删除 / 归档。删除前必须有明确依据。
2. **复现优先于整洁。** 任何"看起来像中间产物"的文件，只要复现最终结果需要它，就必须保留。
3. **拿不准的文件不要直接删。** 列入"待确认清单"或移动到 `archive/`、`deprecated/`、`backup/`，并在文档中标注。
4. **所有 Markdown 不允许出现"客户"二字**，也不允许出现"交付给客户"、"满足客户需求"、"客户电脑"这类内部沟通口吻。可用替换：
   - 客户电脑 → 本地电脑 / 目标电脑 / 复现环境 / 本地环境
   - 交付给客户 → 项目交付 / 项目使用
   - 满足客户需求 → 满足项目要求 / 满足使用要求
   - 客户可复现 → 使用者可复现 / 本地可复现 / 接收方可复现
5. **文档语言默认中文**，但命令、路径、环境名、包名、脚本名、参数名保持英文原样。
6. **不允许出现硬编码个人电脑路径**：`/Users/...`、`C:\Users\...`、`/home/<某用户名>/...`、`D:\project\...` 等。一律改成相对路径或基于 `Path(__file__).resolve().parent` 的项目根定位。
7. **结果一致性优先于文档美观。** 文档中的数字 / 表格 / 图必须与 `outputs/`（或对应结果目录）下当前实际产物一致。
8. **不要承诺逐位一致**，除非项目本身能做到。涉及随机性的实验要写清 seed 和合理误差范围。
9. **正式交付文档要收束。** 默认只保留一个详细复现文档和一个详细报告文档；README 只做简短入口。旧版说明、过程总结、中间尝试记录应归档到 `archive/legacy_docs/` 或类似目录，不作为正式 Markdown 入口。
10. **只呈现最终最佳版本。** 报告正文只写最终推荐版本和必要基线/消融，不堆叠多轮中间尝试结果。中间目录可以保留用于追溯，但不要让接收方在文档中看到多个互相竞争的“推荐版本”。
11. **报告必须解释技术细节。** 不能只贴表格。需要说明任务设置、方法差异、核心模块公式/伪代码、评价指标定义、关键结果、消融对照、限制和复现路径。

## 1. 执行流程（5 步）

按下面顺序推进。每一步完成后给使用者一个简短状态更新（一句话即可），整段不要写成"我现在要做 X"的长篇陈述。

### Step 1：扫描结构与基线评估

- `find` / `ls` 出仓库根目录、`docs/`、`scripts/`、`configs/`、`src/`、`outputs/`、`results/`、`data/`、`checkpoints/`、`figures/`、`logs/` 的布局。
- 识别每类文件的用途（源码、配置、入口脚本、文档、结果、过程产物、临时文件、归档）。
- 用 `git status` / `git log --oneline -n 10` 看仓库当前状态。
- 输出：基线评估卡（见 §4 的输出规范），不做任何修改。

### Step 2：硬性问题扫描（grep 级别）

按下面命令一项项跑，把每一项的命中结果记到清单里：

```bash
# 1) "客户" 字样
grep -rn "客户" <repo> --include="*.md"

# 2) 硬编码绝对路径
grep -rEn "/Users/|C:\\\\Users\\\\|/home/[^ /]+/|D:\\\\|E:\\\\" <repo> \
     --include="*.md" --include="*.py" --include="*.yaml" --include="*.yml" \
     --include="*.toml" --include="*.sh" --include="*.json" --include="*.R" --include="*.m"

# 3) 个人用户名 / 主机名（先用 git config user.name 拿到候选名再 grep）
USER=$(git -C <repo> config user.name)
grep -rEn "${USER}|<可能的项目作者目录名>" <repo> --include="*.md" --include="*.py" ...

# 4) AI 味词汇
grep -rnE "综上所述|值得注意的是|本文将深入探讨|在当今快速发展的背景下|显著提升了项目的可复现性|本项目具有重要意义|充分体现了|极大地|全面赋能|打造闭环|鲁棒性强|泛化能力优异|致力于|赋能|秉承|至关重要|可谓|颇为|诚实结论|印证|机制分析|综合而言" <repo> --include="*.md"

# 5) 常见冗余目录 / 文件
find <repo> -maxdepth 3 -type d \( -name old -o -name tmp -o -name temp -o -name backup \
     -o -name draft -o -name unused -o -name debug -o -name "*_old" -o -name "*_bak" \)
```

任何命中都进入 §3 的清理清单。

### Step 3：分类整理与最小可复现核

把仓库内容按下表归类，并据此决定保留 / 删除 / 归档：

| 分类 | 处理 |
| --- | --- |
| 最终源码（`src/`、入口脚本、最终配置） | **保留** |
| 最终结果（`results/`、`figures/`、`tables/`、`outputs/<最新>` ） | **保留** |
| 复现脚本（`run.sh`、`reproduce.sh`、`scripts/run_*.py` 等） | **保留**，必要时合并冗余入口 |
| 中间训练 checkpoint / 旧结果 / 调试日志 | **归档**到 `archive/` 或 `.gitignore` 排除 |
| 明显废弃的代码（旧版 `*.py.bak`、`old_*`、`draft_*`） | 移动到 `archive/`（**不要直接 rm**），并在 README 提及 |
| 旧 Markdown / 中间版本说明 | 归档到 `archive/legacy_docs/`，正式 `docs/` 默认只保留复现文档和报告文档 |
| 不确定文件 | 列"待确认清单"交给使用者裁决 |
| 私人路径 / 私密信息（`.env`、`token`、`*.key`） | 立即提示使用者，不要把它写进任何文档或 commit |

判断"删 vs 留"时的检查清单：

- 删除后跑一遍最小复现命令是否还能跑通？跑不通就保留。
- 该文件是否被其他脚本 import / 引用？被引用就保留。
- 文件名是否含 `final`、`v_final`、`submit`、`paper`？通常是要保留的最终版本。
- 文件名是否含 `tmp`、`test_`、`debug_`、`old_`、`未使用`、`备份`？一般可归档但**不直接 rm**。

### Step 4：文档与代码优化

按 §2 的检查清单逐项修改。每一项完成后用 `git diff` 自查改动是否符合预期。

文档优化的最低要求（见 §2.4）。代码优化主要做四件事：

1. 把散落的硬编码路径改成 `Path(__file__).resolve().parents[N]` 风格的项目根自动定位。
2. 把多处重复的路径常量统一到 `configs/` 或 `src/<pkg>/paths.py`。
3. 在数据下载 / 环境检查脚本里加上明确的失败提示（缺什么、去哪补）。
4. 给入口脚本加上 `--help` 友好提示与默认值，避免使用者必须读源码才知道怎么跑。

文档收束的默认目标：

- `README.md`：只保留项目一句话说明、正式文档入口、最终结果目录、快速检查命令。
- `docs/reproduction.md`：详细复现文档，写清环境、命令、预期输出、常见问题、结果校验。
- `docs/report.md`：详细技术报告，写清方法实现、指标定义、结果表、消融分析、结论。
- 其它历史说明移动到 `archive/legacy_docs/` 并改成 `.bak` 或在 README 中明确为归档材料。
- 正式文档中只保留最终最佳结果目录；中间尝试只在“消融/优化前对照”中保留必要数字。

### Step 5：复现校验与最终报告

- 静态校验：

  ```bash
  # 入口脚本可执行
  python -c "import ast, pathlib; [ast.parse(p.read_text()) for p in pathlib.Path('scripts').glob('*.py')]"

  # 文档中提到的所有 scripts/*.py 真实存在
  grep -hE "^[[:space:]]*python scripts/" <repo>/**/*.md | awk '{print $2}' | sort -u | \
    while read f; do test -f "<repo>/$f" && echo "OK $f" || echo "MISS $f"; done

  # AUTO 标记块（如果使用自动数字回填机制）
  grep -n "AUTO:" <repo>/docs/*.md
  ```

- 数字校准（涉及训练 / 评测的项目）：
  - 如果项目里有自动数字回填脚本（例如 `refresh_*.py`），先跑一次让 md 与 CSV 同步。
  - 否则手工抽 3 个关键数字（主表准确率、最佳超参、模型大小），与文档对照。

- 最终交付检查清单（输出格式见 §4）：必须给出"全部通过"或"哪几条未达标 + 为什么"。

## 2. 检查清单

### 2.1 仓库布局

- [ ] 顶层目录命名清晰（`src/`、`scripts/`、`configs/`、`docs/`、`outputs/`、`data/` 等）
- [ ] 没有顶层散落的临时文件（`a.py`、`test.ipynb`、`tmp.csv` ）
- [ ] `.gitignore` 排除了大体积过程产物（`checkpoints/`、`*.pt`、`logs/`、`*.npy`、`__pycache__/` 等）
- [ ] 没有意外提交的私密文件（`.env`、`*.key`、`*.pem`、`token.json`）

### 2.2 路径与配置

- [ ] 没有任何 `/Users/...`、`C:\Users\...`、`/home/<某用户>/...`、`D:\...` 形式的绝对路径
- [ ] 路径用 `Path(__file__).resolve().parents[N]` 或 `pathlib` 自动定位
- [ ] 所有数据 / 结果路径都集中在 `configs/` 或 `paths.py`，不散落在多个脚本里
- [ ] `--data-root` / `--output-dir` 等命令行参数能覆盖默认路径，方便接收方放到自己的目录

### 2.3 环境与依赖

- [ ] `environment.yml` / `requirements.txt` / `renv.lock` / `DESCRIPTION` 之一存在并锁定主要依赖版本
- [ ] Python 项目说明 Python 版本（如 `3.8` / `3.10` ）
- [ ] 涉及深度学习的项目说明 CUDA / cuDNN / PyTorch / TensorFlow 版本组合
- [ ] R / MATLAB 项目说明运行环境版本与必装包
- [ ] 提供至少一种"无 conda" 的备选安装方式（venv + pip / Docker）
- [ ] 提供环境自检脚本（如 `scripts/check_runtime.py`）

### 2.4 Markdown 文档（重点）

每份 md 都过一遍下面的清单：

- [ ] 不含"客户"二字
- [ ] 不含 §0 列出的 AI 味词汇
- [ ] 句子简短直接，没有论文腔 / 公关腔 / 推广腔
- [ ] 复现命令可以原样复制粘贴，且每条命令前面写明：**目的、运行命令、预期输出、失败时常见原因**
- [ ] 正式文档入口收束为 `README.md` + 一个复现文档 + 一个报告文档，旧文档已归档
- [ ] 复现文档只回答“怎么装、怎么跑、怎么看是否成功”，不塞长篇实验讨论
- [ ] 报告文档写清技术实现细节、公式/伪代码、指标定义、方法对比、结果分析和消融
- [ ] 报告正文只保留最终最佳版本；中间尝试不作为主结果展示
- [ ] 至少包含以下内容（README 或 `docs/reproduction_guide.md`）：
  - [ ] 项目简介
  - [ ] 项目目录结构
  - [ ] 环境要求（OS / Python / CUDA / 显存 / 磁盘 / 网络）
  - [ ] 环境配置步骤（conda + pip 双路径）
  - [ ] 数据集准备步骤（下载来源、放置位置、目录结构、校验方式）
  - [ ] 一键复现命令
  - [ ] 分步运行命令
  - [ ] 输出结果位置
  - [ ] 如何验证复现成功
  - [ ] 常见问题排查
  - [ ] 注意事项 / 已知限制

### 2.5 数据集（公开数据不打包时）

- [ ] 数据集名称与官方链接
- [ ] 是否需要注册 / 申请 / 同意协议
- [ ] 下载后应放在哪个目录
- [ ] 解压后推荐目录结构 / 文件名是否需保持原样
- [ ] 校验方式（行数、文件大小、MD5、`scripts/check_data.py`）
- [ ] 离线场景的手动下载 / 拷贝步骤
- [ ] 下载失败 / 不完整时的处理

### 2.6 模型权重（不随项目打包时）

- [ ] 是否需要自行训练
- [ ] 训练命令与显存需求
- [ ] 训练后权重保存位置
- [ ] 推理脚本如何读取权重
- [ ] 是否提供公开预训练权重链接

### 2.7 随机性与误差

- [ ] 写明使用的 seed
- [ ] 哪些结果可能有轻微波动（多 seed 平均、CUDA 非确定算子）
- [ ] 合理误差范围（例如 ±0.5 pp）
- [ ] 不承诺"完全逐位一致"，除非项目能做到

### 2.8 结果一致性

- [ ] 文档中的主表 / 关键数字与 `outputs/`（或对应结果目录）的 CSV 一致
- [ ] 文档中的图与 `figures/` 下的实际图对应
- [ ] 文档只指向一个最终推荐结果目录；如有旧结果目录，必须标为归档 / 对照 / 消融
- [ ] 自动回填脚本（如有）跑一次后无变化
- [ ] 时间戳 / 版本号 / commit hash（如文档中出现）已更新

## 3. 处理模板

### 3.1 "客户" 替换

```bash
# 先列举出现位置
grep -rn "客户" <repo> --include="*.md"

# 逐处替换（按上下文选择最合适的词）
# 客户电脑 → 本地电脑 / 目标电脑 / 复现环境
# 客户可复现 → 使用者可复现 / 本地可复现
# 交付给客户 → 项目交付 / 项目使用
# 满足客户需求 → 满足项目要求 / 满足使用要求
```

不要做无脑的全局替换。每一处都要看上下文。

### 3.2 硬编码路径替换

Python 模板：

```python
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]  # 视脚本深度调整 parents[N]
DATA_ROOT = PROJECT_ROOT / "data"
OUTPUT_ROOT = PROJECT_ROOT / "outputs"
```

R 模板：

```r
project_root <- here::here()       # 推荐 here 包；或 rprojroot::find_rstudio_root_file()
data_root    <- file.path(project_root, "data")
output_root  <- file.path(project_root, "outputs")
```

MATLAB 模板：

```matlab
project_root = fileparts(mfilename('fullpath'));
data_root    = fullfile(project_root, '..', 'data');
output_root  = fullfile(project_root, '..', 'outputs');
```

入口脚本统一暴露 CLI 参数：

```python
parser.add_argument("--data-root", default=str(DATA_ROOT))
parser.add_argument("--output-dir", default=str(OUTPUT_ROOT))
```

### 3.3 README 推荐骨架

```markdown
# <项目名>

<一句话说明：做了什么、用什么数据、主要结果指向哪份报告>

## 目录速览

| 路径 | 内容 |
| --- | --- |
| `src/` | 算法实现 |
| `scripts/` | 复现入口脚本 |
| `configs/` | 默认运行配置 |
| `docs/` | 报告与复现说明 |
| `data/` | 数据集放置目录（不随项目提供，需另外下载） |
| `outputs/` | 最近一次跑出的 CSV、PNG、env.json |

## 1. 快速开始

```bash
conda env create -f environment.yml
conda activate <env_name>
python scripts/run_all.py
```

详见 [`docs/reproduction_guide.md`](docs/reproduction_guide.md)。

## 2. 数据准备
（来源 / 下载步骤 / 目录结构 / 校验）

## 3. 分步复现
（命令 + 每条命令的预期输出）

## 4. 输出位置 & 如何验证

## 5. 常见问题
```

### 3.4 reproduction_guide.md 推荐章节

```markdown
# 复现说明

§0 推荐配置（OS / Python / 显存 / 磁盘 / 网络）+ 参考耗时
§1 环境准备（conda 主路径 + pip/venv 备选 + 验证命令 + 激活失败排查）
§2 环境自检（check_runtime.py 用法）
§3 数据准备（自动下载 / 手动下载 / 校验 / 失败处理）
§4 复现执行（一键 + 分步 + 子集）
§5 结果校验（关键产物清单 + 与基准结果偏差排查）
§6 常见问题（≥ 6 条按场景分组）
```

### 3.5 环境自检脚本骨架

```python
# scripts/check_runtime.py
import importlib, sys
REQUIRED = ["torch", "numpy", "pandas", "yaml", "sklearn", "scipy", "matplotlib", "tqdm"]

for mod in REQUIRED:
    try:
        m = importlib.import_module(mod)
        print(f"{mod}: {getattr(m, '__version__', 'unknown')}")
    except Exception:
        print(f"{mod}: MISSING")
        sys.exit(1)
```

## 4. 输出规范

执行该技能时，按下面顺序输出（中间过程可以省略，但下面 4 块必须给到使用者）。

### 4.1 基线评估卡（Step 1 后）

```
基线评估
- 项目类型：<Python/R/MATLAB/混合>
- 入口脚本：<列出>
- 文档清单：<列出>
- 结果目录：<列出>
- 数据集：<是否在仓库内 / 下载链接是否清楚>
- 环境文件：<environment.yml / requirements.txt / 都没有>
- 风险点：<3-5 条最值得先解决的问题>
```

### 4.2 命中清单（Step 2 后）

```
命中清单
- "客户" 字样：N 处（文件:行号 …）
- 硬编码绝对路径：N 处（文件:行号 …）
- AI 味词汇：N 处（文件:行号 …）
- 冗余 / 待归档目录：N 个
- 缺失的文档章节：…
- 缺失的环境 / 数据说明：…
```

### 4.3 修改方案（Step 3 前）

按"必须做 / 建议做 / 待使用者裁决"三类列出，每条写清"动什么 + 风险"。涉及删除 / 移动文件的，使用者点头之前不要执行。

### 4.4 最终交付检查表（Step 5 后）

```
交付前检查
[ ] 全部 md 不含"客户"二字
[ ] 没有硬编码绝对路径
[ ] 一键复现命令可执行（已静态校验）
[ ] 文档命令与 scripts/ 下脚本一一对应
[ ] 正式文档已收束为 README + 复现文档 + 报告文档
[ ] 旧 Markdown / 中间版本说明已归档，不作为正式入口
[ ] 报告只保留最终最佳版本和必要对照，不堆叠中间尝试
[ ] 报告写清技术实现细节、指标定义、结果分析和消融结论
[ ] 数据集下载步骤完整
[ ] 环境配置步骤覆盖 conda + pip 双路径
[ ] 关键数字与 outputs/ 下 CSV 一致
[ ] 文档只指向一个最终推荐结果目录
[ ] 没有泄露私人路径 / token / 私密文件
[ ] 已知限制与误差范围已写明
[ ] AI 味词汇清理完毕
```

未通过项必须列出原因和建议处理方式，不要直接打勾混过去。

## 5. 反模式（务必避免）

- 不要在没看清楚的情况下 `rm -rf` 任何目录。
- 不要为了"看起来整洁"删掉复现需要的文件。
- 不要把"客户"机械全局替换成"用户"——有些场景应该是"使用者"或"复现环境"。
- 不要把所有 md 重写成同一种模板。每份文档都有自己的目标读者，README 要轻、reproduction_guide 要细、final_report 要技术。
- 不要在文档里写"经过本次优化，本项目可复现性显著提升"这类总结性套话。
- 不要为了避免 AI 味把文档改得过于口语化。技术文档允许严谨，但不允许浮夸和空洞。
- 不要在没有跑过 / 没有静态校验过的情况下声称"已通过复现校验"。
- 不要承诺"完全一致"或"零误差"，除非项目本身确实能保证。

## 6. 与其它技能的协作

- 涉及修改 `~/.claude/settings.json` 的需求 → 走 `update-config` 技能。
- 涉及代码审查（diff 级评审）→ 走 `review` / `simplify` 技能。
- 涉及安全检查（凭证泄露 / 风险代码）→ 走 `security-review` 技能。
- 该技能只负责"交付前的项目级体检与文档打磨"，不要越权去做完整代码评审或安全审计。
