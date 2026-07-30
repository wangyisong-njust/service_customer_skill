# 项目交付画像

只加载与当前项目有关的部分。所有画像共享：正式边界、可移植路径、依赖说明、命令验证、accepted-run 清单、证据等级和未验证项披露。

## 画像选择

| 项目特征 | 采用画像 | 额外重点 |
| --- | --- | --- |
| Python 脚本、包或服务 | Python | 包入口、CLI、lock 文件、测试 |
| PyTorch/TensorFlow/JAX、训练与 checkpoint | 深度学习 | GPU 软件栈、数据划分、权重、随机性 |
| R 统计分析 | R | `renv.lock`、session info、项目根定位 |
| MATLAB/Simulink | MATLAB | 版本、toolbox、entry script、无 GUI 运行 |
| AnyLogic 或其它专有仿真 | 专有工具 | 软件版本、模型文件、实验配置、导出结果 |
| 通信/控制/数值仿真 | 仿真 | 参数表、随机种子、单位、基线与绘图链 |
| 论文复现或科学报告 | 科研 | 证据来源、报告规则、实验选择与限制 |
| Windows 本地 + Linux/远程 GPU | 混合平台 | shell、编码、回传、主机与断点来源 |

## 通用交付边界

把内容分为五组，不要求都进入同一个 Git 仓库：

1. `code`：源码、配置、测试和正式入口。
2. `data`：原始数据、处理中间数据、划分文件及其许可证/访问条件。
3. `weights`：预训练权重、最终 checkpoint、优化器状态和读取方式。
4. `results`：accepted run 的预测、指标、图、日志和报告。
5. `history`：负结果、探索性脚本和旧文档；保留追溯性，但不作为正式入口。

对每组写明：是否入库、获取或传递方式、字节数/规模、SHA256、许可证或隐私限制、权威位置。

## Python

- 优先使用 `pyproject.toml` 或明确的 requirements/lock 组合；不要声称未测试的版本范围。
- 检查 `python -m <package> --help` 或入口脚本 `--help`。
- 路径基于项目根或 CLI 参数，避免依赖当前工作目录。
- 测试至少覆盖导入、配置加载、缺失输入提示和不覆盖正式输出。
- Notebook 不能是唯一入口；若保留 Notebook，检查代码单元语法并说明执行顺序。

## 深度学习

- 记录 Python、框架、CUDA build、cuDNN、驱动、GPU 型号、显存、混合精度和分布式设置。
- 数据划分文件、标签映射和预处理必须有哈希或可重建规则。
- checkpoint 记录模型结构/配置兼容信息；加载时优先安全反序列化选项。
- 区分 `smoke`、重评估 checkpoint、断点续训和从头训练。
- 报告训练耗时、推理耗时、峰值显存的测量条件，不从其它硬件外推成事实。

## R

- 提供 R 版本、`renv.lock` 或等价依赖快照和 `renv::restore()` 验证。
- 使用 `here`、`rprojroot` 或显式项目根，不依赖 `setwd()` 指向个人目录。
- 保存 `sessionInfo()` 或 `sessioninfo::session_info()` 作为证据。
- 明确随机种子、并行 backend、locale 和可能影响结果的 BLAS 实现。

## MATLAB / Simulink

- 记录 MATLAB release、操作系统、必需 toolbox、Simulink 版本和许可证要求。
- 提供一个顶层 `.m` 入口，使用 `mfilename('fullpath')` 定位项目根。
- 可行时提供 `matlab -batch` 无 GUI 命令和成功标志。
- 对 `.mat`、`.slx`、生成代码和外部求解器分别说明版本兼容性。

## AnyLogic 与其它专有工具

- 记录准确软件版本、edition、插件、Java runtime 和许可证需求。
- 说明打开哪个模型文件、运行哪个 experiment、参数位置、停止条件和导出目录。
- 保存实验参数、随机种子和机器可读输出；截图不能作为唯一结果证据。
- 无法自动化执行时标为 `NOT_RUN`，给出人工验收步骤和预期界面/文件。

## 通信、控制与数值仿真

- 集中列出单位、采样率、信道/噪声模型、边界条件和随机种子。
- 生成图表的脚本与输入表一一对应；图中的曲线标签必须能追到配置。
- 对基线使用相同数据、预算、停止条件和评估实现。
- 对数值容差说明绝对/相对误差和适用量纲。

## 文档拓扑

不要机械限定为三份 Markdown。推荐最小入口是 README 加一张“权威文档地图”。项目按需增加：

- reproduction guide：怎么装、怎么跑、怎么确认成功；
- technical report：方法、指标、结果和限制；
- data card：来源、许可、字段、划分和敏感信息；
- model card：用途、权重、输入输出、限制和风险；
- API/deployment guide：只有项目确实包含服务或部署时才创建。

每类信息只指定一个权威来源，避免多份文档维护同一组数字。
