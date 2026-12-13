# W2 交接 · 2026-12-13

本节更新旧版 W1 交接。先 fetch origin main，核实分支、PR 目标和 CI，以远端实际合并状态为准。主工作区 W2 任务包有用户未提交差分，原 PR1 工作树有暂存快照，均须保留。用独立工作树续接。

- 上次核对 main 为 4491d12（#108），已含配置热加载、班级、CSV、事件写入及 SSE B1。W2 已启动，旧文中的“未启动”仅供历史追溯。
- 首批交用户手动合并的 main PR 依次为 #109 SSE B2（09314d4）、#110 用户列表（ef10112）、#111 契约与任务包（brief v0.4、phase2 v1.20）。不要自动合并。
- 第二批为 #112 用户创建（76ed253）、#113 用户修改（d5899e6）、#114 账号恢复（a770b2c）。当前依次基于前一个代码分支。先确认前置进入 main，再逐个对齐 main 核实差分、跑 CI 后交用户合并。禁止直接合入依赖分支。#112 需要 #111 的事件登记，否则 C-21 失败。
- U1–U3 共 538/550，U4 113/150。U3 已修复 PATCH null、并发改角色、恢复归档班时撤权。U4 已覆盖 CSV 凭据丢失、重置并发、旧 JWT、强制改密和审计回滚。两段均已复审。92c3208 是旧检查点，不从该处重做。
- 本地 codex/users-validation 的 88dd04f 仅用于合并验证，禁止推为交付分支。若本机无此树，可由上述 PR 重建。交接文档无需进入业务分支。
- 读治理 §2.2.1、PROGRESS 最近记录、W2 末节和 R-044。下一业务项为 weights，之后 quotas、通用配置和恢复、E01、E02。保留 41 键校验和版本规则的前置条件。T06 仍 CONDITIONAL，auth 不部署。
- 常规疑问按默认表处理。授权、跨班、审计、幂等及沙箱保留专项核验。复用同提交有效证据，迭代定向、最终全量，按依赖批量交付。避免重复裁决、只测孤立模块及提前建设无消费者的设施。

---

# HANDOFF — 会话收尾交接（2026-12-09）

## 1. 元信息
- 日期 2026-12-09｜会话序号：W1 收尾/交接｜执行者：Claude Code｜模型 deepseek-flash[1m]
- main HEAD 以 `git rev-parse --short HEAD` 为准；W1 收尾基线 `1332c27`（PR #70 已合并），tag `w1-complete` 指向 `9c12105`；当前分支 `main`；工作区 clean
- W1-T02b 热修复基线 `fb6061c`（PR #77 已合并），annotated tag `w1-hotfix.1` 指向该提交。原 tag `w1-complete` 保留在 `9c12105`。
- 基线：brief v0.3｜phase2 v1.10（R-034/R-035）｜governance v1.4｜CLAUDE.md 68 行
- 来源：R-039、R-040、PR #67/#68/#69、文件路径均见各节

## 2. 阅读顺序
1）指令文件（CLAUDE.md）→ 2）本文件 → 3）PROGRESS 最近 3 行 → 4）`docs/tasks/W3-SEC-PRE-task-package.md` 与 W2 当前任务包 → 5）第 4 节 R 条目；其余按需检索，不通读 phase2（R-032）。

## 3. 当前位置
- 波次：W1 已完成并打 tag `w1-complete`（R-039）；**W2 未启动**。
- 已完成：W1 全部任务与审计/运维（PR #16–#41、#43–#69；见 PROGRESS）。
- W1-T02b 已完成并合并（#77）；R-043 测试替身范围例外见 #76。W2 仍未启动，等待用户明确“进入 W2”后在新会话做 Preflight。
- 进行中：无；PR #70 已合并（R-040、W3-SEC-PRE 草案、HANDOFF/PROGRESS 更新）。
- 下一个动作（唯一）：等待用户明确“进入 W2”；未收到指令前不派构建角色、不改代码、不部署。
- 分支保留：`builder/w1-t04-config-service` b9efc11（T04b）、`audit/r027-route-parser-full` bf7b250（R-029 备份）、tag `backup/r026-before-rebase`；其余 builder/docs/ops/audit 分支对应 PR 已合并，可删（删除前确认 PR，R-028/R-029）。

