# W1-T02b 并发改密修复

待文档 PR 合并且 R-042 的真实子代理验证通过后进入 Preflight。基线为 `w1-complete`（`9c12105`）、phase2 v1.10 §0.1、§3.3、§5.14，裁决见 R-034、R-038、R-039、R-042、R-043。

## 目标与边界

同一账户的两个请求即使都通过旧密码验证，也只允许一个写入新密码。保留单次改密行为、改密限流和旧令牌失效契约。

允许修改的文件

- `backend/src/cyberlab/api/v1/auth.py`
- `backend/src/cyberlab/common/db/repositories/users.py`
- `backend/tests/integration/test_change_password_api.py`
- `backend/tests/integration/test_repositories_pg.py`（仅在仓储负向测试放在此处时改动）
- `backend/tests/unit/test_change_password.py`（R-043 一次性例外，仅为 `_Repo` 追加返回 `True` 的 `update_password_hash_if_current`，保留原有断言）

禁止修改迁移、表结构、phase2、审计脚本或期望、其他业务模块、JWT/pwd claim 和错误码。遵守 R-039 的 W0/W1 冻结规则，保留原仓储方法及既有测试语义。

## 实现与验收

1. 追加 `update_password_hash_if_current(user_id, expected_hash, new_hash, *, must_change_password=None) -> bool`。同一条 `UPDATE` 用 `user_id` 和 `password_hash = expected_hash` 匹配，更新密码及显式传入的标志。匹配零行返回 `False`；事务仍由调用方提交。
2. `change_password` 在校验前保存 `verified_hash`，并将它用于旧密码校验和条件更新。更新失败返回 401 `INVALID_CREDENTIALS`。更新成功才返回 `PasswordChangeResponse(changed=True, must_change_password=False)`。
3. 并发测试应确保两请求都进入旧密码验证，使用同一个旧密码与不同新密码，断言恰好一个 200、一个 401 `INVALID_CREDENTIALS`。断言只有成功者的新密码可登录，旧密码与失败者的新密码均返回 401。
4. 仓储测试直接断言过期哈希返回 `False`，且当前哈希未被覆盖。保留所有单请求改密用例。

## 调度、预算与门禁

- 两项前置条件均满足后，由实际启动的 `.codex/agents/builder.toml` 角色做只读 Preflight，列出各允许文件的预计增删行和各阶段上限。总上限 120 行，80% 停点 96 行。估算越限先拆分；执行每阶段后协调会话用 `git diff --stat` 核对。
- builder 是唯一写业务代码的角色，协调会话负责串行调度和验收。随后实际启动 `.codex/agents/code-reviewer.toml` 和 `.codex/agents/security-code-reviewer.toml` 对应角色进行只读审查。记录代理标识和结论。blocker 或 major 打回，最多两轮；无法实际启动所需角色则报告 BLOCKED。
- 运行 `git diff --check`、`python -m pytest backend/tests -q`、`python scripts/contract_audit.py --mode dev`，记录实际退出码、测试通过数和审计汇总。W1 审计基线为 17 PASS、0 FAIL、11 NI，本修复不预期 NI 转 PASS。

## 收尾

代码 PR 合并后打 `w1-hotfix.1` 或等价标签，保留 `w1-complete` 指向并更新 PROGRESS/HANDOFF。T02b 合并且安全复审通过后，方可准备 W2 正式任务包和 R-044。W2 保持暂停，T06 维持 CONDITIONAL，auth 禁止部署。F4 状态沿用 R-038，不审查或实现 W3-SEC-PRE。
