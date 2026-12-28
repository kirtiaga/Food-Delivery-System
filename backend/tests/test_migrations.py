import pytest
from sqlalchemy import create_engine

from backend import migrate


def applied_through(migrations, last):
    return {version: path.stem for version, path in migrations.items() if version <= last}


def test_repository_migrations_are_complete_and_split_into_batches():
    migrations = migrate.discover()
    assert list(migrations) == list(range(1, 18))
    for path in migrations.values():
        batches = migrate.split_batches(path.read_text(encoding="utf-8-sig"))
        assert batches
        assert all(
            not any(line.strip().upper() == "GO" for line in batch.splitlines())
            for batch in batches
        )
    assert migrate.plan(migrations, {}) == list(migrations.values())
    assert migrate.plan(migrations, applied_through(migrations, 17)) == []


def test_plan_applies_earlier_missing_migration_before_later_one():
    migrations = migrate.discover()
    applied = applied_through(migrations, 13)
    applied[15] = migrations[15].stem
    assert [path.name[:3] for path in migrate.plan(migrations, applied)] == ["014", "016", "017"]


def test_legacy_cart_database_uses_compatibility_migration():
    migrations = migrate.discover()
    applied = applied_through(migrations, 5)
    applied[5] = "005_customer_carts"
    pending = [int(path.name[:3]) for path in migrate.plan(migrations, applied)]
    assert pending == list(range(8, 18))


@pytest.mark.parametrize(
    "applied",
    [{99: "099_future"}, {1: "001_different"}],
)
def test_unknown_or_mismatched_migrations_are_rejected(applied):
    with pytest.raises(migrate.MigrationError):
        migrate.plan(migrate.discover(), applied)


@pytest.mark.parametrize(
    "names",
    [
        [],
        ["002_second.sql"],
        ["001_first.sql", "001_duplicate.sql"],
        ["001_first.sql", "003_third.sql"],
        ["invalid.sql"],
    ],
)
def test_invalid_migration_files_are_rejected(tmp_path, names):
    for name in names:
        (tmp_path / name).write_text("SELECT 1;", encoding="utf-8")
    with pytest.raises(migrate.MigrationError):
        migrate.discover(tmp_path)


def test_batch_separator_supports_case_and_comments():
    script = "SELECT 'GO';\n go -- next\nSELECT 2;\nGO\n"
    assert migrate.split_batches(script) == ["SELECT 'GO';", "SELECT 2;"]


def test_migration_runner_requires_sql_server_and_confirmation():
    engine = create_engine("sqlite://")
    try:
        with pytest.raises(migrate.MigrationError, match="SQL Server"):
            migrate.migrate(engine)
    finally:
        engine.dispose()
    with pytest.raises(SystemExit) as error:
        migrate.main(["--apply"])
    assert error.value.code == 2


class FakeCursor:
    def __init__(self):
        self.calls = []
        self.description = None

    def execute(self, statement, *parameters):
        self.calls.append((statement, parameters))

    def nextset(self):
        return False


@pytest.mark.parametrize(
    ("directory", "separator"),
    [("C:\\Backups", "\\"), ("/var/opt/mssql/backup", "/")],
)
def test_backup_is_verified_and_database_name_is_quoted(directory, separator):
    cursor = FakeCursor()
    path = migrate.backup_database(cursor, "Food]Delivery", directory)
    assert path.startswith(directory + separator)
    assert cursor.calls[0][0].startswith("BACKUP DATABASE [Food]]Delivery]")
    assert "COPY_ONLY" in cursor.calls[0][0]
    assert cursor.calls[0][1] == (path,)
    assert cursor.calls[1][0].startswith("RESTORE VERIFYONLY")
