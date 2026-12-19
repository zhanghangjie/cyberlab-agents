# 进度账本（每任务一行，≤120 字）

| 任务ID | 状态 | commit | 审计结果 | 遗留 BLOCKED/裁决 |
|---|---|---|---|---|
| T-000 | done | 53ffcdf…dac235d（2026-12-05 已随 W0 全量推送） | dev 12/0/16 exit 0；self-test 39 单元 | 无（CI 七门全绿） |
| T-001 | done | f91b8d6（backend 组） | dev 13/0/15 exit 0；7 passed；line 98.74%≥80%；C-27 48 依赖；reviewer 通过 | 无 |
| T-002 | done | 8f0eee6（docs）+6ed71e8（audit） | dev 13/0/15 exit 0；C-06 PASS(94 对)；G-01~G-09 全闭环 | C-04/07/08 待 W3 产物；§8.6 重算另立 audit 任务 |
| T-003 | done（PR #2 已合并） | 46192b2（squash） | phase2 v1.5+US-001 回写；self-test exit 0；dev 13/0/15 exit 0；C-12 PASS(30 码)/C-14 PASS(58 码) | R-012~R-014 已固化；C-19/C-18 两 audit 任务待立 |
| T-004 | done（PR #3 已合并） | 6b0fe1e（squash） | import-boundary 补 fetch-depth: 0；PR #3 七门全绿 | 无 |
| T-005 | done（临时 PR 已关闭） | PR #4/#5/#6/#7 | path-guard 负向：builder→docs、docs→scripts、feat→docker 均 FAIL；正向 docs→docs PASS | 无；临时分支已删除 |
| T-006 | done（T07a #16 + T07b #18） | 0171833 + 6777f1d（squash） | T07a 457 行/T07b 573 行；21 passed/98.74%；C-18 PASS 58；dev 14/0/14；reviewer major 3→0 | R-019；tests/contract 另立 T-007 |
| T-007 | done（audit #19 + ops #20） | 74ce02c（squash） | tests/contract 12 passed；静态审计未改 exit 0；600 行；contract-db-tests job 八门绿 | ops #20 合并后把 job 加入 required checks |
| W1-T05 | done（PR #23 已合并） | 1e71848（squash） | 27 passed；line 98.87%；dev 14/0/14 exit 0；C-18 PASS 58；reviewer 无 blocker/major | T01/T09 日志脱敏后续；username 规则见 R-021 |
| R-021 docs | done（PR #25 已合并） | 0ab7aa9 | phase2 v1.7 + 任务包；dev 14/0/14 exit 0；backend 27 passed/98.87% | R-021/R-022/R-023；存量字母夹具仅登记 |
| W1-T04a | done（PR #29 已合并） | 6ac3b2b（squash） | 32 passed；line 97.46%；dev 14/0/14；C-24 PASS；reviewer 无 blocker/major（5 minor/nit） | GAP-01 转入 T04c；T04b 推迟 W2 |
| W1-T04c | done（PR #31 已合并） | c166f5f（squash） | 37 passed；line 98.60%；dev 14/0/14；C-24 PASS；reviewer 通过（GAP-T04c-02 P3） | GAP-T04c-02 列为 T04b W2 必修 |
| W1-A03a | done（PR #35 已合并） | e1cad0c（squash） | 271 行；44 self-test PASS；dev 14/0/14；C-24 PASS；reviewer 通过（4 minor） | A03b 推迟至首个跨模块 include/agents/WS 前；full 备份 bf7b250 |
| W1-T00a | done（PR #40 已合并） | bd6c574（merge） | 145 行；41 passed/98.67%；audit 16/0/12；C-15 PASS；security 1 major→OPS-W1-02 | R-031；OPS-W1-02 已关闭 |
| OPS-W1-02 | done（PR #41 已合并） | 1ee413b（merge） | 147 行；42 passed/98.27%；audit 14/0/14；security 两轮无 blocker/major | R-031 major 关闭；残余 minor 记录 |
| W1-A03b | done（PR #44 已合并） | 41e41d1（merge） | 256 行；self-test 全 PASS；dev 16/0/12；真实 T01b 17/0/11；code-reviewer 无 blocker/major | re-export 一跳/WS 负向 minor 留后续 |
| W1-T01a | done（PR #43 已合并） | f055c41（merge） | 150 行；49 passed/98.30%；audit 16/0/12；C-15 PASS | T06 需补 429 Retry-After；HTTPException(400) 取舍记录 |
| W1-T01b | done（PR #45 已合并） | c597715（squash） | 615 行（含 15 安全负向测试例外）；67 passed/96.79%；audit 17/0/11；C-01 NI 81、0 UNRESOLVED；security major closed | T06 前 auth 不得暴露生产；T01c/T06 minor 记录 |
| W1-T01 | done（T01a #43 + T01b #45；R-030/R-032） | f055c41 + c597715 | T01a 49 passed/98.30%；T01b 67 passed/96.79%；audit 17/0/11 | 未启动 T06/T02/T09；T01c/T06 minor 待办 |
| W1-T06 | done（PR #48 已合并） | 68f8270（squash） | 276 行；全量 83 passed/96.77%、audit 17/0/11（T01c 后口径）；外部安全评审 CONDITIONAL，无 blocker | F2/F3/F4 部署 gate；T06b 排 T02 后（R-034） |
| W1-T01c | done（PR #49 已合并） | df7c665（squash） | 54 行；83 passed/96.77%；audit 17/0/11 exit 0；C-01 NI 81；外部安全评审无 blocker | F1/F10 → T01d（R-034） |
| W1-T01d | done（PR #51 已合并） | ed8fb76（squash；分支 251234c） | 93 行；94 passed/96.96%；audit 17/0/11、C-01 NI 81；security APPROVE 无 blocker/major（2 nit） | 新路由注入 DB session 必须 `scope="function"`（评审提示）；phase2 v1.9 与 T02 任务包增补待 architect |
| W1-T02 | done（PR #56 已合并） | 4a73176（squash；分支 9af0659） | 299 行；107 passed/96.51%；audit 17/0/11；C-01 NI 81→80（实现已登记路由）；security APPROVE 无 blocker/major | 共享限流器全局 fail-closed 归 T06b；空哈希 401 先于限流为契约内；80% 停点未触发（过程偏差） |
| W1-T06b | done（PR #59 已合并） | c08882f（squash；分支 cec07e0） | 284 行；116 passed/97.17%；audit 17/0/11、C-01 NI 80；security APPROVE 无 blocker/major（2 minor） | **T06 仍 CONDITIONAL（F4 未关闭）**；F4 关闭前不得部署；X-Real-IP 轮换内存增长/Semaphore 单循环假设已登记；240 停点后经主 Agent 放行 |
| W1-T09 | done（PR #62 已合并） | d55f77b（squash；分支 459b274） | 179 行；122 passed/97.14%；audit 17/0/11；security APPROVE 无 blocker/major（2 minor） | 144 停点未停、首版 195 后压缩（过程偏差）；getpass/stdin 分支缺测；根目录 `-m` 需 `backend/src` 在 path；F4 未闭 |
| W1-A01/A02 | done（PR #64 已合并） | 0915435（squash；分支 203b305） | 133 行；62 self-test 用例 exit 0；dev 17/0/11；C-18 58 GRANT/25×5、C-19 41↔41；pytest 122/97.14%；code-reviewer 两轮 APPROVE | 2 minor（`#` 注释未剔除、file:line 拼接行号）留下一 audit 任务；audit-maintainer 一次性映射（R-037） |
| W1-OPS-W1-01 | done（PR #67 已合并） | 9e87645（squash；分支 bb080c0） | 313 行；smoke exit 0（roles/migrate 0、/healthz 200、直连 8000 拒绝、401×5→429、api ip≠unknown、web 无 ticket）；audit 17/0/11；code/security 两轮复审 APPROVE | **F4 条件关闭**（仅本 compose 拓扑；api 端口/代理变更需重测）；T06 仍 CONDITIONAL；残余 error_log crit、digest 未钉、w3 worker 接线 |
| W1 收尾 | done（R-039） | tag `w1-complete` | 最终门禁：pytest 122 passed/97.14%；audit self-test 62 用例 exit 0；dev 17/0/11；git diff --check 0 | 冻结规则与残余见 R-039/HANDOFF；T06 CONDITIONAL、auth 不部署、未进 W2 |
| 会话收尾 | done（R-040） | docs/session-closeout（删除 `6a5e9eb`） | dev 17/0/11；pytest 122/97.14%；self-test 62 用例 exit 0；diff-check 0 | W3-SEC-PRE 草案待批准；删除根目录过期 Demo 架构/API 草案；分支清理清单见收尾汇报；未进 W2 |
| W1-T02b | 完成（R-043） | `fb6061c`（#77） | 124 passed / 97.08%；审计 17/0/11 | `w1-hotfix.1`；#76 记录例外；`w1-complete` 保留；W2 未启动 |
| W1 底座 | T04a/T04c/A03a/T00a/OPS-W1-02/A03b/T01 已合并；T04b 推迟 W2 | - | T01a 615/49；T01b 615/67；A03b 256；audit 17/0/11 | **ConfigService 无热加载，W1 配置变更需重启**；T06 前 auth 不生产；C-18 仅无多授权 |
| 流程-3 | done（2026-12-05 用户回报通过） | - | - | 无 |
| R-002 复核 | done（用户复核通过） | - | - | CI Actions SHA 出处已确认；R-007 负向验证已完成（见 T-005） |
| W2-docs | 草案待批准 | 见本 PR 提交 | docs-only；本地未执行审计 | R-044/P0 待裁决；T04b Preflight 未启动 |

