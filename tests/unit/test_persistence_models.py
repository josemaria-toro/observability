"""Unit tests of the tables: keys, indexes, types and names."""

from sqlalchemy import DateTime
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

from observability.adapters.outbound.persistence.models.database_model import DatabaseModel
from observability.adapters.outbound.persistence.models.log_batch_model import LogBatchModel
from observability.adapters.outbound.persistence.models.log_model import LogModel


def table_ddl(model: type[DatabaseModel]) -> str:
    return str(CreateTable(model.__table__).compile(dialect=postgresql.dialect()))  # type: ignore[attr-defined]


def test_the_key_of_the_batches_is_the_identifier_of_the_message() -> None:
    assert [column.name for column in LogBatchModel.__table__.primary_key.columns] == ["id"]


def test_the_key_of_the_logs_includes_the_creation_moment_to_allow_partitioning() -> None:
    assert [column.name for column in LogModel.__table__.primary_key.columns] == [
        "id",
        "created_at",
    ]


def test_every_table_has_an_identifier_and_the_audit_dates() -> None:
    for model in (LogBatchModel, LogModel):
        assert {"id", "created_at", "updated_at"} <= set(model.__table__.columns.keys())


def test_every_date_keeps_its_time_zone() -> None:
    for model in (LogBatchModel, LogModel):
        for column in model.__table__.columns:
            if isinstance(column.type, DateTime):
                assert column.type.timezone, f"{model.__tablename__}.{column.name}"


def test_the_indexes_of_the_logs() -> None:
    indexes = {index.name: index for index in LogModel.__table__.indexes}

    assert set(indexes) == {
        "ix_logs_created_at",
        "ix_logs_application_environment_timestamp",
        "ix_logs_trace_id_timestamp",
    }
    assert [c.name for c in indexes["ix_logs_application_environment_timestamp"].columns] == [
        "application",
        "environment",
        "timestamp",
    ]
    partial = str(
        CreateIndex(indexes["ix_logs_trace_id_timestamp"]).compile(dialect=postgresql.dialect())
    )
    assert "WHERE trace_id IS NOT NULL" in partial


def test_the_moment_of_storage_is_indexed_to_delete_by_age() -> None:
    for model, name in (
        (LogModel, "ix_logs_created_at"),
        (LogBatchModel, "ix_log_batches_created_at"),
    ):
        (index,) = (i for i in model.__table__.indexes if i.name == name)
        assert [c.name for c in index.columns] == ["created_at"]


def test_the_batches_have_no_other_index_besides_their_key() -> None:
    assert [i.name for i in LogBatchModel.__table__.indexes] == ["ix_log_batches_created_at"]


def test_the_logs_refer_to_their_batch() -> None:
    (foreign_key,) = LogModel.__table__.foreign_keys

    assert foreign_key.column.table.name == "log_batches"
    assert "CONSTRAINT fk_logs_batch_id_log_batches FOREIGN KEY" in table_ddl(LogModel)


def test_a_batch_has_at_least_one_log() -> None:
    assert "CHECK (total_logs >= 1)" in table_ddl(LogBatchModel)


def test_the_origin_ip_is_an_inet_and_the_attributes_are_jsonb() -> None:
    ddl = table_ddl(LogModel)

    assert "origin_ip INET" in ddl
    assert "attributes JSONB NOT NULL" in ddl
    assert "origin_ip INET NOT NULL" not in ddl
