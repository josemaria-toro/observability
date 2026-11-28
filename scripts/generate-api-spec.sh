#!/usr/bin/env bash
# Regenerates the specification of the exposed interfaces under docs/api from the code.
# The gRPC contract is the .proto file in proto/: docs/api holds the copy that readers see.
# The CI runs this script and fails if docs/api differs from what it produces.
set -euo pipefail

cd "$(dirname "$0")/.."
cp proto/observability/ingestion/v1/log_ingestion.proto docs/api/log-ingestion-v1.proto