> 教训（2026-12-07）：CI/工作流变更必须用 PR 路径验证，不能以 main 推送或本地脚本结果代替；import-boundary 缺 fetch-depth 仅在 PR 暴露（PR #3 修复，commit 6b0fe1e）。

> 教训（2026-12-07）：builder 须在 Preflight 给出 diff 估算，做到 80% 时自检；超 600 行必须停下拆分，不得做完再拆（T07 实测 886 行，返工为 T07a/T07b）。

> 试点 T07 四项检查（2026-12-07）：Preflight 1 次/422s；会商 3 次/累计 16m51s；reviewer major 3→0；审计 13→14 PASS / 15→14 NI；C-18 PASS 58 条。

> 波次成本（W1 至今，按角色分开）：**子代理**（deepseek-flash[1m]）实测：T05+T07 1,505,527 / 668 / 78.6 min；username architect 304,268 / 92 / 11.3 min；T04 Preflight 99,717 / 41 / 2.9 min；T04 首次 Execute 185,427 / 94 / 12.8 min；T04a Execute 213,386 / 19 / 3.1 min；T04a reviewer 129,518 / 47 / 4.2 min；T04c Execute 82,436 / 67 / 4.2 min；T04c reviewer 85,218 / 24 / 2.7 min；A03 full 141,045 / 60 / 7.4 min；A03a Stage A 185,668 / 27 / 3.2 min；A03a Stage B 209,130 / 50 / 5.4 min；A03a reviewer 133,631 / 24 / 5.1 min。合计约 **3,274,971 tokens**。**主 Agent**（deepseek-flash[1m]）按子代理 25–30% 估算约 0.82–0.98M；总计约 **4.09–4.26M** tokens。

