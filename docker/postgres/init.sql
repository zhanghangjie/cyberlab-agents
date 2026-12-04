-- CyberLab PostgreSQL 初始化脚本（phase2 §2.6 / B-05）
-- 执行时机：postgres:16 官方镜像首次初始化空数据目录时，由 /docker-entrypoint-initdb.d 执行。
--
-- 安全约定：
-- 1. 本脚本不包含任何角色口令；生产环境的口令由运维从 Docker secrets 读取后
--    以 ALTER ROLE ... PASSWORD ... 注入（每个服务独立账号，迁移使用独立 DDL 账号）。
-- 2. 五个业务角色均为 LOGIN 且非超级用户、无建库/建角色权限。
-- 3. cyberlab 数据库归 cyberlab_migrate 所有（DDL owner）；public schema 仅 migrate 可建对象。
-- 4. 逐表 GRANT/REVOKE 由迁移流程按 §2.6 矩阵执行（本批不包含授权迁移）。

-- 五个服务级角色（幂等：已存在则跳过）
DO
$do$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cyberlab_migrate') THEN
        EXECUTE 'CREATE ROLE cyberlab_migrate LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cyberlab_api') THEN
        EXECUTE 'CREATE ROLE cyberlab_api LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cyberlab_worker') THEN
        EXECUTE 'CREATE ROLE cyberlab_worker LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cyberlab_llm_gateway') THEN
        EXECUTE 'CREATE ROLE cyberlab_llm_gateway LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cyberlab_sandbox_manager') THEN
        EXECUTE 'CREATE ROLE cyberlab_sandbox_manager LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS';
    END IF;
END
$do$;

-- 业务数据库；owner 为 migrate（DDL 独占）
SELECT 'CREATE DATABASE cyberlab OWNER cyberlab_migrate ENCODING ''UTF8'' TEMPLATE template0'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'cyberlab')
\gexec

-- public schema 归 DDL owner，并从 PUBLIC 收回全部权限（逐表授权由迁移执行）
\connect cyberlab
ALTER SCHEMA public OWNER TO cyberlab_migrate;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
