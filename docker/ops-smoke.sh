#!/usr/bin/env bash
# OPS-W1-01 / F4 冒烟：构建、迁移、健康、端口隔离、登录限流与真实 IP 断言。
set -u -o pipefail
umask 077
cd "$(dirname "$0")/.."
PROJECT=cyberlab-smoke
dc() { docker compose -p "$PROJECT" "$@"; }
run() { echo "+ $*"; "$@"; rc=$?; echo "exit=$rc"; [ "$rc" -eq 0 ] || { echo "FAIL: $*" >&2; exit 1; }; }
fail() { echo "FAIL: $*" >&2; exit 1; }
trap 'dc down -v >/dev/null 2>&1 || true' EXIT
# secrets（缺失时生成；数据库口令 hex，应用密钥 base64）
# 空目录占位是 Docker 在源文件缺失时留下的，先清掉再写文件
mkdir -p secrets
gen() {
    [ -d "$1" ] && { rmdir "$1" || fail "$1 is a non-empty dir"; }
    if [ -s "$1" ]; then
        tr -d '\r' < "$1" > "$1.tmp" && mv "$1.tmp" "$1" || fail "sanitize $1"
    else
        openssl rand "$2" "$3" | tr -d '\r\n' > "$1" || fail "generate $1"
    fi
    chmod 600 "$1"
}
for n in postgres_password db_migrate_password db_api_password db_worker_password \
         db_llm_gateway_password db_sandbox_manager_password sm_api_api_key \
         sm_api_worker_key sm_api_range_proxy_key sm_api_scheduler_key llm_provider_key; do
    gen "secrets/$n" -hex 24
done
for n in jwt_key flag_key range_cookie_key; do gen "secrets/$n" -base64 48; done
chmod 600 secrets/*
run docker compose -p "$PROJECT" build api web
run docker compose -p "$PROJECT" up -d postgres
for _ in $(seq 1 60); do dc exec -T postgres pg_isready -U postgres -d postgres >/dev/null 2>&1 && break; sleep 1; done
dc exec -T postgres pg_isready -U postgres -d postgres || fail "postgres not ready"
echo "+ pg_isready ok"
# 一次性 roles 服务写入 5 角色口令（migrate 依赖其完成）
run docker compose -p "$PROJECT" up -d roles
rid="$(dc ps -aq roles)"
rcode="$(docker wait "$rid")"
echo "+ roles $rid -> exit $rcode"
[ "$rcode" = "0" ] || { dc logs roles 2>&1 | tail -30; fail "roles exit=$rcode"; }
# 一次迁移：migrate 退出 0（DSN 来自 secrets）
echo "+ docker compose -p \"$PROJECT\" up -d migrate api web"
docker compose -p "$PROJECT" up -d migrate api web; code=$?
echo "exit=$code"
[ "$code" -eq 0 ] || { dc logs migrate 2>&1 | tail -60; fail "up migrate/api/web failed"; }
cid="$(dc ps -aq migrate)"
code="$(docker wait "$cid")"
echo "+ docker wait $cid -> $code"
[ "$code" = "0" ] || fail "migrate exit=$code"
dc exec -T postgres pg_isready -U postgres -d postgres || fail "pg_isready failed"
# web /healthz：200 且 db=up（等待 api 启动校验完成）
ok=0
for _ in $(seq 1 60); do
    resp="$(curl -s --max-time 5 -w '\n%{http_code}' http://127.0.0.1/healthz 2>/dev/null)" || resp=$'\n000'
    code="${resp##*$'\n'}"; body="${resp%$'\n'*}"
    [ "$code" = "200" ] && case "$body" in *'"db":"up"'*) ok=1; break;; esac
    sleep 1
done
echo "+ web /healthz HTTP ${code:-none} body=${body:-none}"
[ "$ok" = "1" ] || { dc ps -a; dc logs web 2>&1 | tail -30; dc logs api 2>&1 | tail -30; fail "web /healthz not 200 with db up"; }
# api 不发布宿主机端口：直连必须失败
if curl --max-time 3 -fsS http://127.0.0.1:8000/healthz >/dev/null 2>&1; then
    fail "api reachable on host port 8000 (must not publish)"
fi
echo "+ direct 127.0.0.1:8000 refused as expected"
# 经 web 错误密码登录 6 次；伪造客户端头必须无效，第 6 次 429
codes=""
for i in 1 2 3 4 5 6; do
    code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 \
        -H 'Content-Type: application/json' \
        -H "X-Real-IP: 198.51.100.$i" -H "X-Forwarded-For: 198.51.100.$i" \
        -d '{"username":"0000000002","password":"wrong-password"}' \
        http://127.0.0.1/api/v1/auth/login)" || fail "login request $i failed"
    codes="$codes $code"
    case "$i:$code" in 1:401|2:401|3:401|4:401|5:401|6:429) ;; *) fail "login attempt $i got $code";; esac
done
echo "+ login codes:$codes"
# 限流日志含 nginx 注入的真实 ip，不得 unknown
logs="$(dc logs api 2>&1)"
echo "$logs" | grep -q 'login rate limited username=<redacted> ip=' || fail "missing rate-limit log with ip="
echo "$logs" | grep 'login rate limited' | grep -q 'ip=unknown' && fail "rate-limit log ip=unknown"
echo "+ api log ip= assertion ok"
# 查询串不得落日志（ticket 一次性票据）
curl -s -o /dev/null --max-time 3 "http://127.0.0.1/ws/sandboxes/x/terminal?ticket=SMOKE_SECRET" || true
web_logs="$(dc logs web 2>&1)"
echo "$web_logs" | grep -q 'ticket=SMOKE_SECRET' && fail "web log leaked ticket query string"
echo "+ web log ticket assertion ok"
