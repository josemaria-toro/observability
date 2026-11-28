"""The committed message classes of the gRPC contract match the .proto file."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]
PROTO = "proto/observability/ingestion/v1/log_ingestion.proto"
GENERATED = [
    "observability/ingestion/v1/log_ingestion_pb2.py",
    "observability/ingestion/v1/log_ingestion_pb2.pyi",
]


def test_the_generated_messages_are_up_to_date(tmp_path: Path) -> None:
    command = [
        sys.executable,
        "-m",
        "grpc_tools.protoc",
        "--proto_path=proto",
        f"--python_out={tmp_path}",
        f"--pyi_out={tmp_path}",
        PROTO,
    ]

    subprocess.run(command, cwd=ROOT, check=True)  # noqa: S603 - fixed command built from constants

    for name in GENERATED:
        assert (tmp_path / name).read_bytes() == (ROOT / name).read_bytes(), (
            f"{name} is outdated: run scripts/generate-grpc-messages.sh"
        )
