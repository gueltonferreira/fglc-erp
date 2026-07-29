# 02 - Database migrations runbook (Phase 2.2)

## Non-goals / safety
Do NOT run these migrations in production for this phase.
The phase is designed to be safe in an isolated test/staging database (schema adds + tenant table extensions only).

## Alembic revisions in this phase
- `038_tenant_management_database_model_core.py`
- `039_tenant_management_database_model_identity_rbac_plans.py`
- `040_tenant_management_database_model_usage_provisioning_support_audit.py`

## Upgrade procedure (test/staging DB)
1. Ensure target database is isolated and disposable.
2. (Optional but recommended) take a DB backup/snapshot.
3. Run:
   - `alembic upgrade head`
4. Validate schema with:
   - `pytest backend/tests/test_tenant_database_model.py -q`

## Upgrade / downgrade validation loop (recommended for DoD)
1. `alembic upgrade head`
2. Run the migration smoke test suite:
   - `pytest backend/tests/test_tenant_database_model.py -q`
3. Downgrade to the revision prior to the phase:
   - `alembic downgrade 037`
4. Re-upgrade:
   - `alembic upgrade head`
5. Re-run:
   - `pytest backend/tests/test_tenant_database_model.py -q`

## Implementation notes for asyncpg compatibility
Some trigger/function definitions are executed as single-statement `op.execute(sa.text(...))` calls to avoid asyncpg errors related to multi-statement prepared statements.

