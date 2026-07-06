-- ──────────────────────────────────────────────
-- PostgreSQL schema initialization
-- ──────────────────────────────────────────────

-- Create schema if not exists
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'crypto_trader') THEN
        CREATE SCHEMA crypto_trader;
    END IF;
END
$$;

-- Set search path
ALTER DATABASE crypto_trader SET search_path TO crypto_trader, public;
