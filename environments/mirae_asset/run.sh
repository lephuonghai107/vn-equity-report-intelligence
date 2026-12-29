#!/usr/bin/env bash
# Chạy crawl riêng nguồn này; tham số truyền thẳng cho lệnh crawl.
set -euo pipefail
cd "$(dirname "$0")/../.."
exec python3 -m report_intel.cli crawl --source mirae_asset "$@"
