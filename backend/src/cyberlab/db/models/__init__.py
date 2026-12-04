"""25 张表的 SQLAlchemy 2.0 模型（与 phase2 §2.2 DDL 一一对应）。

Alembic 通过 ``from cyberlab.db.models import Base`` 获取完整元数据；
每张表一个模块，导入顺序不影响外键解析。
"""
from __future__ import annotations

from .agent_tasks import AgentTask
from .assignments import Assignment
from .base import Base
from .class_members import ClassMember
from .classes import Class
from .code_artifacts import CodeArtifact
from .evaluation_revisions import EvaluationRevision
from .evaluations import Evaluation
from .events import Event
from .learning_signals import LearningSignal
from .llm_calls import LlmCall
from .messages import Message
from .policy_events import PolicyEvent
from .reports import Report
from .sandbox_sessions import SandboxSession
from .scenarios import Scenario
from .session_contexts import SessionContext
from .sessions import Session
from .sim_runs import SimRun
from .sim_steps import SimStep
from .skill_mastery import SkillMastery
from .skills import Skill
from .system_config import SystemConfig
from .terminal_tickets import TerminalTicket
from .users import User
from .weight_configs import WeightConfig

__all__ = [
    "Base",
    "AgentTask",
    "Assignment",
    "Class",
    "ClassMember",
    "CodeArtifact",
    "Evaluation",
    "EvaluationRevision",
    "Event",
    "LearningSignal",
    "LlmCall",
    "Message",
    "PolicyEvent",
    "Report",
    "SandboxSession",
    "Scenario",
    "Session",
    "SessionContext",
    "SimRun",
    "SimStep",
    "Skill",
    "SkillMastery",
    "SystemConfig",
    "TerminalTicket",
    "User",
    "WeightConfig",
]
