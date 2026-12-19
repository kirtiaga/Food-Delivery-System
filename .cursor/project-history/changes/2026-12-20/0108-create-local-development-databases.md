## 2026-12-20 01:08 +05:30 - Create local development databases

**Status:** complete

**Requested by:** User

**Category:** database

**Reason:**
The project needs separate empty databases for testing and application data.

**Files added:**

- `.cursor/project-history/changes/2026-12-20/0108-create-local-development-databases.md`
  - records the database setup

**Files modified:**

- `.cursor/project-history/CHANGE_LOG.md` - index this database setup record

**Database changes:**

- Created `FoodDelivery_Test` on `ITT-KRITI-A\SQLEXPRESS` for testing
- Created `FoodDelivery_Prod` on the same local instance for demo use only; it
  is not a remote production database
- Both databases are empty and online, with no user tables

**Implementation:**

- Connected to local SQL Server Express using Windows authentication
- Confirmed both names were unused and the current login had database-create
  permission before creating either database
- Used SQL Server default data and log file locations
- Did not create schema, tables, logins, users, or credentials

**Commit/push:**

- Commit: not performed
- Push: not performed

**Validation:**

- Queried `sys.databases`; both databases report `ONLINE`
- Queried `sys.tables` in each database; both report zero user tables
- Result: passed

**Tests:**

- Database creation and empty-schema verification performed with `sqlcmd`
- No application tests were applicable because the project has no database
  schema or migrations yet

**Follow-up:**

- Create the initial schema through project migrations or versioned SQL after
  the data model is defined
- Provision a separate production SQL Server before using production data
