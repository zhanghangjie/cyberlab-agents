#!/bin/sh
# 从 Docker secret 读取角色口令并导出 DSN，然后 exec 传入命令（OPS-W1-01）。
# 不打印 DSN 或口令。
set -eu

role="${ROLE:?ROLE must be api or migrate}"
case "$role" in
    api|migrate) ;;
    *) echo "entrypoint: unsupported ROLE=$role" >&2; exit 64 ;;
esac

secret_path="/run/secrets/db_${role}_password"
if [ ! -r "$secret_path" ]; then
    echo "entrypoint: secret not readable: $secret_path" >&2
    exit 66
fi
pw="$(tr -d '\r' < "$secret_path")"
if [ -z "$pw" ]; then
    echo "entrypoint: empty secret: $secret_path" >&2
    exit 65
fi

# 口令经 stdin 传入做百分号编码，避免出现在进程参数里
encoded="$(printf '%s' "$pw" | python3 -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.stdin.read(), safe=""))')"
unset pw

export CYBERLAB_DATABASE_URL="postgresql+asyncpg://cyberlab_${role}:${encoded}@postgres:5432/cyberlab"
unset encoded

exec "$@"
