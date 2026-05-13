#!/usr/bin/env bash
# Download the Vanilla Framework CSS distribution from Canonical's CDN
# and vendor it into the web static directory.
#
# Usage: ./scripts/fetch-vanilla.sh [version]
#
# The default version can be overridden by the CSAT_VANILLA_VERSION env var
# or passed as the first argument. Browse available versions at
# https://vanillaframework.io/docs.

set -euo pipefail

VERSION="${1:-${CSAT_VANILLA_VERSION:-4.18.0}}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR="${SCRIPT_DIR}/../csat_analyzer/web/static"
TARGET_FILE="${TARGET_DIR}/vanilla.min.css"
URL="https://assets.ubuntu.com/v1/vanilla-framework-version-${VERSION}.min.css"

mkdir -p "${TARGET_DIR}"

echo "Fetching Vanilla Framework ${VERSION}"
echo "  from: ${URL}"
echo "  to:   ${TARGET_FILE}"

curl -fsSL -o "${TARGET_FILE}" "${URL}"

echo "Done. $(wc -c < "${TARGET_FILE}") bytes written."
