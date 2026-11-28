#!/usr/bin/env bash
# Generates the Python message classes of the gRPC contract into observability/ingestion/v1/.
# The generated files are committed: run this script again after changing a .proto file.
set -euo pipefail

cd "$(dirname "$0")/.."
uv run python -m grpc_tools.protoc \
  --proto_path=proto \
  --python_out=. \
  --pyi_out=. \
  proto/observability/ingestion/v1/log_ingestion.proto
