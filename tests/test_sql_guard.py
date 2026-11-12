"""test_sql_guard.py — Hardened read-only SQL guard for the NL-to-SQL tool."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.jira_ai.api.services import llm


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM issues WHERE status = 'To Do'",
        "SELECT team, COUNT(*) FROM issues WHERE status_category = 'In Progress' GROUP BY team",
        "WITH s AS (SELECT sprint, COUNT(*) c FROM issues GROUP BY sprint) SELECT * FROM s",
    ],
)
def test_legitimate_queries_allowed(sql):
    assert llm._is_safe(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT pg_read_binary_file('/etc/passwd')",
        "SELECT pg_terminate_backend(1)",
        "SELECT lo_import('/etc/passwd')",
        "SELECT set_config('statement_timeout', '0', false)",
        "SELECT current_setting('server_version')",
        "SELECT * FROM issues FOR UPDATE",
        "SELECT * FROM issues FOR SHARE",
        "SELECT * FROM issues; SELECT 1",
        "DELETE FROM issues",
        "",
        None,
    ],
)
def test_dangerous_queries_blocked(sql):
    assert not llm._is_safe(sql)


def test_guards_skipped_on_sqlite_and_do_not_raise():
    session = sessionmaker(bind=create_engine("sqlite:///:memory:"))()
    llm._apply_readonly_guards(session)  # no-op on non-Postgres
    session.close()


def test_guards_fail_closed_on_postgres():
    class _Dialect:
        name = "postgresql"

    class _Bind:
        dialect = _Dialect()

    class _BrokenDb:
        def get_bind(self):
            return _Bind()

        def execute(self, *_a, **_k):
            raise RuntimeError("cannot set read only")

    with pytest.raises(RuntimeError):
        llm._apply_readonly_guards(_BrokenDb())
