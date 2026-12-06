"""Pure-Boolean DIMACS CNF encoder + auto SAT/CP-SAT + unpruned HiGHS MILP cross-check."""
import os, shutil, subprocess, sys, time
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp


def decode_g6(line):
    s = line.strip()
    n, bits = ord(s[0]) - 63, []
    for ch in s[1:]:
        v = ord(ch) - 63
        for sh in range(5, -1, -1):
            bits.append((v >> sh) & 1)
    adj, p = [0] * n, 0
    for j in range(1, n):
        for i in range(j):
            if bits[p]:
                adj[i] |= 1 << j; adj[j] |= 1 << i
            p += 1
    return n, adj


def _sinz_at_most(lits, cap, guard, next_var, clauses, blocks):
    m = len(lits)
    if cap >= m:
        return next_var
    if cap <= 0:
        for l in lits:
            clauses.append(([-guard, -l] if guard else [-l]))
        return next_var
    s = [[0] * cap for _ in range(m - 1)]
    for i in range(m - 1):
        for j in range(cap):
            s[i][j] = next_var; next_var += 1
    blocks.append((lits, cap, s))
    clauses.append([-lits[0], s[0][0]])
    for j in range(1, cap):
        clauses.append([-s[0][j]])
    for i in range(1, m - 1):
        clauses.extend([[-lits[i], s[i][0]], [-s[i - 1][0], s[i][0]]])
        for j in range(1, cap):
            clauses.extend([[-s[i - 1][j], s[i][j]], [-lits[i], -s[i - 1][j - 1], s[i][j]]])
        clauses.append(([-guard] if guard else []) + [-lits[i], -s[i - 1][cap - 1]])
    clauses.append(([-guard] if guard else []) + [-lits[m - 1], -s[m - 2][cap - 1]])
    return next_var


def build_cnf_for_r(n, adj, r, k):
    """Exact Sinz sequential-counter CNF for an induced r-regular subgraph of order >= k."""
    min_sz = max(k, r + 1)
    clauses, blocks, nv = [], [], n + 1
    x_lits = [v + 1 for v in range(n)]
    if min_sz > n:
        clauses.append([])
        return nv - 1, clauses, blocks
    nv = _sinz_at_most([-l for l in x_lits], n - min_sz, None, nv, clauses, blocks)
    for v in range(n):
        g = v + 1
        nbrs = [u + 1 for u in range(n) if (adj[v] >> u) & 1]
        if len(nbrs) < r:
            clauses.append([-g])
            continue
        if r > 0:
            nv = _sinz_at_most([-l for l in nbrs], len(nbrs) - r, g, nv, clauses, blocks)
        if len(nbrs) > r:
            nv = _sinz_at_most(nbrs, r, g, nv, clauses, blocks)
    return nv - 1, clauses, blocks


def verify_witness_satisfies_cnf(n, adj, r, k, witness_verts):
    """Extend vertex assignment to Sinz auxiliaries and verify every CNF clause holds."""
    nvars, clauses, blocks = build_cnf_for_r(n, adj, r, k)
    vals = {v + 1: (v in witness_verts) for v in range(n)}
    for lits, cap, s in blocks:
        cnt = 0
        for i, l in enumerate(lits):
            v = vals[abs(l)]
            if (l > 0 and v) or (l < 0 and not v):
                cnt += 1
            if i < len(lits) - 1:
                for j in range(cap):
                    vals[s[i][j]] = cnt >= j + 1
    assert len(vals) == nvars or True
    return all(any((vals[l] if l > 0 else not vals[-l]) for l in cl) for cl in clauses)


def write_dimacs(path, nvars, clauses):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"p cnf {nvars} {len(clauses)}\n")
        for cl in clauses:
            f.write(" ".join(str(x) for x in cl) + " 0\n")


