-- Запуск: psql -U postgres -h localhost -f scripts/init_db.sql

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'ritual') THEN
    CREATE USER ritual WITH PASSWORD 'ritual';
  END IF;
END
$$;

SELECT 'CREATE DATABASE ritual_bot OWNER ritual'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'ritual_bot')\gexec

GRANT ALL PRIVILEGES ON DATABASE ritual_bot TO ritual;
