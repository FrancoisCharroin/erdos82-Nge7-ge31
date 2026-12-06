"""End-to-end verification suite for witness_ge7_n30.g6, bonus witnesses, and 8 positive traps."""
import hashlib, os, shutil, subprocess, sys, tempfile, time
from verify_exact_pure import decode_g6, find_regular_ge_k
from verify_sat import build_cnf_for_r, milp_unpruned_check, try_sat_solver, verify_witness_satisfies_cnf, write_dimacs

EXP_DEGS = [6, 6, 8, 8, 8, 9, 10, 10, 11, 12, 12, 14, 14, 14, 14, 15, 15, 16, 17, 17, 19, 19, 19, 20, 20, 20, 21, 22, 22, 22]


def encode_g6(n, adj):
    bits = [(adj[j] >> i) & 1 for j in range(1, n) for i in range(j)]
    while len(bits) % 6:
        bits.append(0)
    chars = [chr(n + 63)]
    for p in range(0, len(bits), 6):
        v = 0
        for b in bits[p:p + 6]:
            v = (v << 1) | b
        chars.append(chr(v + 63))
    return "".join(chars)


def exact_max_clique(adj, n):
    best = [0]
    def bk(r_m, p_m):
        if not p_m:
            if r_m.bit_count() > best[0]:
                best[0] = r_m.bit_count()
            return
        if r_m.bit_count() + p_m.bit_count() <= best[0]:
            return
        u, md, m = -1, -1, p_m
        while m:
            lsb = m & -m; v = lsb.bit_length() - 1; m ^= lsb
            c = (adj[v] & p_m).bit_count()
            if c > md:
                md, u = c, v
        cand = p_m & ~adj[u]
        while cand:
            lsb = cand & -cand; v = lsb.bit_length() - 1; cand ^= lsb
            bk(r_m | lsb, p_m & adj[v]); p_m ^= lsb
    bk(0, (1 << n) - 1)
    return best[0]


def make_traps():
    def from_edges(nt, edges):
        adj = [0] * (nt + 2)
        for u, v in edges:
            adj[u] |= 1 << v; adj[v] |= 1 << u
        adj[nt] |= 1 << 0; adj[0] |= 1 << nt
        adj[nt + 1] |= 3; adj[0] |= 1 << (nt + 1); adj[1] |= 1 << (nt + 1)
        return nt + 2, adj, set(range(nt))
    c9_e = {(i, (i + 1) % 9) for i in range(9)}
    return [
        ("K_7", *from_edges(7, [(i, j) for i in range(7) for j in range(i + 1, 7)]), 6),
        ("I_7", *from_edges(7, []), 0),
        ("C_7", *from_edges(7, [(i, (i + 1) % 7) for i in range(7)]), 2),
        ("C_8", *from_edges(8, [(i, (i + 1) % 8) for i in range(8)]), 2),
        ("Q_3", *from_edges(8, [(i, j) for i in range(8) for j in range(i + 1, 8) if (i ^ j) in (1, 2, 4)]), 3),
        ("C_9", *from_edges(9, c9_e), 2),
        ("comp_C_9", *from_edges(9, [(i, j) for i in range(9) for j in range(i + 1, 9) if (i, j) not in c9_e and (j, i) not in c9_e]), 6),
        ("C_10_1_2", *from_edges(10, [(i, j) for i in range(10) for j in range(i + 1, 10) if (j - i) in (1, 2, 8, 9)]), 4),
    ]


