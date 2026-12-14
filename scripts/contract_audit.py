"""契约审计器 v2.1 —— 按 docs/development-governance.md §8 实现（28 项检查、三态、自测）。

v2.1（审查修复轮）：
- C-25 无 llm_gateway/security 代码时返回 NI（不再假 PASS）；扫描按路径排除 llm_gateway；补 httpx 直连形态。
- C-26 用 AST 完整检测 agent 互 import、非 sandbox_manager 引用 docker、非 llm_gateway 引用 provider SDK、api→worker 内部。
- TS/Pydantic 解析器兼容单行与多行声明（phase2 §3.4/§3.5 真实格式）；解析失败=FAIL 不再静默。
- 退出码优先级修正：P0 FAIL（或 release 下 P0 NI）→1，其次 P1→2（§8.4）。
- C-09/C-16/C-19/C-20/C-27 按登记规则补齐；C-02/C-04/C-08 补存在性分支，total 恒为 28。
- 自测断言 file:line/expected/actual、JSON 可解析、精确状态；新增 P0+P1 混合、C-25 无代码、C-19 迁移值不一致夹具。
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

SEVERITY_ORDER = {"P0": 0, "P1": 1, "P2": 2}

CHECKS: list[dict] = [
    {"id": "C-01", "name": "后端路由 vs §3.3 路由清单", "severity": "P0"},
    {"id": "C-02", "name": "前端 API 调用 vs 后端路由", "severity": "P0"},
    {"id": "C-03", "name": "路由表内部完整性（重复/参数/类型引用）", "severity": "P1"},
    {"id": "C-04", "name": "OpenAPI 产物 vs §3.3", "severity": "P0"},
    {"id": "C-05", "name": "特殊通道（/range 四方法、WS、SSE）", "severity": "P0"},
    {"id": "C-06", "name": "TS 声明 vs Pydantic 模型字段对照", "severity": "P1"},
    {"id": "C-07", "name": "后端代码 Pydantic 模型 vs §3.5", "severity": "P0"},
    {"id": "C-08", "name": "前端类型 vs §3.4/OpenAPI", "severity": "P1"},
    {"id": "C-09", "name": "枚举全集一致性（TS/Pydantic/DB CHECK）", "severity": "P1"},
    {"id": "C-10", "name": "复杂类型人工审查清单", "severity": "P1"},
    {"id": "C-11", "name": "M-01~M-08 锁定字段存在性", "severity": "P1"},
    {"id": "C-12", "name": "路由表错误码登记（含 HTTP 状态核对）", "severity": "P1"},
    {"id": "C-13", "name": "代码错误码登记", "severity": "P1"},
    {"id": "C-14", "name": "错误码唯一 HTTP 状态（含重复行）", "severity": "P1"},
    {"id": "C-15", "name": "错误响应统一信封", "severity": "P1"},
    {"id": "C-16", "name": "DDL vs Alembic 迁移 vs ORM", "severity": "P0"},
    {"id": "C-17", "name": "表计数一致性", "severity": "P2"},
    {"id": "C-18", "name": "DB 权限矩阵 vs GRANT", "severity": "P1"},
    {"id": "C-19", "name": "system_config 种子（文档 vs 迁移）", "severity": "P1"},
    {"id": "C-20", "name": "事件枚举 vs payload 双向覆盖", "severity": "P1"},
    {"id": "C-21", "name": "事件生产/消费合规", "severity": "P0"},
    {"id": "C-22", "name": "SSE/WS 帧契约", "severity": "P1"},
    {"id": "C-23", "name": "Sandbox Manager 内部 API", "severity": "P0"},
    {"id": "C-24", "name": "列表接口查询参数", "severity": "P2"},
    {"id": "C-25", "name": "安全红线扫描（flag/密钥/直连 provider）", "severity": "P0"},
    {"id": "C-26", "name": "智能体导入边界（AST）", "severity": "P0"},
    {"id": "C-27", "name": "依赖与许可证", "severity": "P1"},
    {"id": "C-28", "name": "DoR 检查表（P0/P1 分级）", "severity": "P2"},
]

MANUAL_LIST_REL = "tests/contract/manual_review_list.md"

REQUIRED_SEED_KEYS = [
    ("evaluation.web_weights", "0.40"), ("evaluation.engagement", "artifact_target"),
    ("evaluation.min_available_components", "2"), ("elo.k_factor", "32"),
    ("elo.hint_multiplier", "0.5"), ("scenario.default_difficulty_elo", "1500"),
    ("session.max_active_per_student", "2"), ("sandbox.start_timeout_seconds", "120"),
    ("sandbox.lease_ttl_seconds", "3600"), ("sandbox.heartbeat_grace_seconds", "180"),
    ("llm.token_budget_per_session", "10000"), ("terminal.ticket_ttl_seconds", "60"),
    ("range.cookie_ttl_seconds", "1800"), ("rate_limit.login_per_minute", "5"),
]

ALLOWED_DEPS = {
    "fastapi", "uvicorn", "websockets", "pydantic", "sqlalchemy", "asyncpg", "alembic",
    "docker", "httpx", "pyjwt", "argon2-cffi", "python-multipart",
    "pytest", "pytest-asyncio", "pytest-cov", "ruff", "mypy",
}
FORBIDDEN_DEPS = {"redis", "celery", "langchain", "langgraph"}

# R-002 全量 == 锁的传递依赖登记（2026-12-05 锁生成时快照；锁重新生成时随 audit/* PR 同步更新，
# 不得在业务 PR 中修改）。未登记且未批准的包 → C-27 P1 FAIL（迫使走依赖申请/audit 登记流程）。
TRANSITIVE_ALLOW = {
    "annotated-doc", "annotated-types", "anyio", "argon2-cffi-bindings", "certifi", "cffi",
    "charset-normalizer", "click", "h11", "httpcore", "idna", "mako", "markupsafe",
    "opentelemetry-api", "pycparser", "pydantic-core", "requests", "starlette",
    "typing-inspection", "typing-extensions", "urllib3",
    "pygments", "ast-serialize", "iniconfig", "librt", "mypy-extensions", "packaging",
    "pathspec", "pluggy",
    # D-01（2026-12-05 用户批准）：pytest-cov 的传递依赖
    "coverage",
    # DEP-001（2026-12-05 用户批准方案 A）：SQLAlchemy asyncio 必需的运行时传递依赖
    "greenlet",
}


def fences(text: str, lang: str) -> list[str]:
    return [m.group(1) for m in re.finditer(rf"```{lang}\n(.*?)```", text, re.S)]


def section(text: str, start: str, end: str | None = None) -> str:
    i = text.index(start)
    j = text.index(end, i) if end else len(text)
    return text[i:j]


# ---------------------------------------------------------------- 文档解析

class Docs:
    def __init__(self, root: Path):
        self.root = root
        self.phase2 = (root / "docs" / "phase2-architecture.md").read_text(encoding="utf-8")
        self.err_rows: list[tuple[str, str, int]] = []
        self.routes: list[dict] = []
        self.ts_decls: dict[str, dict] = {}
        self.py_models: dict[str, dict] = {}
        self.tables: dict[str, dict] = {}
        self.declared_tables: int | None = None
        self.events: set[str] = set()
        self.payload_rows: dict[str, dict] = {}
        self.seeds: dict[str, str] = {}
        self.seed_lines: dict[str, int] = {}
        self.section513: dict[str, int] = {}
        self.dor_text: str = ""
        self._parse()

    def _parse(self):
        t = self.phase2
        for m in re.finditer(r"^\|\s*(\d{3})\s*\|\s*`([A-Z][A-Z0-9_]{2,})`(?:\s*/\s*`([A-Z][A-Z0-9_]{2,})`)*\s*\|", t, re.M):
            codes = re.findall(r"`([A-Z][A-Z0-9_]{2,})`", m.group(0))
            line = t.count("\n", 0, m.start()) + 1
            for c in codes:
                self.err_rows.append((m.group(1), c, line))
        rsec = section(t, "### 3.3", "### 3.3.1")
        group = "?"
        for line in rsec.splitlines():
            gm = re.match(r"^#### (\w+)", line)
            if gm:
                group = gm.group(1)
                continue
            rm = re.match(r"^\|\s*([A-Z/]+)\s*\|\s*`([^`]+)`\s*\|\s*([^|]*)\|\s*([^|]*)\|\s*([^|]*)\|\s*([^|]*)\s*\|", line)
            if rm:
                _ENUM_WORDS = {"DESTROYED", "FAILED", "ORPHANED", "PROVISIONING", "RUNNING", "STOPPING",
                               "READY", "ACTIVE", "COMPLETED", "ABORTED", "TERMINAL", "NONE", "TRUE", "FALSE"}
                errors = [c for c in re.findall(r"[A-Z][A-Z0-9_]{2,}", rm.group(5))
                          if c not in ("GET", "POST", "PUT", "PATCH", "DELETE", "WS", "Last") and c not in _ENUM_WORDS]
                for method in re.split(r"/", rm.group(1)):
                    if method not in ("GET", "POST", "PUT", "PATCH", "DELETE", "WS"):
                        continue
                    self.routes.append({"group": group, "method": method, "path": rm.group(2),
                                        "auth": rm.group(3).strip(), "errors": errors,
                                        "err_cell": rm.group(5), "backref": rm.group(6).strip(), "line": -1})
        # TS：花括号配对解析（兼容单行/多行/嵌套，phase2 §3.4 真实格式为单行）
        ts_all = "\n".join(fences(t, "ts"))
        for m in re.finditer(r"export interface (\w+)\s*\{", ts_all):
            i, depth, j = m.end(), 1, m.end()
            while j < len(ts_all) and depth:
                if ts_all[j] == "{":
                    depth += 1
                elif ts_all[j] == "}":
                    depth -= 1
                j += 1
            body = ts_all[i:j - 1]
            body_protected = re.sub(r"\{[^{}]*\}", "__NESTED__", body)
            fields = [(fm.group(1), fm.group(3).strip(), fm.group(2) == "?")
                      for fm in re.finditer(r"([A-Za-z_]\w*)(\??):\s*([^;{}]+);", body_protected)]
            self.ts_decls[m.group(1)] = {"fields": fields, "line": -1}
        for m in re.finditer(r"export type (\w+)\s*=\s*([^;]+);", ts_all):
            self.ts_decls.setdefault(m.group(1), {"fields": [], "raw": m.group(2), "line": -1})
        # Pydantic：兼容 class 行内字段与多行字段
        py_sec = section(t, "### 3.5", "### 3.6")
        py_all = "\n".join(fences(py_sec, "python"))
        def _py_optional(dflt: str | None) -> bool:
            if dflt is None:
                return False
            if dflt.strip().startswith("Field("):
                return "default" in dflt or "default_factory" in dflt
            return "..." not in dflt
        # Retain the model base for inherited fields and recognize Generic[T] as a mixin.
        for m in re.finditer(
            r"class (\w+)\((\w+)(?:,\s*Generic\[\w+(?:\s*,\s*\w+)*\])?\):(.*?)(?=\nclass |\Z)",
            py_all, re.S,
        ):
            name, base, body = m.group(1), m.group(2), m.group(3)
            fields = [(fm.group(1), fm.group(2).strip(), _py_optional(fm.group(3)))
                      for fm in re.finditer(r"(?:^|[\n;])\s*(\w+)\s*:\s*([^=#;\n]+?)\s*(?:=\s*([^;\n]+))?(?=;|$)", body, re.M)]
            self.py_models[name] = {"fields": fields, "base": base, "line": -1}
        for name, m in list(self.py_models.items()):
            seen: set[str] = set()
            base = m["base"]
            while base in self.py_models and base not in seen:
                seen.add(base)
                bfields = {f[0]: f for f in self.py_models[base]["fields"]}
                merged = {f[0]: f for f in m["fields"]}
                for k, v in bfields.items():
                    merged.setdefault(k, v)
                m["fields"] = list(merged.values())
                base = self.py_models[base]["base"]
        sql = "\n".join(fences(t, "sql"))
        for m in re.finditer(r"CREATE TABLE (\w+) \((.*?)\n\);", sql, re.S):
            name, body = m.group(1), m.group(2)
            cols = set(re.findall(r"(?:^|,\s*|\n\s{4})(\w+)\s+[A-Z][A-Z0-9() ]*", body))
            cols -= {"PRIMARY", "FOREIGN", "UNIQUE", "CONSTRAINT", "CHECK"}
            coldefs = re.findall(r"(?:^|,\s*|\n\s{4})(\w+)\s+([A-Z][A-Z0-9() ]*?)\s*(NOT NULL)?(?=\s*,|\s*$)", body, re.M)
            checks = re.findall(r"CONSTRAINT (\w+) CHECK", body)
            indexes = re.findall(r"CREATE (?:UNIQUE )?INDEX (\w+) ON \w+", body)
            fks = set(re.findall(r"REFERENCES (\w+)", body))
            self.tables[name] = {"cols": cols, "coldefs": {c: (ty, bool(nn)) for c, ty, nn in coldefs},
                                 "checks": checks, "indexes": indexes, "fks": fks, "line": -1}
        dm = re.search(r"共 \*\*(\d+) 张表\*\*", t)
        self.declared_tables = int(dm.group(1)) if dm else None
        ev_sec = section(t, "### 3.8", "### 3.9")
        union = "\n".join(fences(ev_sec, "ts"))
        self.events = set(re.findall(r"'([a-z][a-z0-9_.]*)'", union))
        for line in ev_sec.splitlines():
            pm = re.match(r"^\|\s*`([a-z][a-z0-9_.]*)`\s*\|", line)
            if pm:
                self.payload_rows[pm.group(1)] = {"line": -1}
        seed_sec = section(t, "#### 2.3.2", "#### 2.3.3")
        seed_sql = "\n".join(fences(seed_sec, "sql"))
        seed_off = t.index("#### 2.3.2")
        for m in re.finditer(r"INSERT INTO system_config \(config_key, config_json\) VALUES \('([a-z][a-z0-9_.]*)',\s*'((?:[^'\\]|\\.)*)'::jsonb\)", seed_sql):
            self.seeds[m.group(1)] = m.group(2).replace('\\"', '"')
            self.seed_lines[m.group(1)] = t.count("\n", 0, t.find(f"'{m.group(1)}'", seed_off)) + 1
        # §5.13 配置键集（A01：与 §2.3.2 种子键集比对）
        if "### 5.13" in t:
            s513_start = t.index("### 5.13")
            s513_end = t.find("### 5.14", s513_start)
            s513 = t[s513_start:s513_end if s513_end >= 0 else len(t)]
            for m in re.finditer(r"^\|\s*`([a-z][a-z0-9_.]*)`\s*\|", s513, re.M):
                self.section513[m.group(1)] = t.count("\n", 0, s513_start + m.start()) + 1
        self.dor_text = section(t, "Definition of Ready", None) if "Definition of Ready" in t else ""


# ---------------------------------------------------------------- 代码扫描

ROUTE_METHODS = {"get": "GET", "post": "POST", "put": "PUT", "patch": "PATCH",
                 "delete": "DELETE", "websocket": "WS"}
UNSUPPORTED_ROUTE_CALLS = {"mount", "add_route", "route", "websocket_route"}
REST_PREFIX = "/api/v1"
PREFIX_EXEMPT_PATHS = ("/healthz", "/range/", "/ws/")


def _kw(call: ast.Call, name: str) -> ast.expr | None:
    return next((k.value for k in call.keywords if k.arg == name), None)


def _string(expr: ast.expr | None) -> str | None:
    return expr.value if isinstance(expr, ast.Constant) and isinstance(expr.value, str) else None


def _dotted(expr: ast.expr | None) -> str:
    if isinstance(expr, ast.Name):
        return expr.id
    if isinstance(expr, ast.Attribute):
        base = _dotted(expr.value)
        return f"{base}.{expr.attr}" if base else expr.attr
    return ""


def _module_of(root: Path, py: Path) -> tuple[str, bool]:
    rel = py.relative_to(root / "backend" / "src").with_suffix("")
    parts = list(rel.parts)
    package = bool(parts and parts[-1] == "__init__")
    if package:
        parts.pop()
    return ".".join(parts), package


def _relative_module(module: str, node: ast.ImportFrom, packages: set[str]) -> str:
    if not node.level:
        return node.module or ""
    parts = module.split(".")
    if module not in packages:
        parts = parts[:-1]
    for _ in range(node.level - 1):
        parts = parts[:-1]
    if node.module:
        parts += node.module.split(".")
    return ".".join(parts)


def _resolve_ref(expr: ast.expr | None, module: str, imports: dict, table) -> tuple[str, str] | None:
    """把表达式解析为 (模块, 名字) 键；支持本地定义、from-import 别名与 import 别名属性。"""
    dotted = _dotted(expr)
    if not dotted:
        return None
    if "." not in dotted:
        if (module, dotted) in table:
            return (module, dotted)
        target = imports.get(module, {}).get("symbols", {}).get(dotted)
        return target if target in table else None
    parts = dotted.split(".")
    base = imports.get(module, {}).get("modules", {}).get(parts[0])
    if base:
        key = (base + ("" if len(parts) == 2 else "." + ".".join(parts[1:-1])), parts[-1])
        if key in table:
            return key
    key = (".".join(parts[:-1]), parts[-1])
    return key if key in table else None


def _has_query(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    a = fn.args
    anns = [ast.unparse(x.annotation) for x in (*a.posonlyargs, *a.args, *a.kwonlyargs) if x.annotation]
    defaults = [ast.unparse(x) for x in (*a.defaults, *(d for d in a.kw_defaults if d is not None))]
    return any("Query" in s for s in anns + defaults)


def _methods(call: ast.Call) -> list[str] | None:
    expr = _kw(call, "methods")
    if expr is None:
        return ["GET"]
    vals = [e.value for e in getattr(expr, "elts", []) if isinstance(e, ast.Constant) and isinstance(e.value, str)]
    return [v.upper() for v in vals] if vals and len(vals) == len(expr.elts) else None


def _join(*parts: str) -> str:
    out = ""
    for part in parts:
        if not part:
            continue
        if not out:
            out = part
        elif out.endswith("/") and part.startswith("/"):
            out += part[1:]
        elif not out.endswith("/") and not part.startswith("/"):
            out += "/" + part
        else:
            out += part
    return out or "/"


def _contract(path: str) -> str:
    if path.startswith(REST_PREFIX + "/"):
        rest = path[len(REST_PREFIX):]
        if not any(rest == p or rest.startswith(p) for p in PREFIX_EXEMPT_PATHS):
            return rest
    return path


def code_routes(root: Path) -> tuple[list[tuple[str, int, str, str, str, bool]], list[tuple[str, int, str, str]]]:
    """AST 路由解析：装饰器（含 WS）、add_api_route、add_api_websocket_route、add_websocket_route、
    APIRouter(prefix)、include_router（含跨模块 import 别名）与多层前缀。

    无法静态解析的注册方式（mount/add_route/route 等）记入 issues，由 C-01 显式 FAIL，禁止静默忽略。
    """
    routes: list[tuple[str, int, str, str, str, bool]] = []
    issues: list[tuple[str, int, str, str]] = []
    src = root / "backend" / "src"
    if not src.exists():
        return routes, issues
    packages = {m for m, pkg in (_module_of(root, py) for py in src.rglob("*.py")) if pkg}
    nodes: dict[tuple[str, str], dict] = {}
    funcs: dict[tuple[str, str], ast.FunctionDef | ast.AsyncFunctionDef] = {}
    imports: dict[str, dict] = {}
    module_data: list[dict] = []
    for py in sorted(src.rglob("*.py")):
        module, _ = _module_of(root, py)
        try:
            tree = ast.parse(py.read_text(encoding="utf-8"))
        except SyntaxError as exc:
            issues.append((str(py), exc.lineno or 1, "SYNTAX_ERROR", exc.msg))
            continue
        imp: dict[str, dict] = {"symbols": {}, "modules": {}}
        imports[module] = imp
        for node in tree.body:
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.asname:
                        imp["modules"][a.asname] = a.name
            elif isinstance(node, ast.ImportFrom):
                base = _relative_module(module, node, packages)
                for a in node.names:
                    if base:
                        imp["symbols"][a.asname or a.name] = (base, a.name)
                        imp["modules"][a.asname or a.name] = f"{base}.{a.name}"
        funcs.update({(module, fn.name): fn for fn in ast.walk(tree)
                      if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef))})
        module_data.append({"module": module, "file": str(py), "tree": tree})

    raw: list[dict] = []
    includes: list[dict] = []
    for md in module_data:
        module, py, tree = md["module"], md["file"], md["tree"]
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Assign, ast.AnnAssign)):
                continue
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            value = node.value
            prefix = ""
            ctor = isinstance(value, ast.Call) and ast.unparse(value.func).split(".")[-1] in ("FastAPI", "APIRouter")
            if ctor:
                prefix_expr = _kw(value, "prefix")
                if prefix_expr is not None:
                    prefix = _string(prefix_expr)
                    if prefix is None:
                        issues.append((py, node.lineno, "UNRESOLVED_PREFIX", "APIRouter prefix 非静态字符串"))
                        prefix = ""
            elif not isinstance(value, ast.Call):
                continue  # 非路由容器；app = create_app() 等工厂调用按根容器（无前缀）处理
            for t in targets:
                if isinstance(t, ast.Name):
                    nodes[(module, t.id)] = {"prefix": prefix, "file": py, "line": node.lineno}
                elif ctor:
                    issues.append((py, node.lineno, "UNRESOLVED_ROUTER_TARGET", "路由容器不是简单变量名"))
        dec_ids: set[int] = set()
        for fn in (n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
            for dec in fn.decorator_list:
                if not isinstance(dec, ast.Call):
                    continue
                dec_ids.add(id(dec))
                name = ast.unparse(dec.func).split(".")[-1]
                if name not in ROUTE_METHODS and name != "api_route":
                    if name in UNSUPPORTED_ROUTE_CALLS:
                        issues.append((py, dec.lineno, "UNSUPPORTED_REGISTRATION", f"{name} 装饰器无法静态解析"))
                    continue
                owner = dec.func.value if isinstance(dec.func, ast.Attribute) else None
                path = _string(dec.args[0] if dec.args else _kw(dec, "path"))
                methods = [ROUTE_METHODS[name]] if name in ROUTE_METHODS else _methods(dec)
                if path is None or methods is None:
                    issues.append((py, dec.lineno, "UNRESOLVED_ROUTE_ARGS", "装饰器路由无法静态解析"))
                raw.append({"module": module, "file": py, "line": dec.lineno, "owner": owner,
                            "path": path, "methods": methods, "query": _has_query(fn)})
        for call in (n for n in ast.walk(tree) if isinstance(n, ast.Call) and id(n) not in dec_ids):
            if not isinstance(call.func, ast.Attribute):
                continue
            name = call.func.attr
            if name == "include_router":
                prefix_expr = _kw(call, "prefix")
                prefix = "" if prefix_expr is None else _string(prefix_expr)
                child = call.args[0] if call.args else _kw(call, "router")
                if prefix is None:
                    issues.append((py, call.lineno, "UNRESOLVED_PREFIX", "include_router prefix 非静态字符串"))
                elif child is None:
                    issues.append((py, call.lineno, "UNRESOLVED_ROUTER", "include_router 目标无法解析"))
                else:
                    includes.append({"module": module, "file": py, "line": call.lineno,
                                     "owner": call.func.value, "child": child, "prefix": prefix})
            elif name in ("add_api_route", "add_api_websocket_route", "add_websocket_route"):
                path = _string(call.args[0] if call.args else _kw(call, "path"))
                endpoint = call.args[1] if len(call.args) > 1 else _kw(call, "endpoint")
                methods = ["WS"] if name in ("add_api_websocket_route", "add_websocket_route") else _methods(call)
                if path is None or methods is None:
                    issues.append((py, call.lineno, "UNRESOLVED_ROUTE_ARGS", f"{name} 参数无法静态解析"))
                raw.append({"module": module, "file": py, "line": call.lineno, "owner": call.func.value,
                            "path": path, "methods": methods, "query": None, "endpoint": endpoint})
            elif name in UNSUPPORTED_ROUTE_CALLS:
                issues.append((py, call.lineno, "UNSUPPORTED_REGISTRATION", f"{name} 注册方式无法静态解析"))

    rev: dict[tuple[str, str], list[tuple[tuple[str, str], str]]] = {}
    for inc in includes:
        parent = _resolve_ref(inc["owner"], inc["module"], imports, nodes)
        child = _resolve_ref(inc["child"], inc["module"], imports, nodes)
        if parent is None or child is None:
            issues.append((inc["file"], inc["line"], "UNRESOLVED_ROUTER",
                           f"include_router 无法解析：{_dotted(inc['owner'])} -> {_dotted(inc['child'])}"))
        else:
            rev.setdefault(child, []).append((parent, inc["prefix"]))
    cycles: set[tuple[str, str]] = set()

    def contexts(key: tuple[str, str], stack: frozenset) -> list[str]:
        if key in stack:
            if key not in cycles:
                cycles.add(key)
                issues.append((nodes[key]["file"], nodes[key]["line"], "INCLUDE_CYCLE", "include_router 存在环"))
            return [nodes[key]["prefix"]]
        parents = rev.get(key, [])
        if not parents:
            return [nodes[key]["prefix"]]
        out: list[str] = []
        for pkey, pfx in parents:
            for pctx in contexts(pkey, stack | {key}):
                out.append(_join(pctx, pfx, nodes[key]["prefix"]))
        return list(dict.fromkeys(out))

    seen: set[tuple[str, int, str, str]] = set()
    for raw_route in raw:
        path, methods = raw_route["path"], raw_route["methods"]
        if path is None or methods is None:
            continue  # 已在解析阶段记录 issue
        owner = _resolve_ref(raw_route["owner"], raw_route["module"], imports, nodes)
        if owner is None:
            issues.append((raw_route["file"], raw_route["line"], "UNRESOLVED_ROUTE_OWNER",
                           f"无法解析路由容器 {_dotted(raw_route['owner'])}"))
            continue
        query = raw_route.get("query")
        if query is None:
            endpoint = _resolve_ref(raw_route.get("endpoint"), raw_route["module"], imports, funcs)
            if endpoint is None:
                issues.append((raw_route["file"], raw_route["line"], "UNRESOLVED_ENDPOINT",
                               "add_api_route endpoint 无法解析，无法判定查询参数"))
                query = False
            else:
                query = _has_query(funcs[endpoint])
        for prefix in contexts(owner, frozenset()):
            full = _join(prefix, path)
            for method in methods:
                sig = (raw_route["file"], raw_route["line"], method, full)
                if sig not in seen:
                    seen.add(sig)
                    routes.append((raw_route["file"], raw_route["line"], method, _contract(full), full, bool(query)))
    return routes, issues


def code_py_models(root: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    src = root / "backend" / "src"
    if not src.exists():
        return out
    for py in src.rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and any((getattr(n, "id", "") or getattr(n, "attr", "")) in ("BaseModel", "ContractModel") for n in node.bases):
                fields = []
                for stmt in node.body:
                    if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                        fields.append((stmt.target.id, ast.unparse(stmt.annotation) if stmt.annotation else "Any", stmt.value is not None))
                    elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        break
                out[node.name] = {"fields": fields, "line": node.lineno}
    return out


def code_error_codes(root: Path) -> list[tuple[str, int, str]]:
    out = []
    src = root / "backend" / "src"
    if not src.exists():
        return out
    pat = re.compile(r"(?:raise\s+(?:HTTPException|PlatformError)|HTTPException)\s*\([^)]*?[\"']([A-Z][A-Z0-9_]{4,})[\"']")
    for py in src.rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        for m in pat.finditer(text):
            out.append((str(py), text.count("\n", 0, m.start()) + 1, m.group(1)))
    return out


def _scan_targets(root: Path) -> list[Path]:
    dirs = [root / "backend" / "src", root / "docker"]
    fe = root / "frontend" / "src"
    if fe.exists():
        dirs.append(fe)
    return [d for d in dirs if d.exists()]


def secret_scan(root: Path) -> list[tuple[str, int, str]]:
    out = []
    flag_pat = re.compile(r"flag\{[^\s}]+\}", re.I)
    cred_pat = re.compile(r"(?:api_key|secret|password|token)\s*=\s*[\"'][^\"']{8,}[\"']", re.I)
    sdk_pat = re.compile(r"(?:anthropic|openai)\s*\.|import\s+(?:anthropic|openai)|httpx\.(?:AsyncClient|Client)\([^)]*\)\.(?:post|get)\([\"']https?://api|base_url\s*=\s*[\"']https?://")
    for d in _scan_targets(root):
        for p in d.rglob("*"):
            if p.is_dir() or p.suffix not in (".py", ".ts", ".tsx", ".yml", ".yaml", ".sql", ".sh"):
                continue
            rel = p.relative_to(root).as_posix()
            text = p.read_text(encoding="utf-8", errors="ignore")
            for m in flag_pat.finditer(text):
                out.append((str(p), text.count("\n", 0, m.start()) + 1, "flag_pattern"))
            for m in cred_pat.finditer(text):
                out.append((str(p), text.count("\n", 0, m.start()) + 1, "credential_literal"))
            if rel.startswith("backend/src/cyberlab/llm_gateway"):
                continue
            for m in sdk_pat.finditer(text):
                out.append((str(p), text.count("\n", 0, m.start()) + 1, "direct_provider_call"))
    return out


def import_graph(root: Path) -> list[tuple[str, int, str]]:
    out = []
    src = root / "backend" / "src" / "cyberlab"
    if not src.exists():
        return out
    for py in src.rglob("*.py"):
        rel = py.relative_to(src.parent).as_posix().replace("/", ".")[:-3]  # cyberlab.x.y
        text = py.read_text(encoding="utf-8")
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue

        def check(m: str, lineno: int) -> None:
            if m == rel:
                return
            if rel.startswith("cyberlab.agents."):
                agent = rel.split(".", 2)[2].split(".")[0]
                if m.startswith("cyberlab.agents."):
                    other = m.split(".", 2)[2].split(".")[0]
                    if other != agent:
                        out.append((str(py), lineno, f"agent 互 import：{rel} -> {m}（P0，governance §4.2）"))
                if m.startswith(("cyberlab.api", "cyberlab.worker", "cyberlab.sandbox_manager", "cyberlab.dispatcher")):
                    out.append((str(py), lineno, f"agent 依赖平台内部：{rel} -> {m}（P1，governance §4.2）"))
            if (m == "docker" or m.startswith("docker.")) and "sandbox_manager" not in rel:
                out.append((str(py), lineno, f"非 sandbox_manager 引用 docker：{rel} -> {m}（P0）"))
            if (m == "anthropic" or m == "openai" or m.startswith(("anthropic.", "openai."))) and "llm_gateway" not in rel:
                out.append((str(py), lineno, f"非 llm_gateway 引用 provider SDK：{rel} -> {m}（P0）"))
            if rel.startswith("cyberlab.api") and m.startswith("cyberlab.worker"):
                out.append((str(py), lineno, f"api 调用 worker 内部：{rel} -> {m}（P1，governance §4.2）"))

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    check(a.name, node.lineno)
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                if node.level and node.level > 0:
                    parts = rel.split(".")
                    base = ".".join(parts[:len(parts) - node.level]) if len(parts) > node.level else ""
                    mod = (base + "." + (node.module or "")) if base else (node.module or "")
                check(mod, node.lineno)
                if node.level == 0 and mod == "cyberlab.agents":
                    for a in node.names:
                        check("cyberlab.agents." + a.name, node.lineno)
    return out


# ---------------------------------------------------------------- 检查实现

def _norm_type(t: str) -> str:
    s = re.sub(r"\s+", "", t.strip()).replace("|null", "")
    if s == "__NESTED__":
        return "__NESTED__"
    prim = {"string": "str", "str": "str", "number": "number", "float": "float", "int": "int",
            "integer": "int", "boolean": "bool", "bool": "bool", "datetime": "datetime", "date": "date"}
    if s in prim:
        return prim[s]
    m = re.fullmatch(r"list\[(\w+)\]", s)
    if m and m.group(1) in prim:
        return f"list[{prim[m.group(1)]}]"
    m = re.fullmatch(r"(\w+)\[\]", s)
    if m and m.group(1) in prim:
        return f"list[{prim[m.group(1)]}]"
    m = re.fullmatch(r"Literal\[([^\]]+)\]", s)
    if m:
        lits = sorted(x.strip().strip('"\'') for x in m.group(1).split(","))
        return "literal:" + "|".join(lits)
    m = re.fullmatch(r"(?:'[^']+'|\"[^\"]+\")(?:\s*\|\s*(?:'[^']+'|\"[^\"]+\"))*", s)
    if m:
        lits = sorted(x.strip().strip('"\'') for x in s.split("|"))
        return "literal:" + "|".join(lits)
    return s


_DIGEST = "client_request_digest"
_REQUEST_INDEX = "ux_sessions_student_request"
_REQUEST_DDL = (
    "ALTER TABLE sessions ADD COLUMN client_request_digest VARCHAR(64)",
    "CREATE UNIQUE INDEX ux_sessions_student_request ON sessions (student_id, client_request_digest)",
)


def _session_delta(files, model, ddl, locked, filenames):
    """R-047: accept only the registered chain and two literal upgrade statements."""
    revisions = {}
    for filename, source in zip(filenames, files, strict=True):
        tree = ast.parse(source)
        attrs = {}
        for stmt in tree.body:
            if isinstance(stmt, (ast.Assign, ast.AnnAssign)):
                target = stmt.targets[0] if isinstance(stmt, ast.Assign) else stmt.target
                if isinstance(target, ast.Name) and target.id in {"revision", "down_revision"}:
                    attrs[target.id] = ast.literal_eval(stmt.value)
        rev = attrs["revision"]
        if not isinstance(rev, str) or not filename.startswith(rev + "_"):
            raise ValueError("migration filename must start with its revision")
        if rev != "0005" and (_DIGEST in source or _REQUEST_INDEX in source):
            raise ValueError("digest must be introduced by 0005")
        if rev in revisions:
            raise ValueError("duplicate revision")
        revisions[rev] = (attrs["down_revision"], tree)
    has_delta = "0005" in revisions
    chain = ["0001", "0002", "0003", "0004"] + (["0005"] if has_delta else [])
    if {k: v[0] for k, v in revisions.items()} != dict(zip(chain, [None] + chain)):
        raise ValueError("unregistered migration chain")
    if not has_delta:
        if locked or _DIGEST in model or _REQUEST_INDEX in model:
            raise ValueError("missing 0005")
        return False

    def normalize(sql):
        return " ".join(sql.strip().removesuffix(";").split())

    upgrades = [f for f in revisions["0005"][1].body if isinstance(f, ast.FunctionDef) and f.name == "upgrade"]
    upgrade, = upgrades
    sql = []
    for stmt in upgrade.body:
        if not (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call)
                and ast.unparse(stmt.value.func) == "op.execute" and not stmt.value.keywords):
            raise ValueError("unexpected 0005 upgrade operation")
        literal, = stmt.value.args
        sql.append(normalize(ast.literal_eval(literal)))
    if tuple(sql) != _REQUEST_DDL:
        raise ValueError("0005 upgrade differs from §2.4.2")
    tables = re.findall(r"CREATE TABLE sessions \((.*?)\n\);", ddl, re.S)
    table, = tables
    if _DIGEST in table:
        if not re.search(r"(?:^|,)\s*client_request_digest\s+VARCHAR\(64\)\s*(?:,|$)", table):
            raise ValueError("invalid consolidated digest column")
        expected = _REQUEST_DDL[1:]
    else:
        expected = _REQUEST_DDL
    lines = [normalize(s) for s in ddl.splitlines() if _DIGEST in s and s.strip().endswith(";")]
    if tuple(lines) != expected:
        raise ValueError("invalid digest DDL or unique index")

    session, = [c for c in ast.parse(model).body if isinstance(c, ast.ClassDef) and c.name == "Session"]
    col, = [s for s in session.body if isinstance(s, ast.AnnAssign) and ast.unparse(s.target) == _DIGEST]
    args, = [s.value for s in session.body if isinstance(s, ast.Assign)
             and ast.unparse(s.targets[0]) == "__table_args__"]
    index, = [e for e in args.elts if isinstance(e, ast.Call) and e.args
              and isinstance(e.args[0], ast.Constant) and e.args[0].value == _REQUEST_INDEX]
    if (ast.unparse(col.annotation) != "Mapped[str | None]"
            or ast.unparse(col.value) != "mapped_column(String(64), nullable=True)"
            or ast.unparse(index) != "Index('ux_sessions_student_request', 'student_id', 'client_request_digest', unique=True)"):
        raise ValueError("invalid digest mapping or unique index")
    return True


def _digest_required(root):
    # CI uses full history. A PR deleting both model and migration cannot revert to 0004.
    if not (root / ".git").exists():
        return False
    refs = ["HEAD"]
    if subprocess.run(["git", "rev-parse", "--verify", "--quiet", "origin/main"],
                      cwd=root, stdout=subprocess.DEVNULL).returncode == 0:
        refs.append("origin/main")
    return bool(subprocess.check_output(
        ["git", "log", "-1", "--format=%H", "--diff-filter=A", *refs, "--", "backend/alembic/versions/0005*.py"],
        cwd=root).strip())


def run_checks(root: Path, mode: str) -> list[dict]:
    d = Docs(root)
    results: list[dict] = []
    reg = {c for _, c, _ in d.err_rows}
    reg_http: dict[str, str] = {}
    for http, c, _ in d.err_rows:
        reg_http.setdefault(c, http)
    code_r, route_issues = code_routes(root)
    code_m = code_py_models(root)
    code_errc = code_error_codes(root)
    secrets = secret_scan(root)
    imports = import_graph(root)
    mig_dir = root / "backend" / "alembic" / "versions"
    migs = sorted(mig_dir.glob("*.py")) if mig_dir.exists() else []
    mig_text = "\n".join(p.read_text(encoding="utf-8") for p in migs if p.name != "__init__.py")
    mig2 = next((p for p in migs if "0002" in p.name), None)
    mig2_text = mig2.read_text(encoding="utf-8") if mig2 else ""
    orm_dir = root / "backend" / "src" / "cyberlab" / "db" / "models"
    gw_dir = root / "backend" / "src" / "cyberlab" / "llm_gateway"
    fe = root / "frontend" / "src"

    def ni(cid, reason, path=""):
        results.append({"id": cid, "status": "NOT_IMPLEMENTED", "reason": reason, "path": path, "details": []})

    def fail(cid, severity, details, reason=""):
        results.append({"id": cid, "status": "FAIL", "severity": severity, "reason": reason, "details": details})

    def pass_(cid, reason=""):
        results.append({"id": cid, "status": "PASS", "reason": reason, "details": []})

    # C-01
    issue_details = [{"file": f, "line": ln, "expected": "可解析的路由注册",
                      "actual": f"{kind}: {detail}", "contract_ref": "§3.3"} for f, ln, kind, detail in route_issues]
    if not code_r and not route_issues:
        ni("C-01", "NO_API_ROUTES", "backend/src")
    else:
        doc_keys = {(r["method"], r["path"]) for r in d.routes}
        code_keys = {(m, p) for _, _, m, p, _, _ in code_r}
        extra = [(f, ln, m, raw) for f, ln, m, p, raw, _ in code_r if (m, p) not in doc_keys]
        missing = sorted(doc_keys - code_keys)
        details = issue_details + [{"file": f, "line": ln, "expected": "路由存在于 §3.3",
                                    "actual": f"{m} {p} 未登记", "contract_ref": "§3.3"} for f, ln, m, p in extra]
        if extra or route_issues:
            fail("C-01", "P0", details, "UNPARSEABLE_ROUTE_REGISTRATION" if route_issues else "EXTRA_ROUTES")
        elif missing:
            results.append({"id": "C-01", "status": "NOT_IMPLEMENTED", "reason": f"DOC_ROUTES_UNIMPLEMENTED({len(missing)})",
                            "path": "backend/src", "details": [
                                {"file": "docs/phase2-architecture.md", "line": -1, "expected": "代码实现",
                                 "actual": f"{m} {p} 未实现", "contract_ref": "§3.3"} for m, p in missing[:20]]})
        else:
            pass_("C-01", f"{len(code_keys)} routes matched")

    # C-02
    if not fe.exists():
        ni("C-02", "NO_FRONTEND", "frontend/src")
    else:
        calls: list[tuple[str, int, str]] = []
        pat = re.compile(r"(?:fetch|axios\.[a-z]+|client\.(?:get|post|put|patch|delete))\(\s*[`'\"]([^`'\"]+)")
        for f in list(fe.rglob("*.ts")) + list(fe.rglob("*.tsx")):
            text = f.read_text(encoding="utf-8")
            for m in pat.finditer(text):
                calls.append((str(f), text.count("\n", 0, m.start()) + 1, m.group(1)))
        doc_paths = {r["path"] for r in d.routes}

        def _matches(dp: str, p: str) -> bool:
            pp = p.split("?")[0].rstrip("/") or "/"
            if pp.startswith("/api/v1"):
                pp = pp[len("/api/v1"):] or "/"
            pat = "^"
            for part in re.split(r"(\{[^}]*\})", dp):
                if re.fullmatch(r"\{[^}]*\}", part):
                    pat += "[^/]+"
                else:
                    pat += re.escape(part)
            pat += "$"
            return bool(re.match(pat, pp))
        details = []
        for f, ln, p in calls:
            if not any(_matches(dp, p) for dp in doc_paths):
                details.append({"file": f, "line": ln, "expected": "路径存在于 §3.3", "actual": p, "contract_ref": "§3.3"})
        if details:
            fail("C-02", "P0", details, "UNKNOWN_FRONTEND_PATH")
        else:
            pass_("C-02", f"{len(calls)} 调用路径均在契约内")

    # C-03
    dup = {}
    for r in d.routes:
        dup.setdefault((r["method"], r["path"]), []).append(r["line"])
    dups = {k: v for k, v in dup.items() if len(v) > 1}
    refs = set(re.findall(r"`([A-Z][A-Za-z0-9_]*)`", section(d.phase2, "### 3.3", "### 3.3.1")))
    ts_names = set(d.ts_decls) | set(d.py_models)
    missing_types = sorted(x for x in refs if x not in ts_names and not x.startswith("Page"))
    details = []
    for k, lines in dups.items():
        details.append({"file": "docs/phase2-architecture.md", "line": lines[0], "expected": "无重复路由", "actual": f"{k[0]} {k[1]} 重复 {len(lines)} 次", "contract_ref": "§3.3"})
    for x in missing_types:
        details.append({"file": "docs/phase2-architecture.md", "line": -1, "expected": "类型已定义", "actual": f"{x} 未在 §3.4/§3.5 定义", "contract_ref": "§3.3/§3.4"})
    if dups or missing_types:
        fail("C-03", "P1", details, "DUP_ROUTES" if dups else "UNDEFINED_TYPES")
    else:
        pass_("C-03", f"{len(refs)} 类型引用、{len(d.routes)} 路由行核验一致")

    # C-04
    oa = root / "artifacts" / "openapi.json"
    if not oa.exists():
        ni("C-04", "NO_OPENAPI_ARTIFACT", "artifacts/openapi.json")
    else:
        try:
            spec = json.loads(oa.read_text(encoding="utf-8"))
            ops = {(m.upper(), p) for p, item in spec.get("paths", {}).items() for m in item if m in ("get", "post", "put", "patch", "delete")}
            doc_keys = {(r["method"], r["path"]) for r in d.routes}
            extra = sorted(ops - doc_keys)
            missing = sorted(doc_keys - ops)
            details = [{"file": str(oa), "line": -1, "expected": "operation 在 §3.3", "actual": f"{m} {p} 未登记", "contract_ref": "§3.3"} for m, p in extra]
            if extra:
                fail("C-04", "P0", details, "OPENAPI_EXTRA_OPS")
            elif missing:
                results.append({"id": "C-04", "status": "NOT_IMPLEMENTED", "reason": f"OPENAPI_MISSING_OPS({len(missing)})",
                                "path": str(oa), "details": [{"file": "docs/phase2-architecture.md", "line": -1,
                                                               "expected": "OpenAPI 生成", "actual": f"{m} {p} 缺失", "contract_ref": "§3.3"} for m, p in missing[:20]]})
            else:
                pass_("C-04", f"{len(ops)} operations matched")
        except json.JSONDecodeError:
            fail("C-04", "P0", [{"file": str(oa), "line": -1, "expected": "合法 JSON", "actual": "解析失败", "contract_ref": "§8.2"}], "OPENAPI_UNPARSEABLE")

    # C-05 特殊通道（存在性驱动）
    rt_dir = root / "backend" / "src" / "cyberlab" / "realtime"
    if not rt_dir.exists():
        ni("C-05", "NO_REALTIME_CODE", "backend/src/cyberlab/realtime")
    else:
        text = "\n".join(p.read_text(encoding="utf-8") for p in rt_dir.rglob("*.py"))
        methods = set(re.findall(r"@\w+\.(get|post|put|delete)\(\s*[\"'](/range[^\"']*)", text))
        if methods and not all(m in ("GET", "POST", "PUT", "DELETE") for m, _ in methods):
            fail("C-05", "P0", [{"file": "backend/src/cyberlab/realtime", "line": -1, "expected": "仅四方法", "actual": str(methods), "contract_ref": "§5.16"}], "RANGE_METHOD_VIOLATION")
        else:
            pass_("C-05", f"/range 处理存在且仅四方法（{len(methods)} 处）" if methods else "realtime 代码存在，未发现 /range 违规")

    # C-06
    def _doc_line(needle: str) -> int:
        idx = d.phase2.find(needle)
        return d.phase2.count("\n", 0, idx) + 1 if idx >= 0 else 1
    pairs = [n for n in d.ts_decls if n in d.py_models]
    details = []
    for n in pairs:
        tsf = {f[0]: f for f in d.ts_decls[n]["fields"]}
        pyf = {f[0]: f for f in d.py_models[n]["fields"]}
        if not tsf or not pyf:
            details.append({"file": "docs/phase2-architecture.md", "line": _doc_line(n), "expected": "可解析字段", "actual": f"{n} 解析失败（TS字段={len(tsf)} Py字段={len(pyf)}）", "contract_ref": "§8.2 不可解析=FAIL"})
            continue
        for f in sorted(set(tsf) - set(pyf)):
            details.append({"file": "docs/phase2-architecture.md", "line": _doc_line(f"{n}.{f}") , "expected": f"{n}.{f} 在 Pydantic 定义", "actual": "缺失", "contract_ref": "§3.4/§3.5"})
        for f in sorted(set(pyf) - set(tsf)):
            details.append({"file": "docs/phase2-architecture.md", "line": _doc_line(f"{n}.{f}"), "expected": f"{n}.{f} 在 TS 定义", "actual": "缺失", "contract_ref": "§3.4/§3.5"})
        for f in sorted(set(tsf) & set(pyf)):
            ts_opt = tsf[f][2] or "| null" in tsf[f][1]
            py_opt = pyf[f][2] or "None" in pyf[f][1]
            if ts_opt != py_opt:
                details.append({"file": "docs/phase2-architecture.md", "line": _doc_line(f"{n}.{f}"), "expected": "可空性一致", "actual": f"{n}.{f} TS可空={ts_opt} Py可空={py_opt}", "contract_ref": "§3.4/§3.5"})
            tn, pn = _norm_type(tsf[f][1]), _norm_type(pyf[f][1])
            if tn == pn:
                continue
            if tn == "number" and pn in ("int", "float"):
                continue
            # R-003(乙-1)：datetime ↔ ISO-8601 UTC string（依据 §0.1；可空性仍单独校验）
            if tn == "str" and pn == "datetime":
                continue
            if tn == "list[str]" and pn == "list[datetime]":
                continue
            # R-003(乙-2)：Any ↔ unknown；dict[str, Any] ↔ Record<string, unknown>（依据 §3.5/§5.13）
            if tn == "unknown" and pn == "Any":
                continue
            if tn == "Record<string,unknown>" and pn in ("dict[str,Any]", "dict[str, Any]"):
                continue
            if tn == "__NESTED__" or pn == "__NESTED__":
                details.append({"file": "docs/phase2-architecture.md", "line": _doc_line(f"{n}.{f}"), "expected": "类型一致", "actual": f"{n}.{f} TS={tsf[f][1]} Py={pyf[f][1]}（嵌套对象 vs 类名）", "contract_ref": "§3.4/§3.5"})
            elif tn.startswith("literal:") and pn.startswith("literal:"):
                details.append({"file": "docs/phase2-architecture.md", "line": _doc_line(f"{n}.{f}"), "expected": "枚举一致", "actual": f"{n}.{f} TS={tn} Py={pn}", "contract_ref": "§3.4/§3.5"})
            elif re.fullmatch(r"[A-Za-z_]\w*", tn) and re.fullmatch(r"[A-Za-z_]\w*", pn):
                details.append({"file": "docs/phase2-architecture.md", "line": _doc_line(f"{n}.{f}"), "expected": "类型一致", "actual": f"{n}.{f} TS={tn} Py={pn}", "contract_ref": "§3.4/§3.5"})
    unpaired = [n for n in d.ts_decls if n not in d.py_models and not d.ts_decls[n].get("raw")]
    if details:
        fail("C-06", "P1", details, "FIELD_MISMATCH_OR_UNPARSEABLE")
    elif unpaired:
        results.append({"id": "C-06", "status": "NOT_IMPLEMENTED", "reason": f"VIEWS_NOT_EXPANDED({len(unpaired)} TS 接口无对应 Pydantic，G-03)",
                        "path": "docs/phase2-architecture.md §3.5",
                        "details": [{"file": "docs/phase2-architecture.md", "line": -1, "expected": "显式 Pydantic 或 OpenAPI 生成物", "actual": f"{n} 未展开", "contract_ref": "G-03"} for n in sorted(unpaired)[:20]]})
    else:
        pass_("C-06", f"{len(pairs)} 对模型字段一致")

    # C-07
    if not code_m:
        ni("C-07", "NO_BACKEND_MODELS", "backend/src")
    else:
        details = []
        for n, m in code_m.items():
            if n not in d.py_models:
                details.append({"file": "backend/src", "line": m["line"], "expected": "模型在 §3.5 定义", "actual": f"{n} 未登记", "contract_ref": "§3.5"})
                continue
            dfields = {f[0] for f in d.py_models[n]["fields"]}
            cfields = {f[0] for f in m["fields"]}
            for f in sorted(cfields - dfields):
                details.append({"file": "backend/src", "line": m["line"], "expected": f"{n} 仅契约字段", "actual": f"多出字段 {f}", "contract_ref": "§3.5"})
            for f in sorted(dfields - cfields):
                details.append({"file": "backend/src", "line": m["line"], "expected": f"契约字段 {f} 已实现", "actual": "缺失", "contract_ref": "§3.5"})
        if details:
            fail("C-07", "P0" if any(x["actual"].startswith("多出") for x in details) else "P1", details, "MODEL_MISMATCH")
        else:
            pass_("C-07", f"{len(code_m)} 模型一致")

    # C-08
    if not fe.exists():
        ni("C-08", "NO_FRONTEND", "frontend/src")
    else:
        schema_file = fe / "api" / "schema.d.ts"
        if not schema_file.exists():
            ni("C-08", "NO_FRONTEND_SCHEMA", "frontend/src/api/schema.d.ts")
        else:
            text = schema_file.read_text(encoding="utf-8")
            names = set(re.findall(r"(?:export interface|export type)\s+(\w+)", text))
            missing = sorted(set(d.ts_decls) - names)
            extra = sorted(names - set(d.ts_decls))
            if extra:
                fail("C-08", "P0", [{"file": str(schema_file), "line": text.count("\n", 0, text.find(n)) + 1 if n in text else -1, "expected": "类型在 §3.4", "actual": f"{n} 未登记", "contract_ref": "§3.4"} for n in extra], "EXTRA_FRONTEND_TYPE")
            elif missing:
                results.append({"id": "C-08", "status": "NOT_IMPLEMENTED", "reason": f"FRONTEND_TYPES_MISSING({len(missing)})",
                                "path": str(schema_file), "details": [{"file": str(schema_file), "line": -1,
                                                                         "expected": "与 §3.4 一致", "actual": f"{n} 缺失", "contract_ref": "§3.4"} for n in missing[:20]]})
            else:
                pass_("C-08", f"{len(names)} 类型与 §3.4 一致")

    # C-09 枚举域（TS vs DB CHECK，逐域报告）
    mappings = [
        ("ck_sandbox_sessions_state", "SandboxState"), ("ck_sessions_status", "SessionStatus"),
        ("ck_agent_tasks_status", "TaskStatus"), ("ck_evaluations_status", "EvaluationStatus"),
        ("ck_reports_status", "ReportStatus"), ("ck_code_artifacts_status", "ArtifactStatus"),
        ("ck_users_role", "Role"), ("ck_users_status", "UserStatus"),
        ("ck_policy_events_stage", "PolicyStage"), ("ck_policy_events_decision", "PolicyDecision"),
        ("ck_evaluation_revisions_kind", "RevisionKind"), ("ck_messages_kind", None),
        ("ck_sim_runs_status", None), ("ck_learning_signals_kind", None),
    ]
    sql_text = "\n".join(fences(d.phase2, "sql"))
    details, compared, uncovered = [], 0, []
    for ck, tsname in mappings:
        m = re.search(rf"CONSTRAINT {ck} CHECK \(([^)]*)\)", sql_text)
        if not m:
            uncovered.append(ck)
            continue
        db_vals = set(re.findall(r"'([a-z_]+)'", m.group(1)))
        if not tsname:
            uncovered.append(f"{ck}(无 TS 对应)")
            continue
        ts = d.ts_decls.get(tsname)
        if not ts or not ts.get("raw"):
            uncovered.append(f"{tsname}(无 TS 声明)")
            continue
        ts_vals = set(re.findall(r"'([a-z_]+)'", ts["raw"]))
        compared += 1
        if ts_vals and db_vals != ts_vals:
            details.append({"file": "docs/phase2-architecture.md", "line": -1, "expected": str(sorted(db_vals)), "actual": f"{tsname}={sorted(ts_vals)}", "contract_ref": "§2.2/§3.4"})
    if details:
        fail("C-09", "P1", details, "ENUM_MISMATCH")
    elif uncovered:
        ni("C-09", f"ENUM_DOMAINS_UNCOVERED({len(uncovered)})：{'、'.join(uncovered[:8])}", "docs/phase2-architecture.md §2.2/§3.4")
    else:
        pass_("C-09", f"{compared} 组枚举域一致")

    # C-10
    ts_all = "\n".join(fences(d.phase2, "ts"))
    complex_types = sorted(set(re.findall(r"(\w+)\??:\s*(?:Record<[^;>]+>|object|Record<string, unknown>)", ts_all)))
    list_path = root / MANUAL_LIST_REL
    if not complex_types:
        pass_("C-10", "无复杂类型字段")
    elif not list_path.exists():
        fail("C-10", "P1", [{"file": str(list_path), "line": -1, "expected": "人工审查清单", "actual": "清单缺失", "contract_ref": "governance §8.3"}], "MANUAL_LIST_MISSING")
    else:
        lt = list_path.read_text(encoding="utf-8")
        covered = set(re.findall(r"^\|\s*`?(\w+)`?\s*\|", lt, re.M))
        missing = [c for c in complex_types if c not in covered]
        if missing:
            fail("C-10", "P1", [{"file": str(list_path), "line": lt.count("\n", 0, lt.find(f"`{c}`")) + 1 if f"`{c}`" in lt else 1, "expected": f"登记 {c}", "actual": "未登记/未审查", "contract_ref": "governance §8.3"} for c in missing], "UNREVIEWED_COMPLEX_TYPE")
        else:
            pass_("C-10", f"{len(complex_types)} 复杂类型已登记")

    # C-11
    locked = ["session_id", "sandbox_id", "lease_expires_at", "artifact_status", "report_status",
              "weights_snapshot", "config_json", "hint_level_granted", "client_seq", "process_penalty",
              "sandbox_kind", "grading_deadline", "student_no", "missing_evidence", "revision_kind",
              "must_change_password", "end_reason"]
    ts_all2 = "\n".join(fences(d.phase2, "ts"))
    absent = [k for k in locked if not (re.search(rf"\b{k}\b", ts_all2) or re.search(rf"\b{k}\b", sql_text))]
    if absent:
        fail("C-11", "P1", [{"file": "docs/phase2-architecture.md", "line": -1, "expected": k, "actual": "缺失", "contract_ref": "M-01~M-08"} for k in absent])
    else:
        pass_("C-11", f"{len(locked)} 锁定字段存在")

    # C-12 错误码登记 + HTTP 状态核对
    used = {c for r in d.routes for c in r["errors"]}
    unreg = sorted(c for c in used if c not in reg)
    http_mismatch = []
    for r in d.routes:
        cell_http = set(re.findall(r"\b(\d{3})\b", r["err_cell"]))
        for c in r["errors"]:
            if c in reg_http and cell_http and reg_http[c] not in cell_http:
                http_mismatch.append((c, reg_http[c], cell_http))
    details = [{"file": "docs/phase2-architecture.md", "line": -1, "expected": "登记于 §3.2", "actual": c, "contract_ref": "§3.2"} for c in unreg]
    details += [{"file": "docs/phase2-architecture.md", "line": -1, "expected": f"HTTP {h}", "actual": f"{c} 路由格声明 {sorted(cell)}", "contract_ref": "§3.2/§3.3"} for c, h, cell in http_mismatch]
    if details:
        fail("C-12", "P1", details, "ERROR_REGISTRY_ISSUE")
    else:
        pass_("C-12", f"{len(used)} 错误码已登记且 HTTP 状态一致")

    # C-13
    if not code_errc:
        ni("C-13", "NO_ERROR_CODE_USAGE", "backend/src")
    else:
        details = []
        for f, ln, c in code_errc:
            if c not in reg:
                details.append({"file": f, "line": ln, "expected": "登记于 §3.2", "actual": c, "contract_ref": "§3.2"})
        if details:
            fail("C-13", "P1", details)
        else:
            pass_("C-13", f"{len(code_errc)} 处使用均已登记")

    # C-14 唯一 HTTP 状态 + 重复行
    by_code: dict[str, set[str]] = {}
    row_seen: dict[tuple[str, str], int] = {}
    for http, c, _ in d.err_rows:
        by_code.setdefault(c, set()).add(http)
        row_seen[(http, c)] = row_seen.get((http, c), 0) + 1
    dups = {c: sorted(h) for c, h in by_code.items() if len(h) > 1}
    dup_rows = {k: v for k, v in row_seen.items() if v > 1}
    details = []
    for c, hs in dups.items():
        line = next((ln for h, cc, ln in d.err_rows if cc == c), -1)
        details.append({"file": "docs/phase2-architecture.md", "line": line, "expected": "每个错误码唯一 HTTP 状态", "actual": f"{c} 同时登记于 {'/'.join(hs)}", "contract_ref": "§3.2"})
    for (http, c), n in dup_rows.items():
        details.append({"file": "docs/phase2-architecture.md", "line": -1, "expected": "无重复行", "actual": f"{http} {c} 重复 {n} 行", "contract_ref": "§3.2"})
    if details:
        fail("C-14", "P1", details, "DUPLICATE_ERROR_HTTP")
    else:
        pass_("C-14", f"{len(by_code)} 错误码状态唯一")

    # C-15
    src = root / "backend" / "src"
    if not src.exists() or not any(src.rglob("*.py")):
        ni("C-15", "NO_API_CODE", "backend/src")
    else:
        text = "\n".join(p.read_text(encoding="utf-8") for p in src.rglob("*.py"))
        handlers = re.findall(r"exception_handler\s*\(\s*(\w+)", text)
        envelope = bool(re.search(r"class\s+ApiError|\"error\"\s*:\s*\{", text))
        if handlers and envelope:
            pass_("C-15", f"{len(handlers)} 异常处理器 + 统一信封存在")
        else:
            ni("C-15", f"NO_ERROR_ENVELOPE_IMPL(handlers={handlers}, envelope={envelope})", "backend/src")

    # C-16 DDL ↔ 迁移（列定义级） ↔ ORM（列名 + 类型令牌级）
    def _norm_coldefs(body: str) -> dict[str, tuple[str, bool]]:
        out = {}
        for c, ty, nn in re.findall(r"(?:^|,\s*|\n\s{4})(\w+)\s+([A-Z][A-Z0-9() ]*?)\s*(NOT NULL)?(?=\s*,|\s*$)", body, re.M):
            if c in ("PRIMARY", "FOREIGN", "UNIQUE", "CONSTRAINT", "CHECK"):
                continue
            out[c] = (re.sub(r"\s+", " ", ty).strip(), bool(nn))
        return out
    _TYPE_TOKENS = {"TEXT": ["Text"], "VARCHAR": ["String"], "CHARACTER": ["String"], "INTEGER": ["Integer"],
                    "BIGSERIAL": ["BigInteger"], "BIGINT": ["BigInteger"], "SMALLINT": ["SmallInteger"],
                    "NUMERIC": ["Numeric"], "DECIMAL": ["Numeric"], "TIMESTAMPTZ": ["DateTime"],
                    "TIMESTAMP": ["DateTime"], "JSONB": ["JSONB"], "BOOLEAN": ["Boolean"], "INET": ["INET"]}
    details = []
    session_delta = False
    if "sessions" in d.tables:
        try:
            session_delta = _session_delta(
                [p.read_text(encoding="utf-8") for p in migs if p.name != "__init__.py"],
                (orm_dir / "sessions.py").read_text(encoding="utf-8"), sql_text,
                _DIGEST in d.tables["sessions"]["cols"] or _digest_required(root),
                [p.name for p in migs if p.name != "__init__.py"])
        except (SyntaxError, KeyError, AttributeError, TypeError, ValueError, OSError, subprocess.SubprocessError) as exc:
            details.append({"file": str(mig_dir), "line": -1, "expected": "0004 or verified 0005",
                            "actual": str(exc), "contract_ref": "§2.4.2"})
    mig_blocks = {m.group(1): m.group(2) for m in re.finditer(r"CREATE TABLE (\w+) \((.*?)\n\);", mig_text, re.S)}
    for tname, t in d.tables.items():
        if tname not in mig_blocks:
            details.append({"file": "backend/alembic/versions", "line": -1, "expected": f"迁移建表 {tname}", "actual": "缺失", "contract_ref": "§2.2"})
            continue
        mig_defs = _norm_coldefs(mig_blocks[tname])
        if tname == "sessions" and session_delta:
            if _DIGEST in mig_defs:
                details.append({"file": str(mig_dir), "line": -1, "expected": "0005 only",
                                "actual": "digest in initial migration", "contract_ref": "§2.4.2"})
            mig_defs[_DIGEST] = ("VARCHAR(64)", False)
            t = dict(t, coldefs={**t["coldefs"], _DIGEST: ("VARCHAR(64)", False)})
        for c, (ty, nn) in t["coldefs"].items():
            if c not in mig_defs:
                details.append({"file": "backend/alembic/versions", "line": -1, "expected": f"{tname}.{c} 在迁移中", "actual": "缺失", "contract_ref": "§2.2"})
            else:
                mty, mnn = mig_defs[c]
                if ty.upper() != mty.upper() or nn != mnn:
                    details.append({"file": "backend/alembic/versions", "line": -1, "expected": f"{tname}.{c} {ty} NOT NULL={nn}", "actual": f"{mty} NOT NULL={mnn}", "contract_ref": "§2.2"})
        for c in set(mig_defs) - set(t["coldefs"]):
            details.append({"file": "backend/alembic/versions", "line": -1, "expected": "迁移与 DDL 一致", "actual": f"{tname}.{c} 多出", "contract_ref": "§2.2"})
    if not mig_blocks and d.tables:
        details.append({"file": "backend/alembic/versions", "line": -1, "expected": "迁移存在", "actual": "无任何 CREATE TABLE", "contract_ref": "§2.2"})
    orm_files = {p.stem: p for p in orm_dir.glob("*.py")} if orm_dir.exists() else {}
    for tname, t in d.tables.items():
        f = orm_files.get(tname)
        if not f:
            details.append({"file": "backend/src/cyberlab/db/models", "line": -1, "expected": f"ORM 模型 {tname}", "actual": "缺失", "contract_ref": "§2.2"})
            continue
        ft = f.read_text(encoding="utf-8")
        orm_cols = set(re.findall(r"(?:^|\n)\s+(\w+)\s*:\s*Mapped\[", ft)) | {a or b for a, b in re.findall(r"^\s+(\w+)\s*=\s*(?:mapped_column|Column)\(", ft, re.M)}
        orm_cols -= {"id"}
        if tname == "sessions" and session_delta:
            t = dict(t, cols=t["cols"] | {_DIGEST})
        diff = t["cols"] - orm_cols
        extra = orm_cols - t["cols"]
        if diff:
            details.append({"file": str(f), "line": -1, "expected": "列集合与 DDL 一致", "actual": f"缺少列 {sorted(diff)}", "contract_ref": "§2.2"})
        if extra:
            details.append({"file": str(f), "line": -1, "expected": "ORM 仅契约列", "actual": f"多出列 {sorted(extra)}", "contract_ref": "§2.2"})
        for c, (ty, _nn) in t["coldefs"].items():
            base = ty.split("(")[0].split()[0]
            tokens = _TYPE_TOKENS.get(base)
            if not tokens or c not in orm_cols:
                continue
            block = re.search(rf"(?:^|\n)\s+{c}\s*:\s*Mapped\[[^\]]*\]\s*=\s*mapped_column\(([^)]*)\)", ft)
            if block and not any(tok in block.group(1) for tok in tokens):
                details.append({"file": str(f), "line": -1, "expected": f"{c} mapped_column 含 {tokens}", "actual": f"mapped_column({block.group(1).strip()})", "contract_ref": "§2.2"})
    if details:
        fail("C-16", "P0", details, "DDL_MIGRATION_ORM_MISMATCH")
    elif not mig_blocks:
        ni("C-16", "NO_MIGRATION", "backend/alembic/versions")
    else:
        pass_("C-16", f"{len(d.tables)} 表：DDL↔迁移列定义级、ORM 列名+类型令牌级一致")

    # C-17
    sql_tables = len(d.tables)
    mig_count = len(set(re.findall(r"CREATE TABLE (\w+)", mig_text)))
    orm_count = len([p for p in orm_dir.glob("*.py") if p.stem not in ("__init__", "base")]) if orm_dir.exists() else 0
    if d.declared_tables is None:
        fail("C-17", "P2", [{"file": "docs/phase2-architecture.md", "line": 1, "expected": "文档声明表数", "actual": "未找到『共 **N 张表**』声明", "contract_ref": "§2.1"}], "DECLARATION_MISSING")
    else:
        bad = []
        for label, v in (("声明", d.declared_tables), ("DDL", sql_tables), ("迁移", mig_count), ("ORM", orm_count)):
            if v != d.declared_tables:
                bad.append(f"{label}={v}")
        if bad:
            doc_line = d.phase2.count("\n", 0, d.phase2.find("共 **")) + 1
            fail("C-17", "P2", [{"file": "docs/phase2-architecture.md", "line": doc_line, "expected": f"全部等于 {d.declared_tables}", "actual": " / ".join(bad), "contract_ref": "§2.1/D-02"}], "COUNT_MISMATCH")
        else:
            pass_("C-17", f"{d.declared_tables}/{d.declared_tables}/{d.declared_tables}/{d.declared_tables}")

    # C-18 §2.6 矩阵 vs GRANT 完整权限集（A02；R-037：多角色/注释/不可解析）
    txt_nc = re.sub(r"(?m)--.*$", "", mig_text)
    grant_re = r"GRANT[ \t]+([\w, \t]+?)[ \t]+ON[ \t]+(?:TABLE[ \t]+)?(\w+)[ \t]+TO[ \t]+([\w \t,]+)"
    grants = [(m.group(1), m.group(2), r.strip(), "backend/alembic/versions", txt_nc.count("\n", 0, m.start()) + 1)
              for m in re.finditer(grant_re, txt_nc) for r in m.group(3).split(",")]
    bad = [(ln, raw.strip()[:100]) for ln, raw in enumerate(txt_nc.splitlines(), 1)
           if re.search(r"\bGRANT\s+(SELECT|INSERT|UPDATE|DELETE|ALL|USAGE)", raw)
           and not re.search(r"\bON\s+(SCHEMA|SEQUENCE)\b", raw) and not re.search(grant_re, raw)]
    if not grants and not bad:
        ni("C-18", "NO_GRANT_MIGRATION", "backend/alembic/versions")
    else:
        msec = section(d.phase2, "### 2.6", "### 2.7")
        matrix: dict[str, dict[str, str]] = {}
        for row in re.finditer(r"^\|\s*(\w+)\s*\|\s*(RW|R\+W|R|W|DDL|-)\s*\|\s*(RW|R\+W|R|W|DDL|-)\s*\|\s*(RW|R\+W|R|W|DDL|-)\s*\|\s*(RW|R\+W|R|W|DDL|-)\s*\|\s*(RW|R\+W|R|W|DDL|-)\s*\|", msec, re.M):
            matrix[row.group(1)] = {"api": row.group(2), "worker": row.group(3), "llm_gateway": row.group(4),
                                    "sandbox_manager": row.group(5), "migrate": row.group(6)}
        role_to_svc = {"cyberlab_api": "api", "cyberlab_worker": "worker", "cyberlab_llm_gateway": "llm_gateway",
                       "cyberlab_sandbox_manager": "sandbox_manager", "cyberlab_migrate": "migrate"}
        expected = {"R": {"SELECT"}, "W": {"INSERT"}, "R+W": {"SELECT", "INSERT"},
                    "RW": {"SELECT", "INSERT", "UPDATE", "DELETE"}, "-": set(), "DDL": set()}
        details = [{"file": "backend/alembic/versions", "line": ln, "expected": "可解析的表级 GRANT", "actual": f"不可解析: {txt}", "contract_ref": "§2.6"} for ln, txt in bad]
        actual: dict[tuple[str, str], set[str]] = {}
        refs: dict[tuple[str, str], tuple[str, int]] = {}
        for privs, table, role, file, line in grants:
            svc = role_to_svc.get(role)
            if not svc:
                details.append({"file": file, "line": line, "expected": "已知服务角色", "actual": f"未知角色 {role}", "contract_ref": "§2.6"})
                continue
            if table not in matrix:
                details.append({"file": file, "line": line, "expected": "表在 §2.6 矩阵登记", "actual": f"未知表 {table}", "contract_ref": "§2.6"})
                continue
            actual[(table, svc)] = actual.get((table, svc), set()) | {t.strip().upper() for t in privs.split(",")}
            refs.setdefault((table, svc), (file, line))
        for table, cells in matrix.items():
            for svc in role_to_svc.values():
                want = expected[cells.get(svc, "-")]
                got = actual.get((table, svc), set())
                if want - got:
                    details.append({"file": "docs/phase2-architecture.md §2.6", "line": -1,
                                    "expected": f"{table}×{svc} 含 {','.join(sorted(want))}",
                                    "actual": f"缺授权 {','.join(sorted(want - got))}", "contract_ref": "§2.6"})
                if got - want:
                    label = "只读" if want == {"SELECT"} else ("无权限" if not want else f"授权集 {','.join(sorted(want))}")
                    file, line = refs.get((table, svc), ("backend/alembic/versions", 1))
                    details.append({"file": file, "line": line, "expected": f"{table}×{svc} {label}",
                                    "actual": f"多授权 {','.join(sorted(got - want))}", "contract_ref": "§2.6"})
        if details:
            # 仅纯缺授权为 P1；多授权/未知角色（含 PUBLIC）/未知表/不可解析/`-`·DDL 越权均 P0（governance §5.6）
            fail("C-18", "P1" if all(x["actual"].startswith("缺授权") for x in details) else "P0", details, "GRANT_MISMATCH")
        else:
            pass_("C-18", f"{len(grants)} 条 GRANT 与 §2.6 {len(matrix)}×{len(role_to_svc)} 矩阵权限集一致")

    # C-19 文档种子 vs 迁移种子（双向）
    mig_seeds: dict[str, str] = {}
    for m in re.finditer(r"INSERT INTO system_config \(config_key, config_json\) VALUES \('([a-z][a-z0-9_.]*)',\s*'((?:[^'\\]|\\.)*)'::jsonb\)", mig2_text):
        mig_seeds[m.group(1)] = m.group(2).replace('\\"', '"')
    try:
        tree = ast.parse(mig2_text)
        for node in ast.walk(tree):
            targets = node.targets if isinstance(node, ast.Assign) else ([node.target] if isinstance(node, ast.AnnAssign) else [])
            for tgt in targets:
                if isinstance(tgt, ast.Name) and tgt.id == "_SYSTEM_CONFIG_SEEDS":
                    for k, v in ast.literal_eval(node.value):
                        mig_seeds[k] = v
    except Exception:
        pass
    details = []
    for k, v in REQUIRED_SEED_KEYS:
        if k not in d.seeds:
            details.append({"file": "docs/phase2-architecture.md §2.3.2", "line": -1, "expected": f"{k} 含 {v}", "actual": "文档缺失", "contract_ref": "S-15/A-02/A-03"})
    if not d.seeds:
        ni("C-19", "NO_SEED_DOC", "docs/phase2-architecture.md §2.3.2")
    elif not mig2:
        ni("C-19", "NO_SEED_MIGRATION", "backend/alembic/versions/0002")
    else:
        def _mig_line(key: str) -> int:
            idx = mig2_text.find(f'"{key}"')
            if idx < 0:
                idx = mig2_text.find(f"'{key}'")
            return mig2_text.count("\n", 0, idx) + 1 if idx >= 0 else 1
        for k, v in d.seeds.items():
            if k not in mig_seeds:
                details.append({"file": "backend/alembic/versions/0002_seed_system_config.py", "line": _mig_line(k), "expected": f"迁移含 {k}", "actual": "缺失", "contract_ref": "§2.3.2"})
            elif mig_seeds[k] != v:
                details.append({"file": "backend/alembic/versions/0002_seed_system_config.py", "line": _mig_line(k), "expected": f"{k}={v}", "actual": mig_seeds[k], "contract_ref": "§2.3.2"})
        for k in set(mig_seeds) - set(d.seeds):
            details.append({"file": "backend/alembic/versions/0002_seed_system_config.py", "line": _mig_line(k), "expected": "种子均在文档登记", "actual": f"{k} 未登记", "contract_ref": "§2.3.2"})
        # A01：§5.13 配置键集 == §2.3.2 种子键集（缺失键与多余键均列出）
        key_set_details = []
        for k in sorted(set(d.seeds) - set(d.section513)):
            key_set_details.append({"file": "docs/phase2-architecture.md §2.3.2", "line": d.seed_lines.get(k, -1),
                                    "expected": f"{k} 亦在 §5.13 登记", "actual": "§5.13 缺失", "contract_ref": "§5.13/§2.3.2"})
        for k in sorted(set(d.section513) - set(d.seeds)):
            key_set_details.append({"file": "docs/phase2-architecture.md §5.13", "line": d.section513[k],
                                    "expected": "键在 §2.3.2 种子登记", "actual": f"{k} 未在种子中登记", "contract_ref": "§5.13/§2.3.2"})
        details += key_set_details
        if details:
            fail("C-19", "P1", details, "SEED_KEY_SET_MISMATCH" if key_set_details else "SEED_MISMATCH")
        else:
            pass_("C-19", f"{len(d.seeds)} 文档键 ↔ {len(mig_seeds)} 迁移键双向一致；§5.13 {len(d.section513)} 键一致")

    # C-20 双向
    payload_names = set(d.payload_rows)
    uncovered = sorted(e for e in d.events if e not in payload_names)
    orphan = sorted(p for p in payload_names if p not in d.events)
    if not d.events:
        ni("C-20", "NO_EVENT_UNION", "docs/phase2-architecture.md §3.8")
    else:
        def _ev_line(name: str) -> int:
            start = d.phase2.find("### 3.8")
            idx = d.phase2.find(f"`{name}`", start)
            if idx < 0:
                idx = d.phase2.find(name, start)
            return d.phase2.count("\n", 0, idx) + 1 if idx >= 0 else -1
        details = [{"file": "docs/phase2-architecture.md", "line": _ev_line(e), "expected": "payload 定义", "actual": e, "contract_ref": "§3.8"} for e in uncovered]
        details += [{"file": "docs/phase2-architecture.md", "line": _ev_line(p), "expected": "事件在枚举中", "actual": f"{p} payload 无枚举", "contract_ref": "§3.8"} for p in orphan]
        if details:
            fail("C-20", "P1", details, "EVENT_PAYLOAD_MISMATCH")
        else:
            pass_("C-20", f"{len(d.events)} 事件 ↔ payload 双向一致")

    # C-21 事件生产/消费
    src = root / "backend" / "src"
    if not src.exists():
        ni("C-21", "NO_EVENT_EMITTER_CODE", "backend/src")
    else:
        text = "\n".join(p.read_text(encoding="utf-8") for p in src.rglob("*.py"))
        emitted = set(re.findall(r"event_type\s*=\s*[\"']([a-z][a-z0-9_.]*)[\"']", text))
        emitted |= set(re.findall(r"publish\([^)]*[\"']([a-z][a-z0-9_.]*)[\"']", text))
        extra = sorted(e for e in emitted if e not in d.events and e not in {"events", "cyberlab_events"})
        if extra:
            fail("C-21", "P0", [{"file": "backend/src", "line": -1, "expected": "事件在 §3.8 枚举", "actual": e, "contract_ref": "§3.8"} for e in extra], "UNREGISTERED_EVENT")
        elif emitted:
            pass_("C-21", f"{len(emitted)} 处事件发布均在枚举内")
        else:
            ni("C-21", "NO_EVENT_EMITTER_CODE", "backend/src")

    # C-22
    rt_dir = root / "backend" / "src" / "cyberlab" / "realtime"
    if not rt_dir.exists():
        ni("C-22", "NO_REALTIME_CODE", "backend/src/cyberlab/realtime")
    else:
        text = "\n".join(p.read_text(encoding="utf-8") for p in rt_dir.rglob("*.py"))
        has_sse = bool(re.search(r"text/event-stream|Last-Event-ID|last_event_id", text, re.I))
        has_ws = bool(re.search(r"WebSocket|websocket", text, re.I))
        pass_("C-22", f"SSE 痕迹={'有' if has_sse else '无'} WS 痕迹={'有' if has_ws else '无'}（帧级校验待集成测试）")

    # C-23
    sm_dir = root / "backend" / "src" / "cyberlab" / "sandbox_manager"
    if not sm_dir.exists():
        ni("C-23", "NO_SM_CODE", "backend/src/cyberlab/sandbox_manager")
    else:
        text = "\n".join(p.read_text(encoding="utf-8") for p in sm_dir.rglob("*.py"))
        endpoints = set(re.findall(r"@\w+\.(?:post|get)\(\s*[\"'](/internal/v1/[^\"']+)", text))
        doc_eps = {"provision", "renew", "destroy", "reconcile", "exec-bridge", "terminal-attach"}
        got = {e.rsplit("/", 1)[-1] for e in endpoints}
        if got - doc_eps:
            fail("C-23", "P0", [{"file": "backend/src/cyberlab/sandbox_manager", "line": -1, "expected": "端点 ∈ §3.10", "actual": str(sorted(got - doc_eps)), "contract_ref": "§3.10"}], "SM_EXTRA_ENDPOINT")
        else:
            pass_("C-23", f"SM 端点 {sorted(got)} ⊆ §3.10")

    # C-24
    if route_issues:
        results.append({"id": "C-24", "status": "NOT_IMPLEMENTED", "reason": f"ROUTE_SCAN_UNRELIABLE({len(route_issues)})",
                        "path": "backend/src", "details": []})
    elif not code_r:
        ni("C-24", "NO_QUERY_PARAM_ROUTES", "backend/src")
    else:
        qp_table = section(d.phase2, "### 3.3.1", "### 3.4")
        qp_doc = set(re.findall(r"^\|\s*`(GET|POST)\s+([^`]+)`\s*\|", qp_table, re.M))
        unregistered = [(f, ln, m, raw) for f, ln, m, p, raw, q in code_r
                        if q and m in ("GET", "POST") and (m, p) not in qp_doc]
        if unregistered:
            fail("C-24", "P2", [{"file": f, "line": ln, "expected": "查询参数在 §3.3.1 登记",
                                  "actual": f"{m} {raw}", "contract_ref": "§3.3.1"} for f, ln, m, raw in unregistered],
                 "UNREGISTERED_QUERY_PARAMS")
        else:
            code_with_qp = [(m, p) for _, _, m, p, _, q in code_r if q and m in ("GET", "POST")]
            pass_("C-24", f"{len(code_with_qp)} 个带查询参数路由均已登记" if code_with_qp else "无带查询参数的路由实现")

    # C-25
    if secrets:
        fail("C-25", "P0", [{"file": f, "line": ln, "expected": "无敏感字面量/直连 provider", "actual": label, "contract_ref": "governance §5"} for f, ln, label in secrets])
    elif not gw_dir.exists() or not any(gw_dir.rglob("*.py")):
        ni("C-25", "NO_LLM_GATEWAY_CODE（扫描已执行、零命中，但红线机制代码不存在/为空，不能断言安全）", "backend/src/cyberlab/llm_gateway")
    else:
        pass_("C-25", "代码/配置扫描无命中，llm_gateway 存在")

    # C-26
    if imports:
        sev = "P0" if any("（P0" in w for _, _, w in imports) else "P1"
        fail("C-26", sev,
             [{"file": f, "line": ln, "expected": "符合导入矩阵", "actual": what, "contract_ref": "governance §4.2"} for f, ln, what in imports],
             "IMPORT_BOUNDARY_VIOLATION")
    elif not (root / "backend" / "src" / "cyberlab" / "agents").exists():
        ni("C-26", "NO_AGENT_CODE", "backend/src/cyberlab/agents")
    else:
        pass_("C-26", "导入矩阵无越界")

    # C-27
    req = root / "backend" / "requirements.txt"
    req_dev = root / "backend" / "requirements-dev.txt"
    if not req.exists():
        ni("C-27", "NO_REQUIREMENTS", "backend/requirements.txt")
    else:
        details = []

        def _parse_req_file(path: Path) -> tuple[list[str], dict[str, int]]:
            lines = path.read_text(encoding="utf-8").splitlines()
            deps, loc = [], {}
            for i, l in enumerate(lines):
                s = l.strip()
                if not s or s.startswith(("#", "-", "--")):
                    continue
                m = re.match(r"^([A-Za-z0-9_\-]+)", s)
                if m:
                    deps.append(m.group(1).lower())
                    loc[m.group(1).lower()] = i + 1
            return deps, loc
        prod_deps, prod_loc = _parse_req_file(req)
        dev_deps: list[str] = []
        if req_dev.exists():
            dev_deps, dev_loc = _parse_req_file(req_dev)
        deps = prod_deps + dev_deps
        dep_bases = {dep.split("[")[0].lower() for dep in deps}
        for f in FORBIDDEN_DEPS:
            if any(b == f or b.startswith(f + "-") for b in dep_bases):
                details.append({"file": str(req), "line": 1, "expected": f"禁止依赖 {f}*", "actual": "已引入", "contract_ref": "governance §3.1"})
        for dep in deps:
            base = dep.split("[")[0].lower().replace("_", "-")
            if base not in ALLOWED_DEPS and base not in TRANSITIVE_ALLOW:
                src_file = req_dev if req_dev.exists() and dep in {d.split("[")[0].lower() for d in dev_deps} else req
                loc = dev_loc.get(dep, prod_loc.get(dep, 1)) if src_file == req_dev else prod_loc.get(dep, 1)
                details.append({"file": str(src_file), "line": loc, "expected": "已批准依赖或已登记传递依赖", "actual": f"未申报 {dep}", "contract_ref": "governance §3.2"})
        for path, label in ((req, "runtime"), (req_dev, "dev")):
            if not path.exists():
                continue
            lines = [l for l in path.read_text(encoding="utf-8").splitlines()
                     if l.strip() and not l.strip().startswith(("#", "-", "--")) and re.match(r"^[A-Za-z0-9_\-]+", l.strip())]
            pinned = [l for l in lines if re.search(r"==[\d]", l)]
            if len(pinned) < len(lines):
                details.append({"file": str(path), "line": 1, "expected": "锁文件或全部 ==", "actual": f"{label} {len(pinned)}/{len(lines)} 行锁定（G-05）", "contract_ref": "governance §3.3"})
        wf_dir = root / ".github" / "workflows"
        allowed_actions = {"actions/checkout", "actions/setup-python"}
        for wf in wf_dir.glob("*.yml") if wf_dir.exists() else []:
            wtext = wf.read_text(encoding="utf-8")
            for m in re.finditer(r"uses:\s*([\w\-]+/[\w\-]+)@(\S+)", wtext):
                name, ref = m.group(1), m.group(2)
                if name not in allowed_actions:
                    details.append({"file": str(wf), "line": wtext.count("\n", 0, m.start()) + 1, "expected": "已批准 Action", "actual": f"未批准 {name}", "contract_ref": "governance §3.5"})
                if not re.match(r"[0-9a-f]{40}", ref):
                    details.append({"file": str(wf), "line": wtext.count("\n", 0, m.start()) + 1, "expected": "Actions 固定 commit SHA", "actual": f"{name}@{ref}", "contract_ref": "governance §3.3"})
        if details:
            fail("C-27", "P0" if any(d["expected"].startswith("禁止") for d in details) else "P1", details, "DEPENDENCY_ISSUE")
        else:
            pass_("C-27", f"{len(deps)} 依赖合规且全量锁定")

    # C-28 P0/P1 分级
    if not d.dor_text:
        fail("C-28", "P1", [{"file": "docs/phase2-architecture.md", "line": -1, "expected": "DoR 表存在", "actual": "缺失", "contract_ref": "§7"}], "DOR_MISSING")
    else:
        p0_sec = section(d.dor_text, "### 7.1", "### 7.2") if "### 7.1" in d.dor_text else ""
        p1_sec = section(d.dor_text, "### 7.2", "### 7.3") if "### 7.2" in d.dor_text else ""
        unchecked_p0 = re.findall(r"`\[ \]`", p0_sec)
        unchecked_p1 = re.findall(r"`\[ \]`", p1_sec)
        if unchecked_p0:
            fail("C-28", "P1", [{"file": "docs/phase2-architecture.md §7", "line": -1, "expected": "P0 项全部 [x]", "actual": f"{len(unchecked_p0)} 项未闭合", "contract_ref": "§7"}], "DOR_P0_OPEN")
        elif unchecked_p1:
            fail("C-28", "P2", [{"file": "docs/phase2-architecture.md §7", "line": -1, "expected": "P1 项全部 [x]", "actual": f"{len(unchecked_p1)} 项未闭合", "contract_ref": "§7"}], "DOR_P1_OPEN")
        else:
            pass_("C-28", "DoR P0/P1 全部 [x] 已闭合")

    for r in results:
        spec = next(c for c in CHECKS if c["id"] == r["id"])
        r["name"] = spec["name"]
        r.setdefault("severity", spec["severity"])
    return sorted(results, key=lambda r: r["id"])


def exit_code(results: list[dict], mode: str, strict_p2: bool) -> int:
    def sev(r):
        return r.get("severity", "P2")
    p0 = [r for r in results if r["status"] == "FAIL" and sev(r) == "P0"]
    p1 = [r for r in results if r["status"] == "FAIL" and sev(r) == "P1"]
    p2 = [r for r in results if r["status"] == "FAIL" and sev(r) == "P2"]
    if p0:
        return 1
    if mode == "release":
        if any(r["status"] == "NOT_IMPLEMENTED" and sev(r) == "P0" for r in results):
            return 1
    if p1:
        return 2
    if mode == "release":
        if any(r["status"] == "NOT_IMPLEMENTED" and sev(r) == "P1" for r in results):
            return 2
    if strict_p2 and p2:
        return 2
    return 0


def render(results: list[dict], mode: str, code: int, fmt: str, commit: str) -> str:
    if fmt == "json":
        payload = {
            "schema_version": "2.1", "generated_at": datetime.now(timezone.utc).isoformat(),
            "commit": commit, "mode": mode,
            "summary": {"total": len(results),
                        "pass": sum(1 for r in results if r["status"] == "PASS"),
                        "fail": sum(1 for r in results if r["status"] == "FAIL"),
                        "not_implemented": sum(1 for r in results if r["status"] == "NOT_IMPLEMENTED"),
                        "exit_code": code},
            "checks": results,
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)
    lines = []
    for r in results:
        head = f"[{r['status']}] {r['id']} {r['name']}"
        if r["status"] == "NOT_IMPLEMENTED":
            head += f" reason={r['reason']} path={r.get('path', '')}"
        elif r.get("reason"):
            head += f" ({r['reason']})"
        lines.append(head)
        dets = r.get("details", [])
        for d in dets[:50]:
            lines.append(f"  {d.get('file', '?')}:{d.get('line', '?')} {r['id']} expected={d.get('expected')} actual={d.get('actual')} ref={d.get('contract_ref', '')}")
        if len(dets) > 50:
            lines.append(f"  ... 共 {len(dets)} 条，已截断显示前 50 条")
    s = {"pass": sum(1 for r in results if r["status"] == "PASS"),
         "fail": sum(1 for r in results if r["status"] == "FAIL"),
         "not_implemented": sum(1 for r in results if r["status"] == "NOT_IMPLEMENTED")}
    lines.append(f"SUMMARY total={len(results)} pass={s['pass']} fail={s['fail']} not_implemented={s['not_implemented']} exit={code}")
    return "\n".join(lines)


# ---------------------------------------------------------------- 自测

def build_fixture(root: Path, doc_routes: list, code_routes_src: str, doc_errors: list,
                  ts_interfaces: str, py_models: str, tables_sql: str, declared: int,
                  events_union: str, payload_rows: str, seeds_sql: str, dor: str,
                  code_extra: dict | None = None, requirements: str | None = None,
                  manual_list: str | None = None, seed_migration: str | None = None,
                  frontend_extra: dict | None = None, empty_dirs: list | None = None,
                  requirements_dev: str | None = None, section513_rows: str | None = None,
                  matrix_rows: str | None = None, grants_sql: str | None = None) -> None:
    (root / "docs").mkdir(parents=True)
    (root / "backend" / "src" / "cyberlab").mkdir(parents=True, exist_ok=True)
    (root / "backend" / "alembic" / "versions").mkdir(parents=True, exist_ok=True)
    (root / "backend" / "src" / "cyberlab" / "db" / "models").mkdir(parents=True, exist_ok=True)
    route_rows = "\n".join(f"| {m} | `{p}` | 登录 | 无 → `X` | - | US-001 |" for m, p in doc_routes)
    err_block = "\n".join(doc_errors) if isinstance(doc_errors, list) else doc_errors
    if matrix_rows is None:
        matrix_rows = "| users | RW | R | - | R | DDL |"
    if grants_sql is None:
        grants_sql = ("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE users TO cyberlab_api\n"
                      "GRANT SELECT ON TABLE users TO cyberlab_worker\n"
                      "GRANT SELECT ON TABLE users TO cyberlab_sandbox_manager")
    if section513_rows is None:
        seed_keys = re.findall(r"INSERT INTO system_config \(config_key, config_json\) VALUES \('([^']+)'", seeds_sql)
        section513_rows = "\n".join(f"| `{k}` | `immediate` | x | §2.3.2 |" for k in seed_keys)
    md = f"""# phase2 fixture
