"""US-018 complete quota representation, phase2 §3.5."""
from cyberlab.domain.auth.models import ContractModel


class QuotaConfig(ContractModel):
    max_range_per_student: int
    max_code_exec_per_student: int
    max_host_sandboxes: int
    max_active_sessions_per_student: int
    cpu_cores: float
    memory_mb: int
    pids_limit: int
    lease_ttl_seconds: int
    lease_max_seconds: int
    start_timeout_seconds: int
    heartbeat_grace_seconds: int
