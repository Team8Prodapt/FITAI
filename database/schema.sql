-- database/schema.sql
-- FitMind AI — Postgres schema (Neon)

CREATE TABLE IF NOT EXISTS users (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    fitness_level TEXT NOT NULL,
    minutes_per_day INTEGER NOT NULL,
    current_plan JSONB,
    plan_updated_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS user_goals (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    goal TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_injuries (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    injury TEXT NOT NULL,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS user_resources (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    resource TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_user_goals_user ON user_goals(user_id);
CREATE INDEX IF NOT EXISTS idx_user_injuries_user ON user_injuries(user_id);
CREATE INDEX IF NOT EXISTS idx_user_resources_user ON user_resources(user_id);