def run_trap_audit(exe_c=None, require_sat=False):
    sat_tested = 0
    with tempfile.TemporaryDirectory() as tmp:
        for name, n, adj, exp_vs, exp_r in make_traps():
            hit = find_regular_ge_k(adj, n, 7)
            assert hit is not None and len(hit[1]) >= 7, f"PurePython missed trap {name}"
            mask = sum(1 << v for v in hit[1])
            assert all((adj[v] & mask).bit_count() == hit[0] for v in hit[1]), f"Invalid hit on {name}"
            assert verify_witness_satisfies_cnf(n, adj, exp_r, 7, exp_vs), f"CNF check failed on {name}"
            ok_m, hit_r, hit_s = milp_unpruned_check(n, adj, 7)
            assert not ok_m and hit_s is not None and len(hit_s) >= 7, f"HiGHS missed trap {name} (r={hit_r})"
            nv, clauses, _ = build_cnf_for_r(n, adj, exp_r, 7)
            cpath = os.path.join(tmp, f"{name}.cnf")
            write_dimacs(cpath, nv, clauses)
            st, _ = try_sat_solver(cpath, clauses, nv)
            if st != "NO_LOCAL_SAT_SOLVER":
                assert st.endswith("_SAT"), f"SAT solver missed trap {name}: {st}"
                sat_tested += 1
            elif require_sat:
                raise RuntimeError(f"--require-sat set but no SAT solver available during trap {name}")
            if exe_c is not None:
                gpath = os.path.join(tmp, f"{name}.g6")
                with open(gpath, "w", encoding="utf-8", newline="\n") as gf:
                    gf.write(encode_g6(n, adj) + "\n")
                rc = subprocess.run([exe_c, gpath, "7"], capture_output=True, text=True)
                assert rc.returncode == 1 and "FOUND_REGULAR_SUBGRAPH" in rc.stdout, f"C99 missed trap {name}"
    extras = ([f"SAT={sat_tested}/8"] if sat_tested else []) + (["C99=8/8"] if exe_c else [])
    print(f"[PASS] POSITIVE_TRAPS: 8/8 detected (PurePython + CNF-check + HiGHS" + (f" + {' + '.join(extras)}" if extras else "") + ")")


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    require_sat = "--require-sat" in sys.argv[1:]
    py, w30 = sys.executable, os.path.join(here, "witness_ge7_n30.g6")
    with open(w30, "r", encoding="utf-8") as f:
        g6_line = [ln.strip() for ln in f if ln.strip()][0]
    n, adj = decode_g6(g6_line)
    degs = sorted(adj[u].bit_count() for u in range(n))
    m = sum(degs) // 2
    full = (1 << n) - 1
    comp = [(full ^ adj[u]) & ~(1 << u) for u in range(n)]
    omega, alpha = exact_max_clique(adj, n), exact_max_clique(comp, n)
    assert n == 30 and m == 220 and degs == EXP_DEGS and omega == 6 and alpha == 6
    reg6 = find_regular_ge_k(adj, n, 6)
    assert reg6 is not None and len(reg6[1]) == 6
    print(f"[PASS] INVIOLABLE G6 & INVARIANTS: n={n}, m={m}, density={100*m/435:.2f}%, omega={omega}, alpha={alpha}, max_reg_order=6")

    results = []
    targets = [
        ("PurePython n=30 (k=7)", w30, 7),
        ("PurePython 8x n=29 (k=7)", os.path.join(here, "bonus", "witnesses_ge7_n29.g6"), 7),
        ("PurePython 2x n=20 (k=6)", os.path.join(here, "bonus", "witnesses_ge6_n20.g6"), 6),
    ]
    for label, gfile, k in targets:
        t0 = time.perf_counter()
        res = subprocess.run([py, os.path.join(here, "verify_exact_pure.py"), gfile, str(k)], capture_output=True, text=True, check=True)
        dt = time.perf_counter() - t0
        print(f"[PASS] {label}: {res.stdout.strip()} (wall={dt:.3f}s)")
        results.append((label, "PASS", dt))

    cc = shutil.which("gcc") or shutil.which("clang")
    if cc:
        with tempfile.TemporaryDirectory() as tmp:
            exe = os.path.join(tmp, "verify_c_bin.exe" if os.name == "nt" else "verify_c_bin")
            subprocess.run([cc, "-O3", "-std=c99", "-Wall", "-Wextra", "-Werror", os.path.join(here, "verify_standalone.c"), "-o", exe], check=True)
            for label, gfile, k in targets:
                res_c = subprocess.run([exe, gfile, str(k)], capture_output=True, text=True, check=True)
                print(f"[PASS] C99 ({os.path.basename(cc)}) {label}: {res_c.stdout.strip()}")
            run_trap_audit(exe_c=exe, require_sat=require_sat)
        results.append(("C99 standalone", "PASS", 0.0))
    else:
        print("[SKIP] C99 standalone: no local C compiler (verified in Ubuntu CI with gcc -O3 -std=c99 -Wall -Wextra -Werror)")
        results.append(("C99 standalone", "READY_TO_COMPILE", 0.0))
        run_trap_audit(exe_c=None, require_sat=require_sat)

    t0 = time.perf_counter()
    sat_cmd = [py, os.path.join(here, "verify_sat.py"), w30, "7", os.path.join(here, "cnf")] + (["--require-sat"] if require_sat else [])
    res_sat = subprocess.run(sat_cmd, capture_output=True, text=True, check=True)
    for ln in res_sat.stdout.strip().splitlines():
        print(f"[PASS] {ln}")
    results.append(("SAT-CNF + HiGHS MILP", "PASS", time.perf_counter() - t0))

    sums_path = os.path.join(here, "SHA256SUMS.txt")
    if os.path.exists(sums_path):
        with open(sums_path, "r", encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                h_exp, rel = ln.split(None, 1)
                h_got = hashlib.sha256(open(os.path.join(here, rel), "rb").read()).hexdigest()
                assert h_got == h_exp, f"SHA256 mismatch for {rel}"
        print("[PASS] SHA256SUMS.txt verified")
    print("SUMMARY:", results)


if __name__ == "__main__":
    main()
