from contextlib import contextmanager
from unittest.mock import Mock

from MatchCV.Infrastructure.Repositories.SqlServerDataRetentionRepository import (
    SqlServerDataRetentionRepository,
)


class FakeCursor:
    def __init__(self, row):
        self.row = row
        self.sql = None
        self.parameters = ()
        self.closed = False

    def execute(self, sql, *parameters):
        self.sql = sql
        self.parameters = parameters

    def fetchone(self):
        return self.row

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self, row):
        self.fake_cursor = FakeCursor(row)
        self.rollback = Mock()
        self.commit = Mock()

    def cursor(self):
        return self.fake_cursor


class FakeDatabaseConnection:
    def __init__(self, row):
        self.fake_connection = FakeConnection(row)

    @contextmanager
    def connection(self):
        yield self.fake_connection


def test_purge_expired_data_uses_documented_cutoffs_and_terminal_states():
    database = FakeDatabaseConnection((2, 3, 4))
    repository = SqlServerDataRetentionRepository(database)

    result = repository.purge_expired_data()

    assert result.analyses_deleted == 2
    assert result.queue_rows_deleted == 3
    assert result.tokens_deleted == 4
    sql = database.fake_connection.fake_cursor.sql
    assert "DATEADD(MONTH, -12" in sql
    assert "DATEADD(DAY, -30" in sql
    assert "DATEADD(HOUR, -24" in sql
    assert "N'PENDING'" not in sql
    assert "N'PROCESSING'" not in sql
    assert database.fake_connection.fake_cursor.closed


def test_delete_user_account_only_targets_user_role_and_binds_all_ids():
    database = FakeDatabaseConnection((1,))
    repository = SqlServerDataRetentionRepository(database)

    assert repository.delete_user_account("user-id") is True

    cursor = database.fake_connection.fake_cursor
    assert cursor.parameters == ("user-id",) * 7
    assert "role <> N'USER'" in cursor.sql
    assert "role = N'USER'" in cursor.sql
    assert database.fake_connection.fake_cursor.closed


def test_delete_user_account_returns_false_when_account_is_not_eligible():
    database = FakeDatabaseConnection((0,))
    repository = SqlServerDataRetentionRepository(database)

    assert repository.delete_user_account("admin-id") is False
    assert database.fake_connection.fake_cursor.closed
