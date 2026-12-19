# W4 历史事件查询与教学证据

依据 R-117 至 R-122、phase2 v1.67 §2.5、§3.3.19、§3.4、§3.7–8、§5.8。关联 US-009、US-012、US-017、C-11。以下是针对 35e14bb2 的交付范围，所有测试结果均标明所测阶段。
## 事件清单
学、师、管分别指学生、教师、管理员。按 §3.8 共登记 54 类，前 28 类为本次重点，余下 26 类仅登记。默认等级和消费用途不授予权限，生产者列表示契约职责。

|事件|生产方|等级|消费方或用途|证据与限制|
|---|---|---|---|---|
|session.started|API|学|工作台、教师|日志组合，§4.7|
|session.activated|API/SM|学|师生状态|Web 与 running 配对，日志不产生|
|session.completing|API|学|师生状态|§3.3.9，先于 task.queued|
|session.completed|评价 worker|学|评价卡|§3.3.9，与评价同事务|
|session.aborted|API/恢复 worker|学|中止提示|§5.8.1，实机待验|
|session.failed|会话状态变更方|学|重试提示|发射方及实证待核|
|sandbox.provisioning|SM|学|工作台|仅契约和离线判据|
|sandbox.ready|SM|学|受控入口|真实就绪未证|
|sandbox.running|SM/激活路径|学|状态展示|同代配对写入待 G2|
|sandbox.renewed|SM|学|心跳展示|续租结果只读核验|
|sandbox.stopping|SM|师|教师、管理|首停只读核验|
|sandbox.destroyed|SM|学|工作台、对账|资源释放未实证|
|sandbox.failed|SM|学|重试提示|实机故障待验|
|sandbox.orphaned|SM|管|管理员|仅固定错误描述，隔离计额|
|sandbox.reaped|SM|师|回收核查|独立终态未证|
|log.submitted|API|学|工作台、评价证据|§3.3.8，仅提交元数据|
|evaluation.auto_draft|评价 worker|学|评价卡|§3.3.9，与缺证分支互斥|
|evaluation.missing_evidence|评价 worker|师|教师复核|缺证不造成绩|
|evaluation.teacher_reviewed|API|学|评价卡|§3.3.13，初评 v2|
|evaluation.confirmed|API|学|评价卡、报告、画像|同事务跟随初评|
|report.draft|报告 worker|学|报告页|草稿 v1，§3.3.11|
|report.student_confirmed|API|师|教师待评、服务端核验|本人确认不使该事件对学生可见|
|system.config_revision|API|管|配置历史|§3.8.5，严格校验旧值|
|system.config_updated|API|管|配置服务|T04b 只消费更新|
|class.admin_mutation|API|管|班级审计|§3.8.2，CSV 按批|
|user.admin_mutation|API|管|用户审计|§3.8.3，仅字段名|
|weight.admin_mutation|API|管|权重审计|§3.8.4，教师不发此事件|
|assignment.mutation|API|管|作业审计|§3.8.6，不含字段值|
|task.queued、task.running、task.succeeded、task.failed、task.cancelled|Dispatcher/API|管|任务运维|§3.8，教学组合仅覆盖部分路径|
|message.created、hint.granted|伴学/API|学|对话页|消息事件不含正文|
|policy.blocked|策略层|学|脱敏提示|不含规则和输入|
|policy.masked|策略层|师|教师复核|禁止向学生展示|
|flag.captured|平台校验方|学|工作台、评价|无答案及摘要|
|sim.stepped、sim.finished|推演方|学|推演板|学生版裁剪|
|artifact.created、artifact.checked、artifact.rejected、artifact.executed、artifact.exec_failed|编码流程|学|代码页、报告|仅契约登记|
|evaluation.retry_requested|API|师|复核|人工重试未开放|
|report.returned、report.teacher_reviewed、report.archived|API/报告流程|学|报告页|初评不触发这些事件|
|profile.updated|画像流程|学|画像页|仅契约登记|
|terminal.open、terminal.close|终端入口|师|审计|仅开关，禁止记录命令|
|blackboard.updated|智能体/API|管|运维|不因用途扩大权限|
|system.reconciled|对账流程|管|运维|计数待独立核查|

## 分批交付与验收
- 第一批先交文档（phase2 25、本包 ≤65、裁决 ≤9、进度 ≤3），再交 EventView 18、共用校验 17、仓储 134、单测 126，增删至多 397。第二批路由 59、单测 50、集成测试 146，增删 255。逐文件检查，250 复核，400 停，500 上限。
- §2.5、§3.8 对应 events/store.py 的 validate_event。保留原事务、复制与追加路径，投影与写方共用校验。§3.4 对应 api/schemas/events.py 的 EventView，保留标识、序号、类型、聚合、会话、操作者、可见性、载荷与时间。
- §3.3.19 第 2–10 项对应 common/db/repositories/event_read.py。按实际会话及可见范围过滤并投影。test_event_history.py 首批五项核 SQL 交集、固定信封、脱敏、确认及数值精度。首批不接通 GET /events。
- 第二批 api/v1/events.py 接入 GET /events。第 1–7 项要求每页在同一只读快照复核权限，参数与游标不得扩大范围，坏载荷整页拒绝。补三项单测核匿名拒绝、OpenAPI 与边界。既有 SSE 不改。
- test_event_history_pg.py 的六项覆盖跨班与换任续页、空会话白名单、孤立错误脱敏、两组确认异常和教师初评链。任一拒绝或清理证据缺失均不得放行。回退先撤路由和对应测试，再撤读取层和对应测试，复核契约并保留裁决。
- R-121 组合树本地证据来自 Python 3.12.10 及两个隔离 PG16.16。后端 1250/1250、契约 18/18，均 exit 0。W4 六项和矩阵九项已含在内。行覆盖整体 92.21%、agents 99.18%、domain 90.88%。security 包缺席，未测分支覆盖。
- JWT 键长警告两条，未逐条定位。局部证据不替代目标提交的完整 CI。无新增采集、权限、依赖或部署。完整轨迹、真实写方、切权、靶场运行、权限与故障恢复验收均不由本批关闭。
- R-121 使用主控加载的本地取证插件。后端 `python -m pytest backend/tests -q -p evidence -x --color=no --tb=no -p no:cacheprovider`，collected=1250、complete=1250、problems=[]。
- 全新集群执行 `python -m pytest tests/contract -q -p evidence -x --color=no --tb=no -p no:cacheprovider`，collected=18、complete=18、problems=[]。两套分别核销。插件不随业务交付，正式 CI 使用主线命令。
- R-122 候选各按 `python -B -m unittest discover -s backend/tests/unit -p test_event_history.py` 离线核验。第一批 5 项、第二批组合 8 项，均 OK，不累加。
- 按主线脚本执行 dev 审计，预期各 22/0/6，C-23 空端点扣除后 21/0/7。第一批 C-01 缺 38 项、C-24 登记 4 条，第二批分别为 37 和 5。C-25 无命中仍未实现，C-26 只证导入边界。
- W4-CI-01 阻塞正式集成。主线缺前端，旧例外不可复用。前端适用性须单独批准，保留实际作业和缺席警告，不计通过。
- W4-CI-02 阻塞合并。各批须按实际父树核对完整差分、审查及最新提交门禁。首批没有路由，不能套用组合结果替代首批数据库验证。
