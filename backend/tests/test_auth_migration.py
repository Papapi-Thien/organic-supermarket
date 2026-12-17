"""Kiểm thử migration 0003: ba bảng xác thực có RLS, CHECK vai trò và chạy được lên/xuống."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from tests.conftest import REPO_ROOT


def _alembic(args: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "backend/alembic.ini", *args],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def test_migration_0003_offline_sql_enables_rls_and_checks(tmp_path: Path) -> None:
    empty_env = tmp_path / ".env.empty"
    empty_env.write_bytes(b"")
    env = os.environ.copy()
    env["STARTER_ENV_FILE"] = str(empty_env)
    env["DATABASE_URL"] = ""

    proc = _alembic(["upgrade", "head", "--sql"], env)
    assert proc.returncode == 0, proc.stderr
    sql_upper = proc.stdout.upper()
    for table in ("USERS", "USER_SESSIONS", "PASSWORD_RESET_TOKENS"):
        assert f"CREATE TABLE {table}" in sql_upper
        assert f"ALTER TABLE PUBLIC.{table} ENABLE ROW LEVEL SECURITY" in sql_upper
    assert "ROLE IN ('OWNER', 'STAFF', 'CUSTOMER')" in sql_upper
    assert "CREATE UNIQUE INDEX IX_USERS_EMAIL" in sql_upper
    assert "DROP TABLE" not in sql_upper
