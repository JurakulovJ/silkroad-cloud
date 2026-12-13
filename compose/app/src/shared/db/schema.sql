CREATE TABLE IF NOT EXISTS courses (
    id serial PRIMARY KEY, code text UNIQUE NOT NULL, title text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS users (
    id serial PRIMARY KEY,
    username text UNIQUE NOT NULL,
    password_hash text NOT NULL,
    role text NOT NULL CHECK (role IN ('student', 'staff', 'admin')),
    requested_role text CHECK (requested_role IN ('staff')),
    disabled boolean NOT NULL DEFAULT false,
    failed_logins int NOT NULL DEFAULT 0,
    locked_until timestamptz,
    created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS sessions (
    token_hash text PRIMARY KEY,
    user_id int NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    csrf text NOT NULL,
    expires_at timestamptz NOT NULL);
CREATE TABLE IF NOT EXISTS files (
    id serial PRIMARY KEY,
    owner_id int NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    uploaded_by int REFERENCES users(id) ON DELETE SET NULL,
    name text NOT NULL,
    stored text UNIQUE NOT NULL,
    size bigint NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now());
-- What a file is (asked in the upload window). ALTER also upgrades databases made by older versions.
-- course holds the code as text, so deleting a course keeps its files.
ALTER TABLE files
    ADD COLUMN IF NOT EXISTS title text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS kind text NOT NULL DEFAULT 'Other',
    ADD COLUMN IF NOT EXISTS course text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS description text NOT NULL DEFAULT '';
CREATE TABLE IF NOT EXISTS audit_log (
    id bigserial PRIMARY KEY,
    at timestamptz NOT NULL DEFAULT now(),
    actor text, ip text, action text NOT NULL, detail text);
