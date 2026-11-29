"""Unit tests of the migrations, without a database: the SQL they generate."""

import io
import re
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

from observability.adapters.outbound.persistence.models.log_batch_model import LogBatchModel
from observability.adapters.outbound.persistence.models.log_model import LogModel

ROOT = Path(__file__).parents[2]
GRANTS = ROOT / "deploy" / "postgres" / "grants.sql"
RETENTION_GRANTS = ROOT / "deploy" / "postgres" / "retention_grants.sql"


def make_config(output: io.StringIO) -> Config:
    config = Config(output_buffer=output)
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", "postgresql+asyncpg://localhost/offline")
    return config


def without_spaces(text: str) -> str:
    return "".join(text.split())


def test_there_is_a_single_head() -> None:
    script = ScriptDirectory.from_config(make_config(io.StringIO()))

    assert len(script.get_heads()) == 1


def test_the_migration_creates_what_the_models_describe() -> None:
    output = io.StringIO()
    command.upgrade(make_config(output), "head", sql=True)
    sql = without_spaces(output.getvalue())

    dialect = postgresql.dialect()
    for model in (LogBatchModel, LogModel):
        table = model.__table__  # type: ignore[attr-defined]
        assert without_spaces(str(CreateTable(table).compile(dialect=dialect))) in sql
        for index in table.indexes:
            assert without_spaces(str(CreateIndex(index).compile(dialect=dialect))) in sql


def test_the_downgrade_removes_the_tables() -> None:
    output = io.StringIO()

    command.downgrade(make_config(output), "head:base", sql=True)

    assert "DROPINDEXix_logs_created_at;" in without_spaces(output.getvalue())
    assert "DROPTABLElogs;" in without_spaces(output.getvalue())
    assert "DROPTABLElog_batches;" in without_spaces(output.getvalue())


def test_the_grants_file_only_gives_the_privilege_to_insert() -> None:
    statements = [
        line
        for line in GRANTS.read_text(encoding="utf-8").splitlines()
        if not line.startswith("--")
    ]
    grants = " ".join(statements)

    assert re.findall(r"GRANT\s+(\w+)", grants) == ["USAGE", "INSERT"]
    for forbidden in ("SELECT", "UPDATE", "DELETE", "ALL", "TRUNCATE", "REFERENCES"):
        assert forbidden not in grants.upper().replace("INSERT", "")


def test_the_grants_file_takes_the_role_as_a_variable() -> None:
    assert ':"execution_role"' in GRANTS.read_text(encoding="utf-8")


def test_the_retention_grants_only_give_the_privileges_to_delete_and_to_read_the_filters() -> None:
    statements = [
        line
        for line in RETENTION_GRANTS.read_text(encoding="utf-8").splitlines()
        if not line.startswith("--")
    ]
    grants = " ".join(statements)

    assert re.findall(r"GRANT\s+(\w+)", grants) == ["USAGE", "SELECT", "SELECT"]
    assert grants.count("SELECT (id, created_at), DELETE") == 2
    for forbidden in ("INSERT", "UPDATE", "ALL", "TRUNCATE", "REFERENCES"):
        assert forbidden not in grants.upper()


def test_the_retention_grants_take_the_role_as_a_variable() -> None:
    assert ':"retention_role"' in RETENTION_GRANTS.read_text(encoding="utf-8")
