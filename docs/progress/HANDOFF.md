# HANDOFF — W1 T01 会商收尾（T00a 启动前换会话）

## 1. 元信息
- 日期：2026-12-08｜会话：W1 T01 拆分（T01a 启动前）｜执行者：Claude Code｜模型：deepseek-flash[1m]（R-031/R-032）
- main HEAD：bd6c574（#40）｜当前分支：docs/r032-t01-split｜本工作区：docs-only PR；主工作区仅未跟踪 `.codex/`、`AGENTS.md`
- 基线：brief v0.3｜phase2 v1.8｜governance v1.4｜CLAUDE.md 68 行
- 已合并 PR：#28 #34 #32 #33 #35 #29 #30 #31 #26 #27 #36 #37 #38 #39 #40 #41（git log origin/main）

## 2. 阅读顺序
1. CLAUDE.md → 2. 本 HANDOFF → 3. PROGRESS 最近一节 → 4. W1 任务包 T01a/T01b 小节 → 5. R-032、R-031、R-030、R-029、R-023、R-024、R-026、R-028；其余按需检索，不通读 phase2（R-032；PROGRESS）。

## 3. 当前位置
- 波次：W1；已完成 T05、T04a、T04c、A03a、T00a、OPS-W1-02；T01 Preflight + 会商完成；R-030/R-031/R-032 已裁决；T01 拆 T01a/T01b，均未 Execute。
- 进行中：本 R-032 docs PR（任务包/HANDOFF/PROGRESS/决策日志）。
- 下一个动作（唯一）：合并本 docs PR → T01a Execute（R-031 五项前置，≤150 行）。

**后续计划（非当前动作）**：T01a 审查/合并 → T01b（login→`/auth/me`，≤600 行）→ T06/T02/T09。
- 分支保留：`audit/r027-route-parser-full` bf7b250（A03b 合并前保留）；`builder/w1-t04-config-service` b9efc11（T04b 合并前保留）；`audit/r027-route-parser` 与 full 同 SHA，可删（R-028/R-029）。
- 已合并可删（确认 PR 后）：builder/w1-t04a-config-core、builder/w1-t04c-config-hardening、audit/r027-route-parser-a03a、docs/r024…r028、ops/claude-budget-control、ops/agent-models-permissions、builder/w1-t05、w1-t07、w1-t07b、audit/grants-matrix-db（PR #16/#18/#19/#20/#23/#24/#26/#27/#28/#29/#31/#32/#33/#34/#35）。
- 历史分支（如 docs/demo-minimal-loop、docs/w1-task-package、docs/phase2-v1.5/v1.6）未逐支核对，默认保留；删除前必须与 main 比对或确认对应 PR，不得因“历史”直接删。

## 4. 生效中的裁决摘要
| R | 一句话结论 | 仍约束的任务 | 来源 |
|---|---|---|---|
| R-029 | T01 前置、预算/会商/外部评审、残余风险确认 | T01 | 决策日志 R-029 |
| R-030 | T01 Q1–Q4 裁决、T00a 拆分、main_api 授权与 A03b 仅豁免 T01 | T00a、T01 | 决策日志 R-030 |
| R-031 | T00a 安全裁决；T01 五项前置；OPS-W1-02 关闭 uvicorn 日志 major | T01a、OPS | 决策日志 R-031 |
| R-032 | T01 拆 T01a/T01b；main_api 重构/`debug=False` 授权；T01a 五项前置 | T01a、T01b | 决策日志 R-032 |
| R-028 | A03a/A03b 拆分；分阶段硬停；安全 reviewer/权限提案 | A03b、全部任务 | 决策日志 R-028 |
| R-027 | 不新增 T04d；每 diff 行 1,526/1,765 tokens | T04b、成本 | 决策日志 R-027 |
| R-026 | T04b 推迟 W2，先于 admin PUT；T04c 完成 | T04b、W2 | 决策日志 R-026 |
| R-025 | T04 拆 a/c；C-24 修复；预算教训 | 已完成 | 决策日志 R-025 |
| R-024 | ConfigService 接口/失败语义；main_api 接线 | T01/T04b | 决策日志 R-024 |
| R-023 | T01 JWT/Argon2/顺序/预览裁决 | T01 | 决策日志 R-023 |
| R-021 | username 纯数字 1–15 位，保留前导零 | T01/T09 | 决策日志 R-021 |
| R-012 | 401 INVALID_CREDENTIALS、403 USER_DISABLED、422 INVALID_PASSWORD 等 | T01/T02 | 决策日志 R-012 |

## 5. 待用户裁决（均待批准，不是决策）
| ID | 问题 | 选项 | 推荐 | 阻塞范围 |
|---|---|---|---|---|
| P-01 | 是否每次只开一个阶段并附交接说明 | A 是 / B 否 | A | 全部任务 |
| P-02 | 任务包内联必读摘录还是只给章节 | A 内联 ≤200 行 / B 章节 | A | T01 |
| P-03 | reviewer 是否分级（普通/安全） | A 分级 / B 统一 | A | T01/T06/T02 |
| P-04 | 会话纪律（新会话只读指定文件） | A 是 / B 否 | A | 全部 |
| P-05 | 每任务一个 docs PR | A 是 / B 合并批 | A | 全部 |
| P-06 | Preflight 范围是否进一步收窄 | A 收窄 / B 保持 | A | T01 |
| P-07 | 是否设任务级 token 预算 | A 是 / B 否 | A | 全部 |
| P-08 | A02 是否取消：tests/contract 已覆盖少授权（test_matrix_selfcheck.py:54-68 `test_missing_grant_fails`、`test_missing_sequence_privilege_fails`；test_matrix_db.py:92 双向比对） | A 取消 / B 保留 | A（需你批准） | A02 |
| P-09 | A01 是否推迟 W2 | A 推迟 / B W1 | A | A01 |
| P-10 | OPS-W1-01 是否推迟到演示前 | A 推迟 / B W1 | A | OPS |
| P-11 | T06 时机：W1 内完成 vs 首次部署到学生可访问环境前 | 利弊分析尚未做 | 待分析 | T06 |

