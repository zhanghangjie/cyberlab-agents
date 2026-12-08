# Diff 预算钩子（提案，未启用）

本目录只放提案文件；**没有**在 `.claude/settings.json` 中注册 hooks。

## 能力边界

- `PreToolUse` 在 `Write/Edit` 前运行，可以基于**当前**累计 diff 拒绝下一次写入；它无法撤消已经发生的写入，也无法准确预知本次写入后的总行数。
- `PostToolUse` 在写入后运行，只能报告/阻断后续流程；文件已经写入，不能回滚。
- 因此钩子只能作为 defense-in-depth；**分阶段调用 + 主 Agent 每阶段 `git diff --stat` 校验**才是主控制。

## 拟议接线（需用户另行批准，未落盘）

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          {
            "type": "command",
            "command": "python .claude/hooks/check_diff_budget.py"
          }
        ]
      }
    ]
  }
}
```

运行时由任务编排器设置：

```text
CYBERLAB_DIFF_BASE=origin/main
CYBERLAB_DIFF_BUDGET=<该阶段行数上限>
```

## 当前权限与秘密扫描（2026-12-08）

- 用户级 `settings.json` 当前没有 `permissions` 键，也没有 hooks；项目 `.claude/` 原先只有 agents。
- 本提案新增 `permissions.deny`，覆盖 `.env`、私钥/证书、`secrets/`、`credentials*` 的 Read；不覆盖 Bash/解释器绕过，真实凭据不得放入工作区。
- 仓库仅跟踪 `.env.example`（本地开发占位密码），未发现真实凭据；测试夹具使用 `S-T05-1` 等合成学号。`secret-scan` 通过。
