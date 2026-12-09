# HANDOFF — W1 收尾（2026-12-09）

## 1. 元信息
- 日期：2026-12-09｜会话：W1 收尾｜执行者：Claude Code｜模型：deepseek-flash[1m]
- 基线：brief v0.3｜phase2 v1.10｜governance v1.4｜CLAUDE.md 68 行
- W1 tag：`w1-complete`（tag 指向 docs 收尾 PR 合并后的 main）
- 最终门禁：`pytest backend/tests -q` 122 passed / 97.14%；`contract_audit.py --self-test` 62 用例 exit 0；`--mode dev` 17 PASS / 0 FAIL / 11 NI（C-01 NI 80）；`git diff --check` exit 0
- 临时 PG16（127.0.0.1，库 `cyberlab_test`）用于集成/契约测试；测试后容器可删

## 2. 阅读顺序
1. CLAUDE.md → 2. 本 HANDOFF → 3. PROGRESS 最近一节 → 4. 决策日志 R-034～R-039 → 5. 按任务检索 phase2/任务包；不通读 phase2。

## 3. 当前位置
- W1 已完成，**未进入 W2**。T06 仍 **CONDITIONAL**；auth **不得部署**；F4 **仅条件关闭**（仅当前 compose 拓扑）。
- W1 交付：0003_grants、repositories（users/system_config）、auth login/me/change-password（含限流与 pwd 指纹）、ConfigService 读、登录限流加固、bootstrap 管理员 CLI、审计 A01/A02、部署镜像/Nginx/F4 冒烟。

## 4. 已完成任务（W1，PR 已合并）
| 任务 | PR | 备注 |
|---|---|---|
| T01a/T01b/T01/T01c | #43/#45/#49 | login、/auth/me、统一错误信封 |
| T01d | #51 | F1 commit 时机 + F10 负向测试 |
| T06/T06b | #48/#59 | 滑动窗口；Argon2 线程池、per-IP 聚合/上限、IP 规范化 |
| T02 | #56 | change-password、pwd 指纹、改密限流、must_change e2e |
| T09 | #62 | `python -m cyberlab.tools.create_admin`（R-036） |
| A01/A02 | #64 | C-19 §5.13 键集、C-18 完整权限矩阵（R-037） |
| OPS-W1-01 + F4 | #67 | api/web 镜像、secrets DSN、roles 初始化、Nginx、冒烟 |
| docs/phase2 | #50/#53/#54/#55/#58/#61/#66 | R-034→R-039、phase2 v1.9/v1.10 |
| 更早 W1 | #16–#41 | T05/T04a/T04c/A03a/T00a/OPS-W1-02/A03b 等 |

## 5. 生效裁决摘要（W1 收尾后）
| R | 结论 |
|---|---|
| R-039 | **W0/W1 冻结**：只允许追加式变更；修改已有语义须上报→phase2 升版→用户裁决。W4 backlog：管理员行动轨迹/攻击路线/溯源，暂不实现。 |
| R-038 | OPS 整改范围、F4 条件关闭、T06 仍 CONDITIONAL |
| R-037 | A01/A02；audit-maintainer 一次性映射 |
| R-036 | T09 预算/实现细则 |
| R-035 | T06b 常量 60/64/4；T02 80% 偏差一次性例外 |
| R-034 | T01d、D2 pwd 指纹、D3 T06b、D4 改密限流、D5 延期清单 |
| R-033 | T06 代理契约：只信 X-Real-IP；Nginx 覆写 |
| R-030～R-032 | T00a/T01 拆分与 T01 裁决 |

## 6. 残余清单（R-039，未关闭）
- A04：C-18 `#` 注释未剔除；FAIL 明细 file:line 为拼接行号。
- T09：TTY getpass / 非 TTY stdin 带值 / 异常文本无密码输出缺测试。
- OPS：`error_log crit` 可观测性降低；镜像 digest 未钉；启用 w3 前 worker 必须补 entrypoint/ROLE；api uvicorn access log 查询参数待评估；Nginx `Host $host` 透传待 W3 收紧。
- 部署：F4 证据仅对当前 compose 拓扑有效；发布 api 端口/换代理/改网络须重测并重开 F4。
- T06 CONDITIONAL：NAT 互锁（聚合 60/min + 单 IP 用户名桶 5/min 共享出口）、限流器进程内单实例、F13 口径未改。转 PASS 需用户明确授权并注明上述限定。

## 7. 关键使用说明
- 管理员创建：`python -m cyberlab.tools.create_admin --username <纯数字>`；密码经 `CYBERLAB_BOOTSTRAP_ADMIN_PASSWORD` 或 TTY/stdin，禁 argv。仓库根需 `PYTHONPATH=backend/src`。
- 部署：`docker compose up -d` 默认仅 postgres/roles/migrate/api/web；w3 profile 才含 worker/sandbox_manager/range_proxy/llm_gateway（当前无实现，不得启用）。
- 测试：需 `CYBERLAB_DATABASE_URL=postgresql+asyncpg://.../cyberlab_test`（库名以 `_test` 结尾）。

## 8. 下一波建议
- W2 首个任务：**T04b ConfigService LISTEN/热加载**（R-026：必须先于 W2 admin PUT 与 `system.config_updated` 发射）。
- 其后：admin system-config GET/PUT、T03 events（若需要）、admin users、T09 残余补测、A04。
- 未收到“进入 W2”指令不得启动；冻结规则生效（R-039）。