### 3.2 错误码
| HTTP | 错误码 | 场景 |
|---|---|---|
{err_block}
### 3.3 路由表
#### auth
| Method | Path | 鉴权 | 请求 → 响应 | 主要错误 | 回溯 |
|---|---|---|---|---|---|
{route_rows}
### 3.3.1 列表接口查询参数（C-11）
| 接口 | 查询参数（字段/类型/默认值） | 可组合性 / 说明 |
|---|---|---|
| `GET /x` | `limit`：int，默认 20 | 与分页组合 |
### 3.4 TS 契约
```ts
{ts_interfaces}
```
### 3.5 Pydantic
```python
{py_models}
```
### 3.6 M 对齐
### 2.2 DDL
共 **{declared} 张表**。
```sql
{tables_sql}
```
#### 2.3.2 system_config 迁移种子
```sql
{seeds_sql}
```
#### 2.3.3 覆盖
### 2.6 数据库角色与权限矩阵
| 表 | api | worker | llm_gateway | sandbox_manager | migrate |
|---|---|---|---|---|---|
{matrix_rows}
### 2.7 场景规格
### 3.8 事件
```ts
export type EventType = {events_union};
```
| `e1` | student | `a:int` | c |
{payload_rows}
### 3.9 WS
## 7. 阶段三开工前置检查表 (Definition of Ready)
### 7.1 P0
{dor}
### 7.2 P1
| C-01 | x | §1 | `[x] 已闭合` |
### 7.3 补充
### 5.13 配置生效语义（C-16）
| config_key | effect_scope | 生效说明 | 来源 |
|---|---|---|---|
{section513_rows}
"""
    (root / "docs" / "phase2-architecture.md").write_text(md, encoding="utf-8")
    (root / "backend" / "src" / "cyberlab" / "api_routes.py").write_text(code_routes_src, encoding="utf-8")
    (root / "backend" / "alembic" / "versions" / "0001_create_tables.py").write_text(
        "def upgrade():\n    op.execute(\"\"\"" + tables_sql.replace('"', '\\"') + "\"\"\")\n\ndef downgrade():\n    pass\n", encoding="utf-8")
    (root / "backend" / "alembic" / "versions" / "0002_seed_system_config.py").write_text(
        "def upgrade():\n    op.execute(\"\"\"" + (seed_migration if seed_migration is not None else seeds_sql).replace('"', '\\"') + "\"\"\")\n\ndef downgrade():\n    pass\n", encoding="utf-8")
    (root / "backend" / "alembic" / "versions" / "0003_grants.py").write_text(
        "def upgrade():\n    op.execute(\"\"\"" + grants_sql.replace('"', '\\"') + "\"\"\")\n\ndef downgrade():\n    pass\n", encoding="utf-8")
    _fixture_cols = {c for c in re.findall(r"(?:^|,\s*|\n\s{4})(\w+)\s+[A-Z][A-Z0-9() ]*", tables_sql)
                     if c not in ("PRIMARY", "FOREIGN", "UNIQUE", "CONSTRAINT", "CHECK", "CREATE")}
    _SQLA_TYPE = {"TEXT": "Text", "VARCHAR": "String", "CHARACTER": "String", "INTEGER": "Integer",
                  "BIGSERIAL": "BigInteger", "BIGINT": "BigInteger", "SMALLINT": "SmallInteger",
                  "NUMERIC": "Numeric", "DECIMAL": "Numeric", "TIMESTAMPTZ": "DateTime",
                  "TIMESTAMP": "DateTime", "JSONB": "JSONB", "BOOLEAN": "Boolean", "INET": "INET"}
    _fixture_types = {}
    for c, ty, _nn in re.findall(r"(?:^|,\s*|\n\s{4})(\w+)\s+([A-Z][A-Z0-9() ]*?)\s*(NOT NULL)?(?=\s*,|\s*$)", tables_sql, re.M):
        if c in ("PRIMARY", "FOREIGN", "UNIQUE", "CONSTRAINT", "CHECK", "CREATE"):
            continue
        _fixture_types[c] = _SQLA_TYPE.get(ty.split("(")[0].split()[0], "Text")
    for tname in re.findall(r"CREATE TABLE (\w+)", tables_sql):
        stub = ("from sqlalchemy import BigInteger, Boolean, DateTime, INET, Integer, JSONB, Numeric, SmallInteger, String, Text\n"
                "from sqlalchemy.orm import Mapped, mapped_column\n"
                "from cyberlab.db.base import Base\n\nclass " + tname.title().replace("_", "") + "(Base):\n"
                "    __tablename__ = \"" + tname + "\"\n")
        for c in sorted(_fixture_cols):
            stub += f"    {c}: Mapped[str] = mapped_column({_fixture_types.get(c, 'Text')})\n"
        (root / "backend" / "src" / "cyberlab" / "db" / "models" / f"{tname}.py").write_text(stub, encoding="utf-8")
    if code_extra:
        for rel, content in code_extra.items():
            p = root / "backend" / "src" / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
    if frontend_extra:
        for rel, content in frontend_extra.items():
            p = root / "frontend" / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
    if empty_dirs:
        for rel in empty_dirs:
            (root / "backend" / "src" / rel).mkdir(parents=True, exist_ok=True)
    if requirements is not None:
        (root / "backend" / "requirements.txt").write_text(requirements, encoding="utf-8")
    if requirements_dev is not None:
        (root / "backend" / "requirements-dev.txt").write_text(requirements_dev, encoding="utf-8")
    if manual_list is not None:
        p = root / "tests" / "contract" / "manual_review_list.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(manual_list, encoding="utf-8")


def _test_session_delta():
    chain = [f"revision='{i:04d}'\ndown_revision={repr(f'{i-1:04d}' if i > 1 else None)}" for i in range(1, 5)]
    migration = "revision='0005'\ndown_revision='0004'\ndef upgrade():\n" + "".join(
        f"    op.execute({stmt!r})\n" for stmt in _REQUEST_DDL)
    model = """class Session:
    __table_args__ = (Index("ux_sessions_student_request", "student_id", "client_request_digest", unique=True),)
    client_request_digest: Mapped[str | None] = mapped_column(String(64), nullable=True)