> 许可证复核（2026-12-08）：PyJWT 2.15.1、argon2-cffi 25.1.0、argon2-cffi-bindings 26.2.0 的 License-Expression 均为 MIT（.venv dist-info）。

> T04 Preflight 读取清单（2026-12-08，约 2,250 行）：任务包 292；phase2 495（§2.2/§2.6/§3.8/§5.4/§5.13/§2.3.2 等）；governance 336；决策日志 ≈20；仓储/模型/session/main_api/0002/conftest/T05 测试 ≈1,007；grep 片段 ≈90。用量 99,717 tokens / 41 tools / 175.2s。

> T04 实际用量（2026-12-08）：Preflight 99,717 tokens / 41 tools / 175.2s；首次 Execute（577 行，BLOCKED 后拆分）185,427 / 94 / 770.6s；T04a Execute 213,386 / 19 / 188.1s；reviewer 129,518 / 47 / 254.3s；合计 628,048 / 201 / 1,388.2s（不含主 Agent 与 T04b）。T04a Execute 的 213k 主因是同一 builder 会话累积上下文（含废弃 577 行实现），本轮未 checkout 大文件；今后废弃分支只取片段、新任务用新会话。GAP-01 为 lifespan 注入测试，按 R-026 转入 T04c。

> W1 剩余估算（R-028，子代理 tokens，含 Preflight/Execute/reviewer，不含主 Agent）：A03a 已完成；T01 500–650k；T06 250–300k；T02 280–350k；T09 150–200k；A01/A02 200–300k；OPS-W1-01 100–150k；合计约 **1.48–1.95M**；主 Agent（deepseek-flash[1m]，按 25–30%）约 0.37–0.59M；剩余总计约 **1.85–2.54M**。A03b 50–80k、T04b 推迟，均不计入 W1；T01 起新增 username 夹具一律数字字符串。

