#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
BUILD_DIR="${SCRIPT_DIR}/build"
SEED="${SEED:-20261129}"
VERILATOR_BIN="${VERILATOR_BIN:-verilator}"

mkdir -p "${BUILD_DIR}"

echo "[1/3] Compiling and running gen_vectors (seed=${SEED})..."
g++ -O2 -std=c++17 -Wall -Wextra -I"${REPO_ROOT}/l1/include" \
    "${REPO_ROOT}/fpga/zynq_mini/tools/gen_vectors.cpp" \
    -o "${BUILD_DIR}/gen_vectors"
"${BUILD_DIR}/gen_vectors" "${SEED}" "${BUILD_DIR}"

if ! command -v "${VERILATOR_BIN}" >/dev/null 2>&1; then
    echo "ERROR: '${VERILATOR_BIN}' not found in PATH." >&2
    echo "Verilator >= 5.0 (with --timing --binary) is required in WSL, or run Vivado xsim on Windows." >&2
    exit 2
fi

VER_MAJOR="$("${VERILATOR_BIN}" --version | awk '{print $2}' | cut -d. -f1)"
if [ "${VER_MAJOR}" -lt 5 ]; then
    echo "ERROR: Verilator >= 5.0 required (found: $("${VERILATOR_BIN}" --version))." >&2
    exit 2
fi

echo "[2/3] Building Verilator simulation..."
cd "${REPO_ROOT}"
"${VERILATOR_BIN}" --timing --binary --assert -Wno-TIMESCALEMOD \
    -Irtl/mac_f_mo -Ifpga/zynq_mini/sim/build \
    --top-module tb_posit_mac_axi \
    -Mdir "${BUILD_DIR}/obj_dir" \
    -f fpga/zynq_mini/rtl/posit_mac_axi.f \
    fpga/zynq_mini/sim/tb_posit_mac_axi.sv

echo "[3/3] Running tb_posit_mac_axi..."
SIM_LOG="$("${BUILD_DIR}/obj_dir/Vtb_posit_mac_axi" +HEX="${BUILD_DIR}/test_vectors.hex" | tee /dev/stderr)"

if ! grep -q "SIM_SUMMARY .*total_fail=0" <<<"${SIM_LOG}"; then
    echo "FAIL: simulation reported failures." >&2
    exit 1
fi
echo "PASS: all simulation tests passed."
