# Witness for $N_{\ge 7} \ge 31$ ($F(30) \le 6$) — Erdős #82

This repository provides a self-contained, zero-trust verification package for an explicit **30-vertex, 220-edge** simple undirected graph $G_{30}$ containing **no induced regular subgraph of order $\ge 7$**, establishing the lower bound:

$$N_{\ge 7} \ge 31 \qquad (F(30) \le 6)$$

improving the $N_{\ge 7} \ge 30$ bound of Dyson and McKay (2026) and OEIS `A394563`.

---

## 1. Graph6 Representation (`witness_ge7_n30.g6`)

```text
]sJS__YdGAWA??McAAfec`yUp~Zk|[_svUSLmXQmk}]cOGBk^vi{tIiR|m~tpuv~lgV~sQYLYw
```

Also included in `bonus/`:
- `bonus/witnesses_ge7_n29.g6`: 8 mutually non-isomorphic, non-complementary 29-vertex graphs avoiding regular induced subgraphs of order $\ge 7$.
- `bonus/witnesses_ge6_n20.g6`: 2 non-isomorphic 20-vertex graphs avoiding regular induced subgraphs of order $\ge 6$ ($N_{\ge 6} \ge 21$).

---

## 2. Exact Graph Invariants ($G_{30}$)

| Property | Value |
|---|---|
| Order $n$ | `30` |
| Edges $m$ | `220` (density `50.57%`) |
| Sorted degree sequence | `[6, 6, 8, 8, 8, 9, 10, 10, 11, 12, 12, 14, 14, 14, 14, 15, 15, 16, 17, 17, 19, 19, 19, 20, 20, 20, 21, 22, 22, 22]` |
| Clique number $\omega(G_{30})$ | `6` (e.g., `{0, 2, 15, 17, 24, 28}`) |
| Independence number $\alpha(G_{30})$ | `6` |
| Chromatic number $\chi(G_{30})$ | `7` |
| Max order of an induced regular subgraph $F(G_{30})$ | `6` (`2365` of order 6, e.g., `{0, 1, 3, 5, 18, 25}` which is 4-regular; `0` of order $\ge 7$) |

---

## 3. One-Command Verification

### Pure Python (zero external dependencies)
```bash
python3 verify_exact_pure.py witness_ge7_n30.g6 7
python3 verify_exact_pure.py bonus/witnesses_ge7_n29.g6 7
python3 verify_exact_pure.py bonus/witnesses_ge6_n20.g6 6
```

### Full Suite: Invariants + Pure Python + SAT (CaDiCaL) + Unpruned HiGHS MILP + 8 Positive Traps + SHA-256
```bash
pip install numpy scipy python-sat
python3 verify_sat.py witness_ge7_n30.g6 7 cnf --require-sat
python3 verify_all.py --require-sat
```

### Standalone C99 + Shell Verification (`verify.sh`)
```bash
gcc -O3 -std=c99 -Wall -Wextra -Werror verify_standalone.c -o verify
./verify witness_ge7_n30.g6 7
./verify.sh
```

`verify_sat.py` encodes exact pure-Boolean Sinz sequential-counter DIMACS CNF instances for all $r \in \{0, \dots, 29\}$ (`cnf/ge7_n30_r00.cnf .. ge7_n30_r29.cnf`), checks `UNSAT` for every $r$ with a CDCL SAT solver (e.g. CaDiCaL via `python-sat`), and cross-checks unpruned HiGHS binary MILP infeasibility (`status == 2`) across all $r \in \{0, \dots, 29\}$. Automated GitHub Actions CI (`.github/workflows/verify.yml`) runs all checks (C99 `-Werror`, Pure Python, CaDiCaL 30/30 `UNSAT`, HiGHS 30/30 `INFEASIBLE`, 8-trap negative-detection audit, and `sha256sum -c SHA256SUMS.txt`) on Ubuntu on every push.

---

## 4. References

- P. Erdős, S. Fajtlowicz, and W. Staton, *Degree sequences in triangle-free graphs*, Discrete Math. **92** (1991), 85–88 (Erdős Problem #82, posed 1988).
- P.W. Dyson and B. D. McKay, *Induced regular subgraphs* (2026), [arXiv:2604.08215](https://arxiv.org/abs/2604.08215).
- A.F. Ramos, D.B. Hulak, and R. de Queiroz, *On regular induced subgraphs* (Dec. 2026).
- OEIS [A394563](https://oeis.org/A394563) ($N_{\ge k}$, least $n$ forcing an induced regular subgraph of order $\ge k$).
- OEIS [A390257](https://oeis.org/A390257) ($F(n)$, largest $k$ forced in every graph on $n$ vertices).