> A03a 实际成本（R-028）：A03 full 141,045 + Stage A 185,668 + Stage B 209,130 + reviewer 133,631 = **669,474 tokens**；去除 full 后增量 **528,429**，高于 120–160k 估算，原因是同一审计代理线程恢复时重复携带上下文。按已用 4.09–4.26M + 剩余 1.85–2.54M，W1 总计预测约 **5.94–6.80M** tokens。

> 模型确认（2026-12-08）：主 Agent 当前 deepseek-flash[1m]；builder 与普通 code-reviewer 均 deepseek-flash[1m]（frontmatter 无 `model:`，继承 `CLAUDE_CODE_SUBAGENT_MODEL`）；security-code-reviewer 已在 main（`model: opus` → deepseek-v4-pro[1m]），但当前会话未加载，新会话必须先核对。

> T04c 实际用量（R-026，机械任务合并 Preflight/Execute）：Execute 82,436 tokens / 67 tools / 252.5s；reviewer 85,218 / 24 / 163.3s；合计 **167,654 / 91 / 415.8s**。对照 T04a 分开模式（99,717 + 213,386 + 129,518 = 442,621 / 112 / 607.7s）：tokens −62.1%、tools −18.8%、时间 −31.6%；任务复杂度不同，仅作流程参考。

> 每 diff 行 tokens（R-027）：T04a 442,621 / 290 = **1,526 tokens/行**；T04c 167,654 / 95 = **1,765 tokens/行**。机械合并仅限小、机械、无 P0/P1 任务，不得据 62% 外推到其他任务。

> T04b 前已知残余（R-027）：`_connect` 在 `asyncpg.connect` 成功后 `set_type_codec` 失败时连接对象未关闭；异常文本仅含 `schema.typename`/内部提示，不含 DSN、密码或配置值；W1 可达但仅资源泄漏，不新增 T04d；T04b 必修 GAP-T04c-02。

> 教训（2026-12-08）：T07 886/600、T04 577/350、A03 429/350，三次均在完成后才发现超预算；R-028 改为分阶段调用：每阶段定义行数上限，主 Agent 每阶段后 `git diff --stat` 校验，子代理不得跨阶段。所有任务包须附按文件行数估算。

> 过程控制（R-028）：A03a 阶段 A ≤220（80%=176）、阶段 B ≤130（80%=104），总计硬上限 350、目标 ≤335；A03a 从 `audit/r027-route-parser-full`（bf7b250）取 hunk 拆出，拆完重跑自测。A03 full 用量 141,045 tokens / 60 tools / 442.9s。

## docs 待修清单（攒批，下一次 docs PR）
- [ ] C-02 语义：现有 C-02 是“前端调用 vs §3.3 文档路径”，与代码路由无关；不在 A03 修改，另立裁决
- [ ] A03b：跨模块 import（C-26）与 WS 路由检测，必须在第二个 router、第一个 agents 代码或第一个 WS 路由合并之前完成（最早者）；R-030 仅豁免 T01 本次 auth router 挂载，T01 新增 import 方向由 security-code-reviewer 人工核对
- [ ] A03a：C-24 重接线必须在 T01 合并前完成；若阶段 A 超 220，C-24 优先，C-01 次要夹具移 A03b
- [ ] T04b 必修 GAP-T04c-02：`_connect` 在 `set_type_codec` 失败时关闭连接并抛出，补负向测试，修正 `start()` docstring 过宽表述
- [ ] T04b 推迟 W2：必须排在 W2 admin PUT / `system.config_updated` 发射任务之前；W1 内配置变更需重启，不得宣称 ConfigService 完成
- [ ] phase2 下一升版批次：R-024 Q1/Q2/Q4/Q5/Q6 契约语义（ConfigService 接口/失败语义/CONFIG_SPEC/LISTEN）
- [ ] 任务包 L28/L108：T01/T04 顺序与 depends_on 陈旧（按 R-023⑧/R-024 Q3）
- [ ] 41 键类型与取值范围表（供 W2 PUT 与 INVALID_CONFIG_VALUE）
- [ ] 存量字母 username 夹具迁移（T01/T09 时按数字字符串替换，不阻塞 T04）
- [ ] `docs/tasks/W1-task-package.md` 头部“未进入 Preflight”过时
- [ ] phase2 模块图 `common/db` 与现状 `cyberlab/db`（models/session）并存说明
- [ ] `.env.example` 指向 `postgres`，测试需 `cyberlab_test` 的说明
- [ ] R-015 前端测试栈 phase2 §1.3 增补
- [ ] T05 范围（EventsRepository 移 T03、仅 users/system_config）写入任务包
- [ ] A04：`#` 注释未剔除、file:line 拼接行号（A01/A02 复审残留）
- [ ] T09 minor：TTY getpass / 非 TTY stdin 带值 / 异常路径无密码输出测试
- [ ] OPS 后续：镜像 digest 钉死、w3 worker entrypoint/ROLE、api uvicorn access log 查询参数、Host 透传收紧

