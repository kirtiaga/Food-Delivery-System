"""List or apply pending SQL Server migrations.

Preview: python -m backend.migrate
Apply:   python -m backend.migrate --apply --database FoodDelivery_Test
"""

import argparse
import os
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath, PureWindowsPath

from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "database" / "migrations"
GO = re.compile(r"^\s*GO\s*(?:--.*)?$", re.IGNORECASE | re.MULTILINE)
LOCK_NAME = "FoodDeliverySystemMigrations"


class MigrationError(Exception):
    """The migration plan or database state is invalid."""


def discover(directory: Path = MIGRATIONS) -> dict[int, Path]:
    migrations: dict[int, Path] = {}
    for path in sorted(directory.glob("*.sql")):
        match = re.fullmatch(r"(\d{3})_[a-z0-9_]+\.sql", path.name)
        if match is None:
            raise MigrationError(f"Invalid migration filename: {path.name}")
        version = int(match.group(1))
        if version in migrations:
            raise MigrationError(f"Duplicate migration version: {version}")
        migrations[version] = path
    if not migrations or sorted(migrations) != list(range(1, len(migrations) + 1)):
        raise MigrationError("Migration files must be numbered consecutively starting at 001.")
    return migrations


def split_batches(script: str) -> list[str]:
    return [batch.strip() for batch in GO.split(script) if batch.strip()]


def plan(migrations: dict[int, Path], applied: dict[int, str]) -> list[Path]:
    for version, name in applied.items():
        if version not in migrations:
            raise MigrationError(f"Database contains unknown migration version {version}.")
        expected = migrations[version].stem
        legacy = version == 5 and name == "005_customer_carts"
        if name != expected and not legacy:
            raise MigrationError(f"Migration {version} has an unexpected recorded name.")

    pending = []
    legacy_carts = applied.get(5) == "005_customer_carts" and 8 not in applied
    for version, path in sorted(migrations.items()):
        if version in applied:
            continue
        if legacy_carts and version in {6, 7}:
            continue
        pending.append(path)
    return pending


def _execute(cursor, statement: str, parameters: tuple = ()):
    if parameters:
        cursor.execute(statement, *parameters)
    else:
        cursor.execute(statement)
    rows = []
    while True:
        if cursor.description is not None:
            rows.extend(cursor.fetchall())
        if not cursor.nextset():
            break
    return rows


def applied_migrations(cursor) -> dict[int, str]:
    exists = _execute(cursor, "SELECT OBJECT_ID(N'dbo.SchemaMigrations', N'U')")[0][0]
    if exists is None:
        tables = _execute(cursor, "SELECT COUNT(*) FROM sys.tables WHERE is_ms_shipped = 0")[0][0]
        if tables:
            raise MigrationError("The database contains tables but has no migration ledger.")
        return {}
    return {
        int(row[0]): str(row[1])
        for row in _execute(
            cursor, "SELECT MigrationVersion, MigrationName FROM dbo.SchemaMigrations"
        )
    }


def backup_database(cursor, database: str, directory: str | None = None) -> str:
    if not directory:
        directory = _execute(
            cursor,
            "SELECT CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS nvarchar(512))",
        )[0][0]
    if not directory:
        raise MigrationError(
            "SQL Server did not report a backup directory. Specify --backup-directory."
        )
    safe_name = re.sub(r"[^A-Za-z0-9_-]", "_", database)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    filename = f"{safe_name}-before-migration-{stamp}-{uuid.uuid4().hex[:8]}.bak"
    windows = "\\" in directory or re.match(r"^[A-Za-z]:", directory)
    path = str((PureWindowsPath(directory) if windows else PurePosixPath(directory)) / filename)
    quoted = "[" + database.replace("]", "]]") + "]"
    _execute(cursor, f"BACKUP DATABASE {quoted} TO DISK = ? WITH COPY_ONLY, CHECKSUM", (path,))
    _execute(cursor, "RESTORE VERIFYONLY FROM DISK = ? WITH CHECKSUM", (path,))
    return path