## 4. 生效中的裁决摘要
| R | 一句话结论 | 约束任务 |
|---|---|---|
| R-039 | W0/W1 冻结：只追加，不改旧语义；W4 backlog 不实现 | 全部后续任务 |
| R-040 | W3-SEC-PRE 草案仅 docs；10 项待裁决；W1 残余确认 | W3 及之后 |
| R-038 | OPS 整改与 F4 条件关闭；T06 仍 CONDITIONAL | 部署/限流 |
| R-037 | A01/A02 审计增强；audit-maintainer 一次性映射 | 审计 |
| R-036 | T09 bootstrap CLI 预算与实现细则 | T09 后续 |
| R-035 | T06b 常量 60/64/4；T02 停点偏差一次性例外 | 限流/流程 |
| R-034 | T01d、D2 pwd 指纹、D3 T06b、D4 改密限流、D5 延期 | auth |
| R-033 | 只信 X-Real-IP；Nginx 覆写；API 不对外 | 部署/限流 |
| R-026 | T04b 必须排在 W2 admin PUT 与 config_updated 之前 | W2 |
| R-028 | 分阶段调用、80% 停点、先估算后执行 | 全部任务 |

## 5. 待用户裁决
| 编号 | 问题 | 选项 | 推荐 | 阻塞 |
|---|---|---|---|---|
| D1 | W3 运行时 runc 共享内核 / gVisor / Kata | 三选一 | 先 ADR 评估 | W3 沙箱 |
| D2 | 校园网/公网授权、使用条款、学生告知 | 用户/学校定 | 先书面授权 | 部署 |
| D3 | 管理员全域可见范围/分级/双人复核 | 分级或审批 | 分级+查看审计 | W4 |
| D4 | 终端命令记录级别与留存 | 摘要/完整/键击 | 仅摘要 | W3 设计 |
| D5 | 轨迹/告警留存、导出、删除策略 | 用户/学校定 | 先定留存 | W4 |
| D6 | “真实攻击”定义 | 平台内/外部/两者 | 两者分开建模 | W3 |
| D7 | 并发目标与硬件规格 | 50 人参考或硬上限 | 50 参考不写死 | W3 |
| D8 | 是否允许 IDS/流量审计采集 | 是/否/仅检测 | 仅检测层 | W4 |
| D9 | W3/W4 分界 | 按草案或调整 | 按草案 | W3 |
| D10 | 是否转正式 W3 任务包/phase2 升版 | 是/否 | 先评审草案 | W3 |
| D11 | T06 转 PASS | 授权/继续 CONDITIONAL | 继续 CONDITIONAL | 部署 |
| D12 | 启动 W2（首任务 T04b） | 启动/等待 | 启动 T04b | W2 |

## 6. 阻塞、已接受残余、已知缺口
- T06 CONDITIONAL（R-038）：NAT 互锁、进程内单实例、F13 口径；未授权不得写 PASS。
- F4 仅对当前 compose 拓扑有效；发布 api 端口/换代理/改网络须重测并重开（R-038）。
- 残余：A04 两 minor、T09 getpass/stdin/异常输出缺测、OPS `error_log crit`/digest 未钉/w3 worker 接线、api access log 查询参数、Host 透传（R-039）。
- 缺口：W3 四个服务无实现；T04b/T03 未做；W3-SEC-PRE 仅草案（R-040）。
- 特殊需求：W3 安全交接桌面文档已压缩入库 `docs/tasks/W3-SEC-PRE-task-package.md`（220 行，草案，未批准、不实现）；W4 backlog（行动轨迹/攻击路线/溯源）仍不实现。

## 7. 审计与测试基线
- `contract_audit.py --mode dev`：exit 0，`SUMMARY total=28 pass=17 fail=0 not_implemented=11`；C-01 NI 80。
- `--self-test`：exit 0，62 用例 + 汇总行。
- `pytest backend/tests -q`（临时 PG16，库名 `_test`）：122 passed，覆盖率 97.14%；`git diff --check` exit 0。
- W1-T02b 门禁（PR #77）：后端 124 passed，覆盖率 97.08%；dev 审计 17 PASS / 0 FAIL / 11 NI，exit 0。代码与安全复审均通过，T06 保持 CONDITIONAL，auth 未部署。
- 下一个预期 NI→PASS：无（W1 范围）；C-04/C-08 等 W3 生成物；C-01 仍 NI。

