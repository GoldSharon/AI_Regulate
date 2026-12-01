CREATE TABLE IF NOT EXISTS owners (id text PRIMARY KEY, team text NOT NULL, email text NOT NULL UNIQUE);
INSERT INTO owners VALUES ('ops','Card Operations','card.ops@example.test'),('security','Security Operations','security.ops@example.test') ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS findings (
 id text PRIMARY KEY, citation text NOT NULL, quote text NOT NULL, control text NOT NULL, evidence text NOT NULL,
 summary text NOT NULL, action text NOT NULL, severity text NOT NULL, regulatory_deadline text NOT NULL,
 owner_id text REFERENCES owners, target date, state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','approved','rejected')), rev integer DEFAULT 1 NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (finding_id text PRIMARY KEY REFERENCES findings, owner_id text NOT NULL REFERENCES owners, action text NOT NULL, target date, state text NOT NULL DEFAULT 'assigned' CHECK (state IN ('assigned','in progress','completed')));
CREATE TABLE IF NOT EXISTS events (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, finding_id text NOT NULL REFERENCES findings, actor text NOT NULL, kind text NOT NULL, detail jsonb NOT NULL, at timestamptz DEFAULT now() NOT NULL);
CREATE TABLE IF NOT EXISTS outbox (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, finding_id text NOT NULL REFERENCES findings, kind text NOT NULL, recipient text NOT NULL, subject text NOT NULL, body text NOT NULL, attempts integer DEFAULT 0 NOT NULL, next_try timestamptz DEFAULT now() NOT NULL, sent_at timestamptz, UNIQUE(finding_id, kind));
CREATE TABLE IF NOT EXISTS sessions (token_hash text PRIMARY KEY, username text NOT NULL, expires timestamptz NOT NULL);
ALTER TABLE sessions ADD COLUMN IF NOT EXISTS demo boolean NOT NULL DEFAULT false;
CREATE TABLE IF NOT EXISTS sources (id text PRIMARY KEY, title text NOT NULL, origin text NOT NULL, mode text NOT NULL, predecessor text REFERENCES sources, pdf bytea NOT NULL, pages jsonb NOT NULL, created timestamptz NOT NULL DEFAULT now());
ALTER TABLE sources ADD COLUMN IF NOT EXISTS issued_on date;
ALTER TABLE sources ADD COLUMN IF NOT EXISTS markdown text;
ALTER TABLE sources ADD COLUMN IF NOT EXISTS department text;
ALTER TABLE sources ADD COLUMN IF NOT EXISTS business_unit text;
ALTER TABLE findings ADD COLUMN IF NOT EXISTS source_id text REFERENCES sources;
ALTER TABLE findings ADD COLUMN IF NOT EXISTS analysis jsonb NOT NULL DEFAULT '{}';
ALTER TABLE findings ADD COLUMN IF NOT EXISTS review_department text CHECK (review_department IN ('RBI','SEBI','IRDAI'));
ALTER TABLE outbox ADD COLUMN IF NOT EXISTS html_body text;
ALTER TABLE outbox ADD COLUMN IF NOT EXISTS cancelled_at timestamptz;
CREATE TABLE IF NOT EXISTS run_log (id text PRIMARY KEY, agent text NOT NULL, actor text NOT NULL, steps jsonb NOT NULL, recorded timestamptz NOT NULL DEFAULT now());
ALTER TABLE run_log ADD COLUMN IF NOT EXISTS export_requested boolean;
CREATE TABLE IF NOT EXISTS scan_summaries (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, schema_name text NOT NULL, flagged integer NOT NULL, recorded timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS catalog_checks (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, slug text NOT NULL, outcome text NOT NULL, recorded timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS regulator_websites (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, name text NOT NULL, url text UNIQUE NOT NULL, regulator text NOT NULL, mode text NOT NULL CHECK(mode IN ('manual','hourly','daily')), baseline_at timestamptz, checked_at timestamptz, next_check timestamptz, last_result text);
CREATE TABLE IF NOT EXISTS website_publications (site_id bigint NOT NULL REFERENCES regulator_websites, url text NOT NULL, title text NOT NULL, is_new boolean NOT NULL, discovered_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(site_id,url));
CREATE TABLE IF NOT EXISTS website_checks (site_id bigint NOT NULL REFERENCES regulator_websites ON DELETE CASCADE, checked_at timestamptz NOT NULL, result text NOT NULL, PRIMARY KEY(site_id,checked_at));
INSERT INTO website_checks SELECT id,checked_at,last_result FROM regulator_websites WHERE checked_at IS NOT NULL AND last_result IS NOT NULL ON CONFLICT DO NOTHING;
CREATE SCHEMA IF NOT EXISTS sample_claims;
CREATE TABLE IF NOT EXISTS sample_claims.claimants (claimant_ref text, contact_email text, mobile_number text, created_at timestamp);
CREATE TABLE IF NOT EXISTS sample_claims.claim_queue (claimant_ref text, queue_status text);
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS control_assets (id text PRIMARY KEY, policy text NOT NULL, system_name text NOT NULL, owner_id text NOT NULL REFERENCES owners, content jsonb NOT NULL);
CREATE TABLE IF NOT EXISTS finding_controls (finding_id text REFERENCES findings, control_id text REFERENCES control_assets, state text NOT NULL CHECK(state IN ('suggested','approved','rejected')), PRIMARY KEY(finding_id,control_id));
CREATE TABLE IF NOT EXISTS search_vectors (item_kind text NOT NULL,item_id text NOT NULL,model text NOT NULL,embedding vector NOT NULL,PRIMARY KEY(item_kind,item_id,model));