def migrate(
    engine,
    *,
    apply: bool = False,
    database: str | None = None,
    backup_directory: str | None = None,
    skip_backup: bool = False,
    directory: Path = MIGRATIONS,
) -> list[Path]:
    migrations = discover(directory)
    if engine.dialect.name != "mssql":
        raise MigrationError("Migrations require a SQL Server database.")
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        cursor = connection.connection.driver_connection.cursor()
        locked = False
        try:
            actual = str(_execute(cursor, "SELECT DB_NAME()")[0][0])
            if actual.lower() in {"master", "model", "msdb", "tempdb"}:
                raise MigrationError("Select an application database for migrations.")
            if database is not None and database != actual:
                raise MigrationError("The connected database does not match --database.")
            if apply and not database:
                raise MigrationError("Specify --database to confirm the migration target.")
            if apply:
                result = _execute(
                    cursor,
                    "DECLARE @result int; "
                    f"EXEC @result = sys.sp_getapplock @Resource=N'{LOCK_NAME}', "
                    "@LockMode='Exclusive', @LockOwner='Session', @LockTimeout=0; "
                    "SELECT @result;",
                )
                if not result or int(result[0][0]) < 0:
                    raise MigrationError("Another migration process is running on this database.")
                locked = True

            applied = applied_migrations(cursor)
            pending = plan(migrations, applied)
            print(f"Database: {actual}")
            if not pending:
                print("Database is up to date.")
                return []
            for path in pending:
                print(f"Pending: {path.name}")
            if not apply:
                print("Preview only. Use --apply --database <name> to apply these migrations.")
                return pending

            if applied and not skip_backup:
                path = backup_database(cursor, actual, backup_directory)
                print(f"Verified backup: {path}")

            for migration in pending:
                print(f"Applying: {migration.name}")
                for batch in split_batches(migration.read_text(encoding="utf-8-sig")):
                    _execute(cursor, batch)
                recorded = applied_migrations(cursor)
                version = int(migration.name[:3])
                if version not in recorded:
                    raise MigrationError(f"{migration.name} did not record its completion.")
                print(f"Applied: {migration.name}")

            remaining = plan(migrations, applied_migrations(cursor))
            if remaining:
                raise MigrationError("Some migrations remain unapplied.")
            print("Database is up to date.")
            return pending
        finally:
            try:
                if locked:
                    _execute(
                        cursor,
                        f"EXEC sys.sp_releaseapplock @Resource=N'{LOCK_NAME}', "
                        "@LockOwner='Session';",
                    )
            finally:
                cursor.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Apply pending migrations.")
    parser.add_argument("--database", help="Expected database name; required with --apply.")
    parser.add_argument("--backup-directory", help="Backup directory on the SQL Server host.")
    parser.add_argument(
        "--skip-backup",
        action="store_true",
        help="Skip backup when one already exists or the database is disposable.",
    )
    parser.add_argument(
        "--env-file", type=Path, default=ROOT / ".env", help="Path to the environment file."
    )
    args = parser.parse_args(argv)
    if args.apply and not args.database:
        parser.error("--apply requires --database.")

    from dotenv import load_dotenv

    load_dotenv(args.env_file, override=False)
    url = os.environ.get("DATABASE_URL")
    if not url:
        parser.error("Set DATABASE_URL before running migrations.")

    engine = None
    try:
        engine = create_engine(url, hide_parameters=True)
        migrate(
            engine,
            apply=args.apply,
            database=args.database,
            backup_directory=args.backup_directory,
            skip_backup=args.skip_backup,
        )
        return 0
    except MigrationError as error:
        print(f"Migration failed: {error}")
        return 1
    except (SQLAlchemyError, OSError, ValueError) as error:
        print(f"Migration failed ({type(error).__name__}). Check the database settings.")
        return 1
    except Exception as error:
        # pyodbc errors raised by a raw cursor are not wrapped by SQLAlchemy.
        import pyodbc

        if not isinstance(error, pyodbc.Error):
            raise
        state = str(error.args[0]) if error.args else "unknown"
        print(
            f"Database migration failed (SQLSTATE {state}). Check SQL Server and rerun the preview."
        )
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