> **W0/W1 冻结（R-039，2026-12-09）**：只允许追加式变更（新增迁移/事件类型/路由/测试/配置键）；不得删除或重写已有契约、表、路由、测试语义。修改已有语义须停止上报、升版 phase2 并经用户裁决。

## W4 后 backlog（R-039，暂不实现）
- [ ] 管理员“所有学员行动轨迹/攻击路线/真实攻击溯源”：不写 phase2、不加接口/事件字段/前端；将来实现只追加，不删减 W0/W1。

- W2 Classes PR3 3995d63 待合并，审计 18/0/10，后端 174、契约 12 通过。CSV 预检完成，R-044 与 v1.19 待合并。

- W2 CSV #106 31ce081 合并，审计18/0/10，后端193、契约12通过。R-044 恢复 T03 B1/B2，纳入两项恢复与 E01/E02。

- W2 #109 对齐 09314d4，审计20/0/8，后端201、契约12通过。U1 ef10112，US-017 恢复与审计见 R-044。

- U2 #112 76ed253 依赖 #110/#111。U3 codex/users-patch 92c3208 待复测 PATCH、归档恢复并发及复审。U4 未开始。

- W2 U3 d5899e6、U4 a770b2c 已复审，组合树 88dd04f dev 20/0/8，契约12通过。#109–114 待分批合并，见 HANDOFF。

- W2 #109–111 已合入 1cb3ee7，#112–114 Ready 297a370/20b310e/2ca75bc，CI 审计20/0/8，前端未执行。R-044 权重契约 v1.21。

- W2 664a188 #117 已合，审计20/0/8。R-044 调整PR与依赖，补配置约束、E01/E02及Antigravity交接。写入暂停，预检21ee8fe。

- W2 #118–120 已合入24581f4，R-044 配置解禁，v1.22 审计20/0/8。0004 须保留0003权限回归，独立版本验收已授权。

