#!/bin/bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
IMAGE="harbor.somenergia.coop/erp/csv-cups-app"

usage() {
    echo "Usage: $0 testing <PR-number> | release <X.Y.Z>"
}

if [[ "${1:-}" == "--help" && $# -eq 1 ]]; then
    usage
    exit 0
fi
if [[ $# -ne 2 ]]; then
    usage >&2
    exit 1
fi

MODE="$1"
VALUE="$2"
BUILD_ARGS=()
case "$MODE" in
testing)
    if [[ ! "$VALUE" =~ ^[1-9][0-9]*$ ]]; then
        echo "Invalid PR number '$VALUE'. Expected a positive integer." >&2
        exit 1
    fi
    WORKTREE_STATUS="$(git -C "$SCRIPT_DIR" status --porcelain --untracked-files=normal)"
    if [[ -n "$WORKTREE_STATUS" ]]; then
        echo "Testing publication requires a clean working tree, including untracked files. Commit the intended changes first." >&2
        exit 1
    fi
    REVISION="$(git -C "$SCRIPT_DIR" rev-parse HEAD)"
    TAG="pr-${VALUE}-$(git -C "$SCRIPT_DIR" rev-parse --short=12 HEAD)"
    ALIAS="testing"
    BUILD_ARGS+=(--label "org.opencontainers.image.revision=$REVISION")
    ;;
release)
    if [[ ! "$VALUE" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
        echo "Invalid version '$VALUE'. Expected format: X.Y.Z" >&2
        exit 1
    fi
    TAG="$VALUE"
    ALIAS="latest"
    ;;
*)
    usage >&2
    exit 1
    ;;
esac

if [[ "$MODE" == "release" ]]; then
    python3 - <<'PY' "$SCRIPT_DIR" "$VALUE"
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
version = sys.argv[2]

targets = {
    root / "app/settings.py": (
        r'app_version = os\.getenv\("APP_VERSION", "[^"]+"\)',
        f'app_version = os.getenv("APP_VERSION", "{version}")',
    ),
    root / "README.md": (
        r'\| `APP_VERSION` \| `[^`]+` \|',
        f'| `APP_VERSION` | `{version}` |',
    ),
}

for path, (pattern, replacement) in targets.items():
    content = path.read_text()
    updated, count = re.subn(pattern, replacement, content, count=1)
    if count != 1:
        raise SystemExit(f"Could not update version in {path}")
    path.write_text(updated)
PY
fi

docker build "${BUILD_ARGS[@]}" --tag "$IMAGE:$TAG" "$SCRIPT_DIR"
docker push "$IMAGE:$TAG"
# Move the environment alias only after its revision/version has been published.
docker tag "$IMAGE:$TAG" "$IMAGE:$ALIAS"
docker push "$IMAGE:$ALIAS"
echo "Published $IMAGE:$TAG and $IMAGE:$ALIAS (digests shown in Docker push output)."
