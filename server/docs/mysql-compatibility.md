# MySQL schema and Django model decisions

## Schema source status: blocked

The backend documentation and model comments refer to an authoritative file
named `student_finance_schema_mysql.sql`, but that file is not present in this
repository, its tracked Git history, or the project review documents inspected
for Phase 1. No replacement DDL has been generated from Django models. The
schema must be recovered from its original owner/release before database setup
or database-backed verification can be called reproducible.

All application models mapped to this schema use `managed = False`. Django can
query and write these objects, but its migrations do not create or alter them.
Do not run an inferred schema against an existing database.

After recovery, store the unchanged authoritative DDL under a versioned path
(for example `server/database/schema/<release>/student_finance_schema_mysql.sql`)
with its source/release identifier and SHA-256 checksum. Document supported
MySQL version, apply order, seed data, and rollback/restore procedure. Apply it
first only to a disposable database, then compare physical metadata with the
inventory below. Keep the applied schema release recorded alongside each
backend release. This procedure is a recommendation, not an established schema
version: no SQL source is currently available to version or apply.

## Physical objects to verify when the SQL is recovered

The following object names are inferred only as identifiers from Django model
`db_table` declarations. Their SQL definitions and existence are unverified.

- **Tables:** `colleges`, `users`, `oauth_identities`, `auth_sessions`,
  `password_reset_tokens`, `two_factor_methods`, `user_settings`, `categories`,
  `user_categories`, `upi_apps`, `payees`, `payments`, `payment_events`,
  `expenses`, `monthly_budgets`, `category_budgets`, `user_devices`,
  `notifications`, `notification_deliveries`, `issue_reports`, `data_requests`,
  and `audit_logs`.
- **Reporting views:** `v_daily_spend`, `v_category_spend_monthly`,
  `v_monthly_budget_usage`, and `v_category_budget_usage`.
- **Documented SQL-owned behavior:** payment insert/status triggers that append
  events and synchronize linked expense state; the expense FULLTEXT index;
  phone, UPI ID, category color, and first-of-month checks that use MySQL
  `REGEXP` or date functions; the four reporting view definitions and their
  IST offset; seed rows; and all foreign-key delete actions.
- **Model-declared integrity:** verify every model `unique=True`,
  `UniqueConstraint`, `CheckConstraint`, composite primary key, and ordinary
  index against the physical schema. This includes identity/session/token
  uniqueness, user/category/payee/payment/notification deduplication, positive
  amount and budget limits, payment amount/success invariants, and the indexes
  declared on sessions, expenses, payments/events, notifications,
  devices, support requests, and audit events. Also compare each FK's type,
  nullability, referenced key, and `on_delete` semantics; Django's ORM behavior
  does not create or prove the database's FK action.

Until these checks are run against the recovered SQL on disposable MySQL, table
structure, constraints, indexes, trigger behavior, and view results remain
unverified.

## Field mappings

- `common.db_fields` maps the schema's unsigned `BIGINT`, `INT`, `SMALLINT`,
  and `TINYINT` types, including auto-increment primary keys.
- `PublicIdField` stores UUIDs as dashed text in `CHAR(36)`. Django's built-in
  `UUIDField` uses a different MySQL representation, so it is not used here.
- `FixedCharField`, `VarBinaryField`, and `AsciiBinaryCollationField` preserve
  the schema's `CHAR`, `VARBINARY`, and ASCII bytewise FCM token columns.
- `DateTime3Field` maps to `DATETIME(3)`. Database-current-time defaults and
  ORM-updated timestamps are represented by dedicated field subclasses.
- Money columns remain integer paise. There are no float or decimal money
  fields. JSON columns use Django `JSONField`.
- MySQL `ENUM` columns are represented as `CharField` with `TextChoices` for
  Python validation. The imported schema's ENUM definition enforces the values.
- `MonthlyBudget` and reporting views use Django 5.2 composite primary keys to
  reflect their source row identities.
- The `accounts.User` model maps to `users` and is configured as
  `AUTH_USER_MODEL`. Its password and last-login fields map to `password_hash`
  and `last_login_at`; it adds no columns to the SQL schema.

## Features kept in SQL

Django's model declarations do not fully represent the following MySQL-specific
parts of this design. They must remain present in the supplied SQL and must not
be replaced by generated Django migrations:

- The `expenses` FULLTEXT index.
- The phone, UPI ID, category color, and first-of-month CHECK expressions that
  use MySQL `REGEXP` or date functions. Amount and several budget checks are
  also declared in model state, while the SQL constraints remain authoritative.
- The payment insert/status triggers. They append payment events and synchronize
  linked expense status; payment services must account for these side effects.
- The four reporting views, including the fixed +330 minute conversion used
  for IST reporting.
- Foreign-key delete actions and index definitions from the schema. Django's
  `on_delete` values describe ORM behavior; unmanaged models do not recreate
  the database foreign keys.

## Time handling

Django runs with `USE_TZ = True` and `TIME_ZONE = "UTC"`, matching the schema's
UTC storage convention. The dashboard and analytics views apply the IST offset
for reporting. API serializers should emit aware timestamps and keep money in
integer paise.
