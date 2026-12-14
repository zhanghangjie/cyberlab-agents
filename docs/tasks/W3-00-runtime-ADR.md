# W3-00 运行时决策记录

2026-12-14 · R-046 · 暂缓学生环境选型。保留现有隔离测试环境，不部署学生工作负载。

## 当前可交付的业务

brief §3.3:76 的蓝队日志分析使用静态数据，无需启动学生容器。按 phase2 v1.22.1 §4 直接进入 active，不能因运行时未选阻断这条路径。先验证班级、作业、准入和配额。不得以该路径替代沙箱验收。

## 选项和限制

| 方案 | 隔离与适配 | 需要付出的成本及验证 |
|---|---|---|
| [Docker 默认运行时](https://docs.docker.com/engine/security/) | 现有 runc 容器共享宿主内核。现有能力收缩与资源控制继续保留 | 可作受控测试对照。共享内核残余风险未接受，不作为学生环境回退选项 |
| [gVisor](https://gvisor.dev/docs/architecture_guide/intro/) | 以应用内核实现系统接口，减少应用直接接触宿主内核的范围 | 按[兼容性说明](https://gvisor.dev/docs/user_guide/compatibility/)核验批准镜像依赖的系统调用、文件和网络行为。评估 I/O、启动时延和补丁维护 |
| [Kata Containers](https://katacontainers.io/) | 用轻量虚拟机隔离工作负载，需验证目标主机虚拟化及运行时集成 | 核对虚拟化可用性、镜像、来宾内核更新和监控，实测冷启动与单实例内存 |

开发机 Docker 服务端只读盘点为 linux/x86_64，默认 runc，注册 runc、io.containerd.runc.v2、nvidia。未见 runsc 或 Kata。未安装候选运行时，未测性能，不能据此判断目标机支持度。

## 重新评估条件

1. 记录目标机 CPU、内存、虚拟化、内核、运行时版本及批准镜像摘要。使用相同隔离夹具，先验镜像引导后实际身份、只读、权限限制、双栈隔离、受控入口和审计脱敏。任一越权、降级或回收残留均阻止采用。
2. 比较相同负载下的冷启动 P95、常驻和峰值内存、CPU、失败与回收时间，区分请求数、实际准入和按策略拒绝。50 个请求不等于准许 50 个实例。默认主机配额 20 仍生效。
3. 只在通过隔离、兼容、恢复和运维验证的方案间比较成本。候选失败保持关闭。生产选型及风险接受另行记录，变更拓扑重验 F4，独立审查后再评估部署。

## #170 后只读复核（R-060，2026-12-14）

开发机 Docker Engine 29.8.2，Linux x86_64，内核 6.18.54.1-microsoft-standard-WSL2，服务端报告 20 个逻辑 CPU、7,987,945,472 字节内存。默认 runc，注册项仍为 runc、io.containerd.runc.v2、nvidia。此记录仅描述当前 Docker 服务端，不能推断目标主机的虚拟化条件或容量。

按 [Docker 安全说明](https://docs.docker.com/engine/security/)、[gVisor 架构](https://gvisor.dev/docs/architecture_guide/intro/) 和 [Kata 项目说明](https://katacontainers.io/) 复核候选差异。应用内核和独立虚拟机的隔离机制不同，候选仍需在获准环境分别验证。未安装运行时、启动学生负载、变更网络或执行压力测试。

后续依据 [验收决策包](W3-runtime-acceptance-decision.md) 确认目标和批准范围。保留本 ADR 的暂缓决定。
