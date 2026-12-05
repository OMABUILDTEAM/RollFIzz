# 0001 — SQL-first Supabase migrations

- Status: Accepted
- Date: 2026-12-06

## Context

The database is Supabase Postgres. Schema needs extensions (`btree_gist`),
partial unique indexes, exclusion constraints, triggers, and RLS policies that
Supabase expects to own. Supabase's migration tooling applies plain SQL files.

## Decision

All schema changes are numbered files in `supabase/migrations/*.sql`, applied in
lexical order and recorded in `schema_migrations`. The API never creates tables
at runtime (`Base.metadata.create_all()` is not used). Fix mistakes with a new
migration, never by editing an applied file.

## Consequences

- Supabase CLI, CI, and local dev all run the same SQL.
- Database features that ORMs model poorly (exclusion constraints, RLS,
  triggers, enum types) are first-class.
- SQLAlchemy models are a typed read/write convenience, not the schema source of
  truth; model drift must be caught by tests.
- No automatic downgrade path. Recovery is a forward migration or a database
  restore.

## Alternatives considered

- **Alembic autogenerate**: adds a second migration language, struggles with
  exclusion constraints and RLS, and diverges from Supabase tooling.
- **`create_all()` at startup**: hides uncommitted schema changes and cannot
  express most of the invariants this product needs.