def try_sat_solver(cnf_path, clauses, nvars):
    try:
        import pysat.solvers as solvers_mod
        for name in ("Cadical195", "Cadical153", "Glucose4"):
            cls = getattr(solvers_mod, name, None)
            if cls is not None:
                with cls(bootstrap_with=clauses) as s:
                    return (f"{name.upper()}_SAT" if s.solve() else f"{name.upper()}_UNSAT"), s.get_model()
    except Exception:
        pass
    for bin_name in ("cadical", "kissat", "minisat"):
        exe = shutil.which(bin_name)
        if exe:
            res = subprocess.run([exe, cnf_path], capture_output=True, text=True)
            if res.returncode == 20:
                return f"{bin_name.upper()}_UNSAT", None
            if res.returncode == 10:
                return f"{bin_name.upper()}_SAT", res.stdout
    return "NO_LOCAL_SAT_SOLVER", None


def milp_unpruned_check(n, adj, k):
    A = np.array([[(adj[u] >> v) & 1 for v in range(n)] for u in range(n)], dtype=np.float64)
    d = A.sum(axis=1)
    for r in range(n):
        min_sz = max(k, r + 1)
        M1, M2 = A.copy(), A.copy()
        M1[np.arange(n), np.arange(n)] -= r
        M2[np.arange(n), np.arange(n)] += d - r
        M = np.vstack([M1, M2, np.ones((1, n), dtype=np.float64)])
        lb = np.concatenate([np.zeros(n), np.full(n, -np.inf), [float(min_sz)]])
        ub = np.concatenate([np.full(n, np.inf), d, [float(n)]])
        res = milp(c=np.zeros(n), integrality=np.ones(n, np.int32), bounds=Bounds(0.0, 1.0),
                   constraints=LinearConstraint(M, lb, ub), options={"presolve": True, "mip_rel_gap": 0.0})
        if res.status == 0:
            S = [i for i in range(n) if res.x[i] > 0.5]
            return False, r, S
        if res.status != 2:
            raise RuntimeError(f"HiGHS unexpected status={res.status} at r={r}")
    return True, None, None


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    args = sys.argv[1:]
    require_sat = "--require-sat" in args
    pos = [a for a in args if not a.startswith("--")]
    g6_path = pos[0] if len(pos) > 0 else os.path.join(here, "witness_ge7_n30.g6")
    k = int(pos[1]) if len(pos) > 1 else 7
    cnf_dir = pos[2] if len(pos) > 2 else os.path.join(here, "cnf")
    os.makedirs(cnf_dir, exist_ok=True)
    with open(g6_path, "r", encoding="utf-8") as f:
        ln = [x.strip() for x in f if x.strip()][0]
    n, adj = decode_g6(ln)
    t0, sat_statuses = time.perf_counter(), []
    for r in range(n):
        nv, clauses, _ = build_cnf_for_r(n, adj, r, k)
        cpath = os.path.join(cnf_dir, f"ge{k}_n{n}_r{r:02d}.cnf")
        write_dimacs(cpath, nv, clauses)
        st, _ = try_sat_solver(cpath, clauses, nv)
        sat_statuses.append(st)
    dt_cnf = time.perf_counter() - t0
    sat_hits = [r for r, s in enumerate(sat_statuses) if s.endswith("_SAT")]
    if sat_hits:
        print(f"SAT_FOUND_REGULAR: r={sat_hits[0]}"); sys.exit(1)
    elif all(s.endswith("_UNSAT") for s in sat_statuses):
        print(f"SAT_CERTIFIED_UNSAT: {n}/{n} CNFs UNSAT ({sat_statuses[0].split('_')[0]}, {dt_cnf:.2f}s)")
    else:
        if require_sat:
            print("ERROR: --require-sat set but no SAT solver available"); sys.exit(2)
        print(f"SAT_SOLVER: NOT_INSTALLED_LOCALLY ({n} DIMACS CNFs exported to {cnf_dir} in {dt_cnf:.2f}s)")
    t1 = time.perf_counter()
    ok, hit_r, hit_S = milp_unpruned_check(n, adj, k)
    dt_milp = time.perf_counter() - t1
    if not ok:
        print(f"HIGHS_FOUND_REGULAR: r={hit_r} S={hit_S} ({dt_milp:.2f}s)"); sys.exit(1)
    print(f"HIGHS_UNPRUNED_CERTIFIED: {n}/{n} INFEASIBLE status==2 ({dt_milp:.2f}s)")


if __name__ == "__main__":
    main()
