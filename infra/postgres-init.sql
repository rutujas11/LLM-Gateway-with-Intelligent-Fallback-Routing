-- Creates the NEXUS local dev role and databases. Run once as the `postgres` superuser:
--   "C:\Program Files\PostgreSQL\15\bin\psql.exe" -U postgres -h localhost -f infra/postgres-init.sql
-- `nexus_dev_password` is a local-only password; production uses Neon credentials.

SELECT 'CREATE ROLE nexus LOGIN PASSWORD ''nexus_dev_password'''
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nexus')\gexec

SELECT 'CREATE DATABASE nexus OWNER nexus'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'nexus')\gexec

SELECT 'CREATE DATABASE nexus_test OWNER nexus'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'nexus_test')\gexec
