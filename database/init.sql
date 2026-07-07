-- FGLC ERP - Database initialization
-- Extensions and base configuration

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Schema for application objects (optional namespace)
CREATE SCHEMA IF NOT EXISTS fglc;

COMMENT ON SCHEMA fglc IS 'FGLC ERP application schema';
