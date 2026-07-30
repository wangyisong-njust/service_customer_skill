# 最终验收与清单格式

## 1. 基线评估

```text
项目画像：<Python / 深度学习 / R / MATLAB / 仿真 / 混合>
正式边界：<code / data / weights / results / history>
正式入口：<命令与文件>
accepted run：<候选目录或无>
Git：<仓库、分支、提交、是否有未提交改动>
最高现有证据：<等级>
P0 风险：<列表>
P1 风险：<列表>
待确认事实：<列表>
```

## 2. 修改方案

每项使用以下字段：

| 字段 | 内容 |
| --- | --- |
| 优先级 | 必须 / 建议 / 待裁决 |
| 目标 | 相对路径或交付组 |
| 改动 | 具体动作 |
| 风险 | 对运行、accepted run 或历史的影响 |
| 验证 | 静态、smoke、full 或 artifact check |
| 回退 | Git、备份或恢复方式 |

## 3. 最终验收表

禁止只输出勾选框。使用状态和证据：

| 检查项 | 状态 | 证据 | 说明 |
| --- | --- | --- | --- |
| 仓库与秘密扫描 | `PASS_STATIC` | `delivery-audit.json` | P0=0 |
| 文档命令 | `PASS_STATIC` | 命令检查输出 | 仅静态解析 |
| 入口 smoke | `PASS_SMOKE` | 日志与输出目录 | 使用小样本 |
| 完整复现 | `NOT_RUN` | — | 缺硬件/时间 |
| accepted artifact | `PASS_ACCEPTED_ARTIFACT` | manifest、重算日志 | 非从头训练 |

状态必须取自：`PASS_STATIC`、`PASS_SMOKE`、`PASS_FULL`、`PASS_ACCEPTED_ARTIFACT`、`NOT_RUN`、`BLOCKED`、`FAIL`。

## 4. Manifest v2

`build_delivery_manifest.py` 生成的顶层字段：

| 字段 | 含义 |
| --- | --- |
| `schema_version` | 当前为 2 |
| `created_at_utc` | 清单生成时间 |
| `evidence_level` | 最高实际证据等级 |
| `source` | Git 分支、提交、脏状态、远端 |
| `runtime_that_built_manifest` | 生成清单的系统和 Python，不冒充训练环境 |
| `metadata` | 已确认的项目事实；缺失时写 `not recorded` |
| `files` | 正式文件相对路径、字节数和 SHA256 |
| `artifacts` | Git 忽略但需交付的权重/结果记录 |

不要把本机绝对根路径、token 或远程凭据写入 manifest。

科研/模型项目推荐通过 `--metadata key=value` 增加：

- `accepted_run_id`
- `dataset_version`
- `split_sha256`
- `model_seed`
- `hardware`
- `python_version`
- `framework_version`
- `cuda_version`
- `selection_rule`
- `metric_source`

只有原始记录支持的事实才能填写；否则值为 `not recorded`。

## 5. 交付包清单

```text
代码包：<位置、大小、SHA256>
数据包：<不提供 / 受控位置 / 下载来源、许可与校验>
权重包：<不提供 / 受控位置、大小与校验>
结果包：<accepted run、大小与校验>
历史材料：<Git 历史 / 外部归档 / 不进入正式入口>
```

## 6. 最终答复

按以下顺序：

1. 已完成的结果。
2. 关键改动与正式入口。
3. 最高证据等级及执行过的命令。
4. `NOT_RUN`、`BLOCKED`、`FAIL`。
5. manifest 和交付包位置。
6. 移动、删除、归档和外部上传说明。

如果没有完整复现，不使用“全部通过”作为标题。
