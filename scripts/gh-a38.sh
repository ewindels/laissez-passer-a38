#!/usr/bin/env bash
# Exécute `gh` sur ewindels/laissez-passer-a38 avec le compte `ewindels`,
# sans modifier le compte actif global de `gh`.
set -euo pipefail

export GH_TOKEN="$(gh auth token -u ewindels)"
export GH_REPO="ewindels/laissez-passer-a38"

exec gh "$@"
