# W4 · 历史查询与实时流联合验收
R-135、R-136，US-009、012、017、C-11。依据 phase2 v1.68 §2.5、§3.3.19、§3.7。承接[离线续读样例](W4-event-continuity.md)。按独立合成身份和可销毁的 PostgreSQL 夹具验收服务端部分。
- test_history_stream_handoff.py 核新增提交、无头水位对照、回滚空洞、通知和两侧可见边界。
- test_history_stream_authority.py 核权限变更、同范围续页及跨范围拒绝。
- test_history_stream_limits.py 核读取边界、异常输入和极端序号。
- 禁用业务数据库、外部系统及真实学生数据。收集、脱离数据库的样例或跳过不计联合验收。各批次实际命令和回执见对应 PR。
- 无浏览器、真实客户端、自动重连副作用、真实写方、部署或生产放行结论。
