"""The committed message classes of the gRPC contracts match the .proto files."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]
PROTO_FOLDER = ROOT / "proto" / "observability" / "ingestion" / "v1"
GENERATED_FOLDER = "observability/ingestion/v1"


def test_the_generated_messages_are_up_to_date(tmp_path: Path) -> None:
    protos = sorted(PROTO_FOLDER.glob("*.proto"))
    command = [
        sys.executable,
        "-m",
        "grpc_tools.protoc",
        "--proto_path=proto",
        f"--python_out={tmp_path}",
        f"--pyi_out={tmp_path}",
        *(str(proto.relative_to(ROOT)) for proto in protos),
    ]

    subprocess.run(command, cwd=ROOT, check=True)  # noqa: S603 - fixed command built from constants

    for proto in protos:
        for suffix in ("_pb2.py", "_pb2.pyi"):
            name = f"{GENERATED_FOLDER}/{proto.stem}{suffix}"
            assert (tmp_path / name).read_bytes() == (ROOT / name).read_bytes(), (
                f"{name} is outdated: run scripts/generate-grpc-messages.sh"
            )


def test_every_contract_has_its_copy_in_the_api_documents() -> None:
    for proto in PROTO_FOLDER.glob("*.proto"):
        copy = ROOT / "docs" / "api" / f"{proto.stem.replace('_', '-')}-v1.proto"
        assert copy.read_bytes() == proto.read_bytes(), (
            f"{copy.name} is outdated: run scripts/generate-api-spec.sh"
        )
