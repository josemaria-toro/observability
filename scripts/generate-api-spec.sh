#!/usr/bin/env bash
# Regenerates the specification of the exposed interfaces under docs/api from the code.
# The gRPC contracts are the .proto files in proto/: docs/api holds the copies that readers see, with
# the underscores of the name changed to hyphens and the version at the end (log_ingestion.proto is
# log-ingestion-v1.proto).
# The CI runs this script and fails if docs/api differs from what it produces.
set -euo pipefail

cd "$(dirname "$0")/.."
for proto in proto/observability/ingestion/v1/*.proto; do
  name="$(basename "$proto" .proto)"
  cp "$proto" "docs/api/${name//_/-}-v1.proto"
done