- W2 #124、#125 CI 8/8待手合。组合 fcf1a31 后端399、契约15、审计20/0/8，API 596a83a 待前置合入再开PR。
- W2 55ad4d2 已含#124、#125。#127 98c0e6d 对齐，审计20/0/8，联合399+15通过。待手合后核对main。
- W2 完成 3eb3458，w2-complete。main CI成功，399+15，92.12%，审计20/0/8。W3未启动，R-040草案待裁决，见HANDOFF顶部。
- W2 #128 接续方式更新，后续由 Codex 负责，取消外部迁移。验收基线 3eb3458 不变，W3 未启动。
- W3-PLAN 启动，基线 bb2a104，dev 审计 20/0/8。见 W3-plan，P:939 修订前暂停会话写入，R-040 范围与运行时待裁决。未部署。
- W3 A1 c5cc6a7、A2 68657de 内部查询与准入，隔离库6+7通过，审计20/0/8。R-046已批，D1–D4见独立决策PR #133，公开入口待契约。
- W3 R-047 用户手合 #133 904d339。v1.23 契约 dev 20/0/8，合入后 B1/B2 读取先行，D3/D4 受保护验收待 #136。未开放新接口。
- W3 B1/B2 a881b31、B3 6b11d69、R-048 审计 4ee2816，dev 20/0/8。B4 等 #138/139，0005 等 #140，均仅本地组合。
- W3 B4 7db7bc1、0005 5e74116，审计20/0/8，组合65+18通过。日志启动仅隔离联测，#143后同步物理基线，D5待#144。
- W3 R-049，77fffdc 已含 B4、0005、D5 裁决。S1 f47ff1f，dev 20/0/8。v1.24 和 S1 合入前 S2–S4 仅本地组合，不部署。
- W3 #148 a4213ab、#149 aab133c 已合。S3 #150 3ba101d，dev 20/0/8。R-050 列表待 v1.25 合入，未部署。
- W3 #150/151 已合 3bc3eb9。L1 eb176e8、S5 3f62e39，dev 20/0/8。日志读取提交待裁决，结束依赖评价，T08 待补路由。
- W3 #152–154 已合 4b00ca3，L1/S5 各自 CI 515/513 通过，dev 20/0/8。R-051/052 日志练习与治理精简，评价与回收待验。
- W3 #155 已合 cd981c4。D7a c328916，D7b c1f8877 仅本地，dev 20/0/8。R-053 启动 E1 只读评分，未开放结束入口。
- W3 E1 cd83f8f，worker 只读日志评分 10 通过，agents 行覆盖 99.15%，C-26 转通过，dev 21/0/7。未接队列或落分，D7b 待 #156。
- W3 #156/157 已合 7f14486。D7b #158 c2c0664，组合 34 通过，dev 21/0/7。R-054 按 E2a、E2b、E3 分阶段验收。
- W3 #158/159 已合 2b66c11，CI 各 8 项成功。R-054 自动评价仅写草稿，dev 21/0/7。
- W3 E2b #160 c31a3e9 已合 de960ce，后端 576 通过 2 警告，dev 21/0/7。
- W3 E3 2488928 对齐 de960ce。隔离组合 99 通过，dev 21/0/7。教师核实待接，未部署。
- W3 R-055 #162 已合 9153524，治理 v1.6.1。E3 #161 已合 0761682，后端 595 通过 2 警告，前端未跑。
- W3 R-056 评价详情契约 v1.28，dev 21/0/7。授权 GET 先行，初评须学生确认报告。
- W3 R-056 #163 已合 f2583ff，后端 600 通过 2 警告，契约库 18 通过，dev 21/0/7。R-057 接报告。
- W3 R-057 A #164 已合 0a5487c，后端 614 通过 2 警告，dev 21/0/7。B、C 隔离组合 44、37 通过。
- W3 R-058 3724dd6 本地 43 通过，慢请求占锁已修复复审，dev 21/0/7。R-059 分读取和初评两包。
- W3 R-057–059 #164–169 已合 29bb683。学生确认、教师补分及终评初次确认，后端695通过2警告、契约库18通过，dev 21/0/7。前端未跑，未部署。
- W3 日志组合 #170 已合 b20f395。R-054–059 并发、重入及新旧权重 88/86 验证，后端696通过2警告，契约库18通过，dev 21/0/7。未部署。
- W3 R-060 #171 已合 a615413，dev 21/0/7。学生环境保持关闭，HTTP 首次成功可信通道待固化。R-061 仅离线夹具。
- W3 R-061 #172 已合 e28b35c，离线夹具13通过，PR后端709通过2警告，dev 21/0/7。实际隔离、回收及容量未验，学生入口关闭。
- W3 R-062 #173 已合 28299d1，首访与沙箱恢复契约。离线19通过，PR后端715通过2警告、契约库18通过，dev 21/0/7。待持久化与权限设计，入口关闭。
- W3 R-063 #174 已合 d463e7a，分代恢复与交接契约。离线27通过，PR后端723通过2警告、契约库18通过，dev 21/0/7。激活、迁移及交接待验，入口关闭。
- W3 R-064 A #175 已合 11a2800。激活与切换离线36通过，PR后端732通过2警告、契约库18通过，dev 21/0/7。运行未验。B接交接与重建。
- W3 R-064 B/R-065 #176 已合 9a04809，离线48通过。main后端744通过2警告、契约库18通过，dev 21/0/7。真实权限、隔离和回收未验，入口关闭。
- W3 R-066 设计 #177 已合 9da1eee，模型与隔离验证身份仅设计。离线48通过、PR后端744通过2警告、契约库18通过，dev 21/0/7。尚未授权实施。
- R-117–120 W4 本地查询与投影完成。初次实库全量失败，后续修复重载测试并改用结构化取证。
- R-121–122 W4 组合验收 1250 过，覆盖 92.21%，契约 18 过，两警。首批仅交读取层，路由和目标 CI 另验。