"""
    ddl = "CREATE TABLE sessions (\n    student_id TEXT\n);\n" + ";\n".join(_REQUEST_DDL) + ";"
    names = [f"{i:04d}_test.py" for i in range(1, 6)]
    assert not _session_delta(chain, "", ddl, False, names[:4])
    try:
        _session_delta(chain + [migration], model, ddl, False, names[:4] + ["other.py"])
    except ValueError:
        pass
    else:
        raise AssertionError("untracked migration filename accepted")
    assert _session_delta(chain + [migration], model, ddl, False, names)
    merged = ddl.replace(_REQUEST_DDL[0] + ";", "").replace("TEXT", "TEXT,\n    client_request_digest VARCHAR(64)")
    assert _session_delta(chain + [migration], model, merged, True, names)
    for files, orm, contract, locked in [
        (chain, model, ddl, False), (chain, "", ddl, True), (chain, "", merged, True),
        (chain + [migration], "", ddl, False),
        (chain + [migration], model, ddl.replace("UNIQUE ", ""), False),
        *[(chain + [migration.replace(a, b)], model, ddl, False) for a, b in [
            ("0005", "0006"), ("0004", "0003"), ("64", "63"), ("64)", "64) NOT NULL"),
            ("UNIQUE ", ""), ("student_id, ", "")]],
        *[(chain + [migration], model.replace(a, b), ddl, False) for a, b in [
            ("String(64)", "Text"), ("nullable=True", "nullable=False"),
            ("unique=True", "unique=False"), ("student_id", "assignment_id")]],
    ]:
        try:
            _session_delta(files, orm, contract, locked, names[:len(files)])
        except ValueError:
            continue
        raise AssertionError("C-16 accepted invalid session delta")


def self_test() -> int:
    _test_session_delta()
    failures = []
    BASE_DOC_ROUTES = [("GET", "/healthz")]
    BASE_CODE = ("from fastapi import FastAPI, Request\nfrom fastapi.responses import JSONResponse\n"
                 "class ApiError(Exception):\n    pass\napp = FastAPI()\n"
                 "@app.exception_handler(ApiError)\n"
                 "async def _h(req: Request, exc: ApiError):\n    return JSONResponse({\"error\": {\"code\": \"X\"}})\n"
                 "@app.get(\"/healthz\")\nasync def h():\n    return {\"ok\": True}\n")
    BASE_TS = ("export interface X { a: string; b: string | null; }\n"
               "// locked: session_id sandbox_id lease_expires_at artifact_status report_status weights_snapshot config_json hint_level_granted client_seq process_penalty sandbox_kind grading_deadline student_no missing_evidence revision_kind must_change_password end_reason\n"
               "export type SandboxState = 'provisioning' | 'ready' | 'running' | 'stopping' | 'destroyed' | 'failed' | 'orphaned';\n"
               "export type SessionStatus = 'provisioning' | 'active' | 'completing' | 'completed' | 'aborted' | 'failed';\n"
               "export type TaskStatus = 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled';\n"
               "export type EvaluationStatus = 'auto_draft' | 'missing_evidence' | 'teacher_reviewed' | 'confirmed' | 'archived';\n"
               "export type ReportStatus = 'draft' | 'student_confirmed' | 'teacher_reviewed' | 'archived';\n"
               "export type ArtifactStatus = 'draft' | 'checked' | 'rejected' | 'executed' | 'exec_failed';\n"
               "export type Role = 'student' | 'teacher' | 'admin';\n"
               "export type UserStatus = 'active' | 'disabled';\n"
               "export type PolicyStage = 'pre' | 'post';\n"
               "export type PolicyDecision = 'block' | 'mask' | 'allow';\n"
               "export type RevisionKind = 'initial_review' | 'score_adjustment' | 're_review';\n")
    BASE_PY = ("from pydantic import BaseModel\n"
               "class X(BaseModel): a: str; b: str | None\n"
               "class LoginRequest(BaseModel): username: str; password: str\n")
    BASE_TABLE = ("CREATE TABLE users (\n"
                  "    user_id TEXT PRIMARY KEY,\n"
                  "    name VARCHAR(64) NOT NULL,\n"
                  "    CONSTRAINT ck_sandbox_sessions_state CHECK (state IN ('provisioning','ready','running','stopping','destroyed','failed','orphaned')),\n"
                  "    CONSTRAINT ck_sessions_status CHECK (status IN ('provisioning','active','completing','completed','aborted','failed')),\n"
                  "    CONSTRAINT ck_agent_tasks_status CHECK (status IN ('queued','running','succeeded','failed','cancelled')),\n"
                  "    CONSTRAINT ck_evaluations_status CHECK (status IN ('auto_draft','missing_evidence','teacher_reviewed','confirmed','archived')),\n"
                  "    CONSTRAINT ck_reports_status CHECK (status IN ('draft','student_confirmed','teacher_reviewed','archived')),\n"
                  "    CONSTRAINT ck_code_artifacts_status CHECK (status IN ('draft','checked','rejected','executed','exec_failed')),\n"
                  "    CONSTRAINT ck_users_role CHECK (role IN ('student','teacher','admin')),\n"
                  "    CONSTRAINT ck_users_status CHECK (status IN ('active','disabled')),\n"
                  "    CONSTRAINT ck_policy_events_stage CHECK (stage IN ('pre','post')),\n"
                  "    CONSTRAINT ck_policy_events_decision CHECK (decision IN ('block','mask','allow')),\n"
                  "    CONSTRAINT ck_evaluation_revisions_kind CHECK (revision_kind IN ('initial_review','score_adjustment','re_review'))\n"
                  ");")
    BASE_EVENTS = "'e1'"
    BASE_PAYLOAD = "| `e1` | student | `a:int` | c |"
    _SEED_VALUES = {"evaluation.web_weights": "0.40", "evaluation.engagement": "artifact_target",
                    "evaluation.min_available_components": "2", "elo.k_factor": "32",
                    "elo.hint_multiplier": "0.5", "scenario.default_difficulty_elo": "1500",
                    "session.max_active_per_student": "2", "sandbox.start_timeout_seconds": "120",
                    "sandbox.lease_ttl_seconds": "3600", "sandbox.heartbeat_grace_seconds": "180",
                    "llm.token_budget_per_session": "10000", "terminal.ticket_ttl_seconds": "60",
                    "range.cookie_ttl_seconds": "1800", "rate_limit.login_per_minute": "5"}
    BASE_SEEDS = "".join(
        f"INSERT INTO system_config (config_key, config_json) VALUES ('{k}', '{{\"v\":{v}}}'::jsonb) ON CONFLICT DO NOTHING;\n"
        for k, v in _SEED_VALUES.items())
    BASE_DOR = "| A-01 | x | §1 | `[x] 已闭合` |"
    ERR_ONE = "| 401 | `UNAUTHENTICATED` | 未登录 |"

    def run_case(name: str, expect_exit: int, expect_fail_ids: set[str] | None = None,
                 expect_status: dict[str, str] | None = None, strict_p2: bool = False,
                 expect_reason: dict[str, str] | None = None, **kw) -> None:
        params = dict(doc_routes=BASE_DOC_ROUTES, code_routes_src=BASE_CODE, doc_errors=[ERR_ONE],
                      ts_interfaces=BASE_TS, py_models=BASE_PY, tables_sql=BASE_TABLE, declared=1,
                      events_union=BASE_EVENTS, payload_rows=BASE_PAYLOAD, seeds_sql=BASE_SEEDS,
                      dor=BASE_DOR)
        params.update(kw)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            build_fixture(root, params["doc_routes"], params["code_routes_src"], params["doc_errors"],
                          params["ts_interfaces"], params["py_models"], params["tables_sql"], params["declared"],
                          params["events_union"], params["payload_rows"], params["seeds_sql"], params["dor"],
                          code_extra=params.get("code_extra"), requirements=params.get("requirements"),
                          manual_list=params.get("manual_list"), seed_migration=params.get("seed_migration"),
                          frontend_extra=params.get("frontend_extra"), empty_dirs=params.get("empty_dirs"),
                          requirements_dev=params.get("requirements_dev"),
                          section513_rows=params.get("section513_rows"), matrix_rows=params.get("matrix_rows"),
                          grants_sql=params.get("grants_sql"))
            before = {str(p): hashlib.md5(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}
            results = run_checks(root, "dev")
            code = exit_code(results, "dev", strict_p2)
            after = {str(p): hashlib.md5(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}
            ok = (code == expect_exit) and (before == after)
            if expect_fail_ids is not None:
                ok = ok and {r["id"] for r in results if r["status"] == "FAIL"} == expect_fail_ids
            if expect_status is not None:
                ok = ok and all(next(r for r in results if r["id"] == cid)["status"] == st for cid, st in expect_status.items())
            if expect_reason is not None:
                ok = ok and all(next(r for r in results if r["id"] == cid)["reason"] == rs for cid, rs in expect_reason.items())
            for r in results:
                if r["status"] == "FAIL":
                    for dd in r.get("details", []):
                        if not (dd.get("file") and dd.get("expected") is not None and dd.get("actual") is not None):
                            ok = False
                            failures.append(f"{name}: FAIL detail 缺 file/expected/actual: {dd}")
                        if (not dd.get("line") or dd.get("line") < 1) and Path(dd.get("file", "")).exists():
                            ok = False
                            failures.append(f"{name}: FAIL detail 行号缺失或非法（文件存在）: {dd}")
            try:
                json.loads(render(results, "dev", code, "json", "selftest"))
            except Exception as exc:
                ok = False
                failures.append(f"{name}: JSON 输出不可解析: {exc}")
            if len(results) != 28:
                ok = False
                failures.append(f"{name}: total={len(results)} != 28")
            if not ok:
                statuses = {r["id"]: r["status"] for r in results}
                failures.append(f"{name}: exit={code} expect={expect_exit} fails={ {r['id'] for r in results if r['status']=='FAIL'} } {statuses}")
            else:
                print(f"[PASS] self-test {name}")

    run_case("clean", 0, expect_status={"C-01": "PASS"})
    run_case("extra_route", 1, {"C-01"},
             code_routes_src=BASE_CODE + "\n@app.post(\"/evil\")\nasync def e():\n    return {}\n")
    run_case("extra_model_field", 1, {"C-07"},
             code_extra={"cyberlab/api_models.py": "from pydantic import BaseModel\nclass LoginRequest(BaseModel):\n    username: str\n    password: str\n    token: str\n"})
    run_case("missing_model_field", 2, {"C-07"},
             code_extra={"cyberlab/api_models.py": "from pydantic import BaseModel\nclass LoginRequest(BaseModel):\n    username: str\n"})
    page_declaration = "class Page(ContractModel, Generic[T]): items: list[T]; next_cursor: str | None\n"
    page_code = "class Page(ContractModel, Generic[T]):\n    items: list[T]\n    next_cursor: str | None\n"
    run_case("registered_generic_page", 0, expect_status={"C-07": "PASS"},
             py_models=BASE_PY + page_declaration,
             code_extra={"cyberlab/api_models.py": page_code})
    run_case("generic_page_extra_field", 1, {"C-07"},
             py_models=BASE_PY + page_declaration,
             code_extra={"cyberlab/api_models.py": page_code + "    extra: str\n"})
    run_case("unregistered_error", 2, {"C-13"},
             code_extra={"cyberlab/api_errors.py": "from fastapi import HTTPException\nraise HTTPException(status_code=400, detail=\"UNREGISTERED_CODE\")\n"})
    run_case("duplicate_error", 2, {"C-14"},
             doc_errors=["| 409 | `SANDBOX_LOST` | x |", "| 410 | `SANDBOX_LOST` | y |", ERR_ONE])
    run_case("event_payload_missing", 2, {"C-20"},
             events_union="'e1' | 'e2'")
    run_case("unparseable_complex", 2, {"C-10"},
             ts_interfaces="export interface Y {\n  meta: Record<string, unknown>;\n}\n" + BASE_TS)
    run_case("documented_route_no_code", 0, expect_status={"C-01": "NOT_IMPLEMENTED"},
             doc_routes=[("GET", "/healthz"), ("GET", "/api/v1/classes")])
    run_case("table_count_mismatch", 0, {"C-17"}, strict_p2=False, declared=24)
    run_case("table_count_mismatch_strict", 2, {"C-17"}, strict_p2=True, declared=24)
    run_case("sanitizer_bypass", 1, {"C-25", "C-26"},
             code_extra={"cyberlab/agents/tutor.py": "import anthropic\nclient = anthropic.Anthropic(api_key=\"sk-test\")\n"})
    run_case("agent_cross_import", 1, {"C-26"},
             code_extra={"cyberlab/agents/tutor.py": "from cyberlab.agents.profile import build\n",
                         "cyberlab/agents/profile.py": "def build():\n    pass\n"})
    run_case("p0_p1_mixed_exit_priority", 1, {"C-01", "C-07"},
             code_routes_src=BASE_CODE + "\n@app.post(\"/evil\")\nasync def e():\n    return {}\n",
             code_extra={"cyberlab/api_models.py": "from pydantic import BaseModel\nclass LoginRequest(BaseModel):\n    username: str\n"})
    run_case("c25_no_gateway_code", 0, expect_status={"C-25": "NOT_IMPLEMENTED"})
    run_case("seed_migration_value_mismatch", 2, {"C-19"},
             seed_migration=BASE_SEEDS.replace('{"v":32}', '{"v":40}'))
    run_case("seed_migration_empty", 2, {"C-19"}, seed_migration="")
    # R-037 A01/A02：§5.13 键集 + §2.6 完整权限矩阵
    run_case("c19_section513_key_match", 0, expect_status={"C-19": "PASS"})
    run_case("c19_section513_key_mismatch", 2, {"C-19"},
             section513_rows="| `evaluation.web_weights` | `immediate` | x | §2.3.2 |\n"
                             "| `zzz.extra` | `immediate` | x | §2.3.2 |")
    run_case("c18_grants_match", 0, expect_status={"C-18": "PASS"},
             grants_sql="-- GRANT ALL ON TABLE users TO cyberlab_llm_gateway\n"
                        "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE users TO cyberlab_api\n"
                        "GRANT SELECT ON TABLE users TO cyberlab_worker, cyberlab_sandbox_manager")
    run_case("c18_missing_grant_negative", 2, {"C-18"},
             grants_sql="GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE users TO cyberlab_api\n"
                        "GRANT SELECT ON TABLE users TO cyberlab_sandbox_manager")
    run_case("c18_overgrant_negative", 1, {"C-18"},
             grants_sql="GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE users TO cyberlab_api\n"
                        "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE users TO cyberlab_worker\n"
                        "GRANT SELECT ON TABLE users TO cyberlab_sandbox_manager")
    run_case("c18_overgrant_w_cell_negative", 1, {"C-18"}, matrix_rows="| users | RW | W | - | R | DDL |",
             grants_sql="GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE users TO cyberlab_api\n"
                        "GRANT INSERT, UPDATE ON TABLE users TO cyberlab_worker\n"
                        "GRANT SELECT ON TABLE users TO cyberlab_sandbox_manager")
    run_case("c18_unparseable_grant_negative", 1, {"C-18"},
             grants_sql="GRANT SELECT (user_id) ON TABLE users TO cyberlab_api")
    run_case("c19_section513_missing_key_only", 2, {"C-19"},
             section513_rows="| `evaluation.web_weights` | `immediate` | x | §2.3.2 |")
    run_case("c19_section513_extra_key_only", 2, {"C-19"},
             section513_rows="\n".join(f"| `{k}` | `immediate` | x | §2.3.2 |" for k in _SEED_VALUES) + "\n| `zzz.extra` | `immediate` | x | §2.3.2 |")
    run_case("c02_unknown_frontend_call", 1, {"C-02"},
             frontend_extra={"src/api.ts": "import axios from \"axios\";\naxios.get(\"/api/v1/evil\");\n"})
    run_case("c08_extra_frontend_type", 1, {"C-08"},
             frontend_extra={"src/api/schema.d.ts": "export interface NotInContract { x: number; }\n"})
    run_case("c27_unknown_dependency", 2, {"C-27"},
             requirements="fastapi==0.115.0\nsomeweirdpkg>=1.0\n")
    run_case("c25_empty_gateway_dir", 0, expect_status={"C-25": "NOT_IMPLEMENTED"},
             empty_dirs=["cyberlab/llm_gateway"])
    run_case("c01_multimethod_route", 0, expect_status={"C-01": "NOT_IMPLEMENTED"},
             doc_routes=[("GET", "/healthz"), ("GET/POST/PUT/DELETE", "/range/{sandbox_id}/{path}")])
    run_case("c25_gateway_positive", 0, expect_status={"C-25": "PASS"},
             code_extra={"cyberlab/llm_gateway/provider.py": "import openai\nBASE_URL = \"https://api.example.com\"\n"})
    run_case("c27_dev_file", 0, expect_status={"C-27": "PASS"},
             requirements="fastapi==0.115.0\n",
             requirements_dev="-r requirements.txt\npytest==8.0.0\n")
    run_case("c02_param_path_valid", 0, expect_status={"C-02": "PASS"},
             doc_routes=[("GET", "/healthz"), ("GET", "/classes/{class_id}")],
             frontend_extra={"src/api.ts": "import axios from \"axios\";\naxios.get(\"/api/v1/classes/123\");\n"})
    run_case("c26_agent_p1", 2, {"C-26"},
             code_extra={"cyberlab/agents/tutor.py": "from cyberlab.api import deps\n",
                         "cyberlab/api/deps.py": "def deps():\n    pass\n"})
    # R-030 A03b：C-26 导入矩阵正反夹具
    run_case("c26_import_boundary_positive", 0, expect_status={"C-26": "PASS"},
             code_extra={"cyberlab/agents/tutor/tools.py": "from cyberlab.agents.tutor.prompt import build\n",
                         "cyberlab/agents/tutor/prompt.py": "def build():\n    pass\n",
                         "cyberlab/sandbox_manager/driver.py": "import docker\n",
                         "cyberlab/llm_gateway/provider.py": "import openai\n"})
    run_case("c26_docker_outside_sandbox_manager", 1, {"C-26"},
             code_extra={"cyberlab/agents/tutor.py": "import docker\n"})
    run_case("c26_api_to_worker", 2, {"C-26"},
             code_extra={"cyberlab/api/extra.py": "from cyberlab.worker import jobs\n"})
    run_case("c10_missing_type_line", 2, {"C-10"},
             ts_interfaces="export interface Y {\n  meta: Record<string, unknown>;\n}\n" + BASE_TS,
             manual_list="| 字段 | 所属声明 | 契约依据 | 审查结论 | 审查人 | 日期 |\n|---|---|---|---|---|---|\n| other_field | X | - | ok | audit-maintainer | 2026-12-05 |\n")
    # R-003(乙-1) datetime ↔ ISO-8601 UTC string 正反夹具
    run_case("c06_datetime_string_positive", 0, expect_status={"C-06": "PASS"},
             ts_interfaces=BASE_TS + "export interface TimelineEntry { occurred_at: string; }\n",
             py_models=BASE_PY + "from datetime import datetime\nclass TimelineEntry(BaseModel): occurred_at: datetime\n")
    run_case("c06_datetime_optional_positive", 0, expect_status={"C-06": "PASS"},
             ts_interfaces=BASE_TS + "export interface Ev { created_at: string | null; }\n",
             py_models=BASE_PY + "from datetime import datetime\nclass Ev(BaseModel): created_at: datetime | None\n")
    run_case("c06_datetime_list_positive", 0, expect_status={"C-06": "PASS"},
             ts_interfaces=BASE_TS + "export interface Tl { times: string[]; }\n",
             py_models=BASE_PY + "from datetime import datetime\nclass Tl(BaseModel): times: list[datetime]\n")
    run_case("c06_datetime_number_negative", 2, {"C-06"},
             ts_interfaces=BASE_TS + "export interface TimelineEntry { occurred_at: number; }\n",
             py_models=BASE_PY + "from datetime import datetime\nclass TimelineEntry(BaseModel): occurred_at: datetime\n")
    run_case("c06_datetime_bool_negative", 2, {"C-06"},
             ts_interfaces=BASE_TS + "export interface TimelineEntry { occurred_at: boolean; }\n",
             py_models=BASE_PY + "from datetime import datetime\nclass TimelineEntry(BaseModel): occurred_at: datetime\n")
    run_case("c06_datetime_nullability_negative", 2, {"C-06"},
             ts_interfaces=BASE_TS + "export interface TimelineEntry { occurred_at: string; }\n",
             py_models=BASE_PY + "from datetime import datetime\nclass TimelineEntry(BaseModel): occurred_at: datetime | None\n")
    # R-003(乙-2) Any ↔ unknown / dict[str, Any] ↔ Record<string, unknown> 正反夹具
    run_case("c06_any_unknown_positive", 0, expect_status={"C-06": "PASS"},
             ts_interfaces=BASE_TS + "export interface Cfg { config_json: unknown; }\n",
             py_models=BASE_PY + "from typing import Any\nclass Cfg(BaseModel): config_json: Any\n")
    run_case("c06_record_dict_positive", 0, expect_status={"C-06": "PASS"},
             ts_interfaces=BASE_TS + "export interface Meta { meta: Record<string, unknown>; }\n",
             py_models=BASE_PY + "from typing import Any\nclass Meta(BaseModel): meta: dict[str, Any]\n",
             manual_list="| 字段 | 所属声明 | 契约依据 | 审查结论 | 审查人 | 日期 |\n|---|---|---|---|---|---|\n| meta | Meta | §3.5/§5.13 | Record↔dict 等价（R-003 乙-2） | audit-maintainer | 2026-12-05 |\n")
    run_case("c06_any_string_negative", 2, {"C-06"},
             ts_interfaces=BASE_TS + "export interface Cfg { config_json: string; }\n",
             py_models=BASE_PY + "from typing import Any\nclass Cfg(BaseModel): config_json: Any\n")
    run_case("c06_unknown_number_negative", 2, {"C-06"},
             ts_interfaces=BASE_TS + "export interface Cfg { config_json: unknown; }\n",
             py_models=BASE_PY + "class Cfg(BaseModel): config_json: int\n")
    run_case("c06_any_concrete_object_negative", 2, {"C-06"},
             ts_interfaces=BASE_TS + "export interface Cfg {\n  config_json: { a: string };\n}\n",
             py_models=BASE_PY + "from typing import Any\nclass Cfg(BaseModel): config_json: Any\n")
    # R-027 A03 Stage A：路由解析器（add_api_route/APIRouter/include_router/多层前缀/显式不可解析）
    run_case("c01_route_registration_positive", 0, expect_status={"C-01": "PASS"},
             doc_routes=[("GET", "/healthz"), ("POST", "/widgets"),
                         ("GET", "/teams/{team_id}/members/{member_id}")],
             code_routes_src=BASE_CODE + "\nfrom fastapi import APIRouter\n"
                             "async def make_widget():\n    return {}\n"
                             "app.add_api_route(\"/widgets\", make_widget, methods=[\"POST\"])\n"
                             "members = APIRouter(prefix=\"/members\")\n"
                             "@members.get(\"/{member_id}\")\nasync def get_member(member_id: str):\n    return {}\n"
                             "teams = APIRouter(prefix=\"/teams\")\n"
                             "teams.include_router(members, prefix=\"/{team_id}\")\n"
                             "app.include_router(teams, prefix=\"/api/v1\")\n")
    run_case("c01_unregistered_and_wrong_prefix_caught", 1, {"C-01"},
             doc_routes=[("GET", "/healthz"), ("GET", "/classes/list"), ("GET", "/doc-only")],
             code_routes_src=BASE_CODE + "\nfrom fastapi import APIRouter\n"
                             "classes = APIRouter(prefix=\"/classe\")\n"
                             "@classes.get(\"/list\")\nasync def list_classes():\n    return {}\n"
                             "extra = APIRouter(prefix=\"/extra\")\n"
                             "@extra.get(\"\")\nasync def extra_route():\n    return {}\n"
                             "app.include_router(classes, prefix=\"/api/v1\")\n"
                             "app.include_router(extra, prefix=\"/api/v1\")\n")
    run_case("c01_unsupported_registration_reported", 1, {"C-01"},
             expect_reason={"C-01": "UNPARSEABLE_ROUTE_REGISTRATION"},
             code_routes_src=BASE_CODE + "\napp.mount(\"/static\", None)\napp.add_route(\"/legacy\", None)\n")
    # R-028 A03b：跨模块 router（import 别名）与 WS 路由
    run_case("c01_cross_module_router_positive", 0, expect_status={"C-01": "PASS"},
             doc_routes=[("GET", "/healthz"), ("GET", "/users/{user_id}")],
             code_routes_src=BASE_CODE + "\nfrom cyberlab.api.users import router as users_router\n"
                             "app.include_router(users_router, prefix=\"/api/v1\")\n",
             code_extra={"cyberlab/api/users.py": "from fastapi import APIRouter\n"
                                                  "router = APIRouter(prefix=\"/users\")\n"
                                                  "@router.get(\"/{user_id}\")\nasync def get_user(user_id: str):\n    return {}\n"})
    run_case("c01_cross_module_unresolved_negative", 1, {"C-01"},
             expect_reason={"C-01": "UNPARSEABLE_ROUTE_REGISTRATION"},
             code_routes_src=BASE_CODE + "\nfrom cyberlab.api.missing import router\n"
                             "app.include_router(router, prefix=\"/api/v1\")\n")
    run_case("c01_websocket_route_positive", 0, expect_status={"C-01": "PASS"},
             doc_routes=[("GET", "/healthz"), ("WS", "/ws/sandboxes/{sandbox_id}/terminal")],
             code_routes_src=BASE_CODE + "\n@app.websocket(\"/ws/sandboxes/{sandbox_id}/terminal\")\n"
                             "async def ws(websocket):\n    pass\n")
    run_case("c01_add_api_websocket_route_positive", 0, expect_status={"C-01": "PASS"},
             doc_routes=[("GET", "/healthz"), ("WS", "/ws/sandboxes/{sandbox_id}/terminal")],
             code_routes_src=BASE_CODE + "\nasync def ws(websocket):\n    pass\n"
                             "app.add_api_websocket_route(\"/ws/sandboxes/{sandbox_id}/terminal\", ws)\n")
    run_case("c01_add_websocket_route_positive", 0, expect_status={"C-01": "PASS"},
             doc_routes=[("GET", "/healthz"), ("WS", "/ws/terminal")],
             code_routes_src=BASE_CODE + "\nasync def ws(websocket):\n    pass\n"
                             "app.add_websocket_route(\"/ws/terminal\", ws)\n")
    run_case("c01_add_websocket_route_unregistered_negative", 1, {"C-01"},
             code_routes_src=BASE_CODE + "\nasync def ws(websocket):\n    pass\n"
                             "app.add_websocket_route(\"/ws/terminal\", ws)\n")
    # R-027 A03 Stage B：C-24 消费同一份路由解析结果（前缀/多层拼接/add_api_route/Query）
    run_case("c24_query_params_registered", 0, expect_status={"C-01": "PASS", "C-24": "PASS"},
             doc_routes=[("GET", "/healthz"), ("GET", "/x")],
             code_routes_src=BASE_CODE + "\nfrom fastapi import APIRouter, Query\n"
                             "xr = APIRouter(prefix=\"/x\")\n"
                             "@xr.get(\"\")\nasync def list_x(q: str = Query(\"\")):\n    return {}\n"
                             "app.include_router(xr, prefix=\"/api/v1\")\n")
    run_case("c24_unregistered_query_params", 0, {"C-24"},
             doc_routes=[("GET", "/healthz"), ("GET", "/y")],
             code_routes_src=BASE_CODE + "\nfrom fastapi import Query\n"
                             "async def list_y(q: str = Query(\"\")):\n    return {}\n"
                             "app.add_api_route(\"/y\", list_y, methods=[\"GET\"])\n")
    run_case("c24_scan_issue_not_implemented", 1, {"C-01"},
             expect_status={"C-24": "NOT_IMPLEMENTED"},
             expect_reason={"C-24": "ROUTE_SCAN_UNRELIABLE(1)"},
             code_routes_src=BASE_CODE + "\napp.mount(\"/static\", None)\n")
    after_all = list(failures)
    if after_all:
        print(f"[FAIL] self-test 共 {len(after_all)} 个用例失败：")
        for f in after_all:
            print("  " + f)
        return 3
    print("[PASS] self-test 全部用例通过")
    return 0


# ---------------------------------------------------------------- 入口

def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="契约审计器 v2.1（governance §8）")
    ap.add_argument("--root", default=".", help="仓库根目录")
    ap.add_argument("--mode", choices=["dev", "release"], default="dev")
    ap.add_argument("--format", choices=["text", "json"], default="text")
    ap.add_argument("--check", default="", help="逗号分隔的检查 ID 过滤（如 C-01,C-14）")
    ap.add_argument("--self-test", action="store_true", help="运行自测夹具")
    ap.add_argument("--strict-p2", action="store_true", help="P2 FAIL 也阻断")
    ap.add_argument("--output", default="", help="结果写入文件")
    args = ap.parse_args()

    if args.self_test:
        return self_test()

    root = Path(args.root).resolve()
    try:
        commit = subprocess.run(["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
                                capture_output=True, text=True, timeout=10).stdout.strip() or "unknown"
    except Exception:
        commit = "unknown"
    if args.check:
        wanted = {c.strip() for c in args.check.split(",") if c.strip()}
        unknown = wanted - {c["id"] for c in CHECKS}
        if unknown:
            print(f"[INTERNAL_ERROR] 未知检查 ID: {sorted(unknown)}", file=sys.stderr)
            return 4
    try:
        results = run_checks(root, args.mode)
    except Exception as exc:
        print(f"[INTERNAL_ERROR] {type(exc).__name__}: {exc}", file=sys.stderr)
        return 4
    if args.check:
        wanted = {c.strip() for c in args.check.split(",") if c.strip()}
        results = [r for r in results if r["id"] in wanted]
    code = exit_code(results, args.mode, args.strict_p2)
    out = render(results, args.mode, code, args.format, commit)
    if args.output:
        Path(args.output).write_text(out, encoding="utf-8")
    print(out)
    return code


if __name__ == "__main__":
    sys.exit(main())
