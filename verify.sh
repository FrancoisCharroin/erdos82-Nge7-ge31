#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

echo "=== 1. Pure Python Discrete Verification ==="
python3 verify_exact_pure.py witness_ge7_n30.g6 7
python3 verify_exact_pure.py bonus/witnesses_ge7_n29.g6 7
python3 verify_exact_pure.py bonus/witnesses_ge6_n20.g6 6

echo "=== 2. Standalone C99 Discrete Verification ==="
if command -v gcc >/dev/null 2>&1; then
  gcc -O3 -std=c99 -Wall -Wextra -Werror verify_standalone.c -o verify
  ./verify witness_ge7_n30.g6 7
  ./verify bonus/witnesses_ge7_n29.g6 7
  ./verify bonus/witnesses_ge6_n20.g6 6
  rm -f verify
else
  echo "gcc not found; skipping C99 compile."
fi

echo "=== 3. DIMACS CNF Export + Optional SAT/DRAT + HiGHS MILP ==="
python3 verify_sat.py witness_ge7_n30.g6 7 cnf
if command -v cadical >/dev/null 2>&1 && command -v drat-trim >/dev/null 2>&1; then
  mkdir -p proofs
  for f in cnf/ge7_n30_r*.cnf; do
    base=$(basename "$f" .cnf)
    set +e
    cadical "$f" "proofs/${base}.drat" >/dev/null
    rc=$?
    set -e
    if [ "$rc" -ne 20 ]; then
      echo "ERROR: $f did not return UNSAT (rc=$rc)"
      exit 1
    fi
    drat-trim "$f" "proofs/${base}.drat" >/dev/null
  done
  echo "DRAT_CERTIFIED: 30/30 UNSAT proofs verified with drat-trim"
fi

echo "=== 4. SHA-256 Integrity Check ==="
sha256sum -c SHA256SUMS.txt
