#!/bin/sh
# 一次性角色口令初始化（OPS-W1-01 M3）：口令仅经 stdin SQL 交给 psql，不进 argv、不打印。
set -eu
umask 077

for role in migrate api worker llm_gateway sandbox_manager; do
    [ -r "/run/secrets/db_${role}_password" ] || { echo "missing secret: db_${role}_password" >&2; exit 1; }
done

# 生成的口令为 hex，可直接放入 SQL 字面量
export PGPASSWORD="$(tr -d '\r' < /run/secrets/postgres_password)"
{
    for role in migrate api worker llm_gateway sandbox_manager; do
        password="$(tr -d '\r' < "/run/secrets/db_${role}_password")"
        printf "ALTER ROLE cyberlab_%s PASSWORD '%s';\n" "$role" "$password"
    done
} | psql -h postgres -U postgres -d postgres -v ON_ERROR_STOP=1
unset PGPASSWORD