> T01 Q1–Q4 已由 R-030 裁决；R-031/R-032 已裁决；P-01～P-11 仍未批准，不得据此执行。

## 6. 阻塞、已接受残余风险、已知缺口
- 阻塞：R-032 docs PR 未合并；T01a 未 Execute；本机 Docker Desktop daemon 未运行，pytest 需先启动（R-032）。
- 残余风险：ConfigService 无热加载，W1 内配置变更需重启（R-026/T04b）；`_connect` 编解码失败连接对象泄漏（R-027/T04b）；改密后旧 JWT 至 exp 前仍有效（R-023/B-08）。
- 缺口：C-01 因 §3.3 有 83 条未实现路由仍 NI；C-02 无前端仍 NI；A03b 跨模块/WS 解析未做（R-028）；A03a 4 个 minor 解析边界留 A03b。
- 备份：A03 完整 429 行 `audit/r027-route-parser-full` bf7b250；T04 完整 577 行 `builder/w1-t04-config-service` b9efc11（R-028/R-025）。

## 7. 审计与测试基线
- `contract_audit.py --self-test` → exit 0；`--mode dev` → `SUMMARY total=28 pass=16 fail=0 not_implemented=12 exit=0`（主 Agent 2026-12-08 实测；C-15/C-07 PASS）。
- `pytest backend/tests -q`：合并前 PR #40 checks 8/8 pass（backend-tests 41 passed）；本地 Docker daemon 当前不可用，T01a 前需启动后重跑。
- 下一个预期：T01a 后错误处理器/422/debug 守卫测试通过，C-15 保持 PASS；T01b 后 C-07/C-13 视实现；C-01 仍 NI（83 条）；C-24 保持 PASS（R-032）。

## 8. 成本账本（按执行者/模型）
| 执行者 | 模型 | 已用/估算 | 说明 |
|---|---|---|---|
| 主 Agent | deepseek-flash[1m] | 0.82–0.98M（估算） | 执行角色 25–30% |
| 执行角色 | deepseek-flash[1m] | 3,274,971（实测） | 含 T05/T07/T04/T04a/T04c/A03 full/A03a/两 reviewer |
| 合计 | | 4.09–4.26M | W1 总预测 5.94–6.80M |
- T01 Preflight+会商实测：155,542 tokens / 53 tools / 381.7s（builder 88,208/43；architect 38,333/5；security 29,001/5）；一次性超限，R-030 已接受，不作外推。
- 校准：T04a 1,526 tokens/diff 行；T04c 1,765；不得外推（R-027）。
- 剩余 W1（T01/T06/T02/T09/A01/A02/OPS）：执行角色 1.48–1.95M + 主 Agent 0.37–0.59M = 1.85–2.54M；T04b/A03b 不计入（R-028）。
- A03a 实际：full 141,045 + Stage A 185,668 + Stage B 209,130 + reviewer 133,631 = 669,474；增量 528,429，高于 120–160k 估算，原因是同一审计线程恢复重复携带上下文（R-028/R-029）。

## 9. 角色与权限
| 角色 | 职责 | 可写路径 | 当前工具/模型 |
|---|---|---|---|
| 主 Agent | 协调/验收/裁决登记 | 不写业务码；docs/ops 受路径约束 | Claude Code / flash |
| 构建者 | 实现/测试/提交 | backend/frontend/tests-unit|integration|e2e | builder / flash |
| 审查者 | 独立质量审查 | 只读 | 普通审查角色 / flash |
| 安全审查 | auth/限流/沙箱/网关安全复审 | 只读 | 安全审查角色 / opus→v4-pro |
| 架构 | phase2/技术契约 | docs/（architect/docs 分支） | architect / flash |
| 需求分析 | US/需求收敛 | 只读 | requirements-analyst / flash |
| 审计维护 | 审计脚本/契约测试 | scripts/、tests/contract（audit/ 分支） | 审计角色 / flash |

- 权限：项目 `.claude/settings.json` 已 deny Read `.env`/私钥/`secrets/`/`credentials*`（PR #34）；写入预算检查机制仅提案，未启用（PR #34）。仓库仅 `.env.example`（本地开发占位密码），无真实凭据；测试学号为合成 `S-T05-1` 等。

## 10. 红线
- 不自行设计接口/错误码/配置/权限；不绕过 Dispatcher/EventBus/DataSanitizer/PolicyGuard/llm_gateway；不改测试标准/审计脚本/期望值；不把未执行写 PASS；不改受保护路径；不先做再补（CLAUDE.md、governance §2/§5/§6）。

## 11. 新会话首条提示词
```text
先确认 R-032 docs PR 已合并、phase2 v1.8 已落盘；未合并则停止。
然后只读 CLAUDE.md、本 HANDOFF、PROGRESS 最近一节、任务包 T01a/T01b 小节；先做 T01a（R-031 五项前置，≤150 行），T01a 审查/合并后再做 T01b；安全审查必须使用 security-code-reviewer，不得用普通 code-reviewer 替代。
```
