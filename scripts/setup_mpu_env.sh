#!/usr/bin/env bash
# Stage 1/3 helper: bootstrap Python virtual environment on Arduino UNO Q Debian Linux MPU
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MPU_DIR="${REPO_ROOT}/mpu_linux"
VENV_DIR="${MPU_DIR}/.venv"

echo "[setup] Bootstrapping SAM Turret v1 MPU environment in ${VENV_DIR}"

python3 -m venv "${VENV_DIR}"
# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"

python3 -m pip install --upgrade pip
python3 -m pip install -r "${MPU_DIR}/requirements.txt"

echo "[setup] Done. Activate with: source ${VENV_DIR}/bin/activate"
echo "[setup] Dry-run HUD check: PYTHONPATH=${MPU_DIR}/src python3 -m sam_turret_mpu.main --source 0 --dry-run --hud"