## 8. 成本账本（本会话，按角色/模型）
| 角色 | 模型 | tokens |
|---|---|---|
| 构建 | deepseek-flash[1m] | 79,429 + 149,485 + 225,404 + 73,086 ≈ 527k |
| 代码审查 | deepseek-flash[1m] | 328,029 + 187,368 ≈ 515k |
| 安全审查 | deepseek-v4-pro[1m] | 40,962 + 56,387 + 60,743 + 25,606 + 131,190 ≈ 315k |
| 审计执行 | deepseek-flash[1m] | 116,483 + 140,010 ≈ 256k |
| 运维执行 | deepseek-flash[1m] | ≈ 716k |
| 架构 | deepseek-flash[1m] | 49,799 + 63,653 + 128,613 ≈ 242k |
| 主 Agent | deepseek-flash[1m] | 未获取（工具不回传） |
- 校准：本会话实测约 500–850 tokens/diff 行；预算按任务包逐项给，80% 停点为强制。

## 9. 角色与权限（当前承担方式）
| 角色 | 职责 | 可写路径 | 当前承担 |
|---|---|---|---|
| 主 Agent | 协调/验收/串行提交 | docs/progress、决策日志、任务包（docs） | 本会话执行者 |
| 构建 | 业务代码与测试 | backend/src、backend/tests（按任务包） | deepseek-flash[1m] 执行 |
| 代码审查 | 正确性/回归/范围 | 只读 | deepseek-flash[1m] |
| 安全审查 | auth/沙箱/网络/密钥边界 | 只读 | deepseek-v4-pro[1m] |
| 架构 | phase2 与设计 docs | docs/phase2、docs/tasks | deepseek-flash[1m] |
| 需求分析 | 需求结构 | 只读 | 按需 |
| 审计维护 | 审计脚本/契约测试 | scripts/contract_audit.py、backend/tests/contract | 一次性角色映射（R-037） |
| 运维 | docker/compose/ops | docker/、docker-compose.yml、.env.example | deepseek-flash[1m] 执行 |

## 10. 红线（≤5 行，指向指令文件）
1. 契约优先级：brief v0.3 > phase2 > governance > CLAUDE.md > 任务包（CLAUDE.md）。
2. 不得绕过 Dispatcher/EventBus/DataSanitizer/PolicyGuard/llm_gateway（CLAUDE.md 绝对禁止）。
3. 不得改测试标准/审计脚本/期望值来变绿（CLAUDE.md/ R-028）。
4. W0/W1 只追加，不删不改旧语义（R-039）。
5. T06 未授权不写 PASS；auth 不部署学生环境；F4 拓扑变更需重测（R-038）。

## 11. 新会话首条提示词
“你是新会话主 Agent。先运行 `git rev-parse --short HEAD`、`git status --short`，确认 main 含本 HANDOFF 且 tag `w1-complete`；读 CLAUDE.md、本 HANDOFF、PROGRESS 最近一节与 `docs/tasks/W3-SEC-PRE-task-package.md`。未收到用户‘进入 W2’指令前只做只读核对并汇报，不派构建角色、不改代码、不部署。W2 首个建议任务为 T04b ConfigService LISTEN/热加载（R-026）。”

## W2 → W3 Antigravity 续接（2026-12-13，优先于旧交接）

启动时核对 git status、远端 main 和最新 PROGRESS、R-044、任务包及治理末节。664a188 已含 #117。W2 未退出，不提前启动 W3。保留主工作区差分及 PR1 暂存。用独立工作树，按仓库命令执行并记录退出码。不要假设 Codex 角色、工具、记忆或钩子可用。先验证角色与权限映射，缺必需独立审查能力则暂停相关阶段并报告。人工合并。
1. 业务闭环。按 E01 五条流程、E02 恢复证据核对缺口，未验证项不得转为通过。
2. 配置复杂度。写入暂缓。读取本地 370a8e7 末节未批提案，缺少该提交时从原仓库取回。核对 CSV 固定 24 位、模型别名来源、关联版本及持久历史。按任务包末节约束设计。
3. 治理成本。按治理末节合并相关代码与测试，先契约后实现，避免重复对齐。保留审计与权限并发负测。
