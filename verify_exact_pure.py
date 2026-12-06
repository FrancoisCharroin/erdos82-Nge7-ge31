"""Pure-Python stdlib exact discrete verifier (zero floats, zero dependencies)."""
import sys, time

def decode_g6(line):
    s = line.strip()
    if not s or ord(s[0]) == 126: raise ValueError("Unsupported or empty graph6 line")
    n, bits = ord(s[0]) - 63, [((ord(ch) - 63) >> sh) & 1 for ch in s[1:] for sh in range(5, -1, -1)]
    adj, p = [0] * n, 0
    for j in range(1, n):
        for i in range(j):
            if bits[p]: adj[i] |= 1 << j; adj[j] |= 1 << i
            p += 1
    return n, adj

def find_regular_ge_k(adj, n, k):
    full = (1 << n) - 1
    for r in range(n):
        req = max(k, r + 1) + (1 if (r & 1) and (max(k, r + 1) & 1) else 0)
        if req > n: continue
        alive, min_non = full, req - 1 - r
        while alive:
            na, nxt, m = alive.bit_count(), alive, alive
            if na < req: alive = 0; break
            while m:
                lsb = m & -m; v = lsb.bit_length() - 1; m ^= lsb; dv = (adj[v] & alive).bit_count()
                if dv < r or (na - 1 - dv) < min_non: nxt ^= lsb
            if nxt == alive: break
            alive = nxt
        if alive.bit_count() < req: continue
        stack = [(0, alive)]
        while stack:
            ch, ca = stack.pop(); ok = True
            while True:
                tot = ch.bit_count() + ca.bit_count()
                if tot < req: ok = False; break
                changed, m = False, ch
                while m:
                    lsb = m & -m; v = lsb.bit_length() - 1; m ^= lsb
                    din, rem_nb = (adj[v] & ch).bit_count(), adj[v] & ca; drem = rem_nb.bit_count()
                    if din > r or din + drem < r or (tot - 1 - din - drem) < min_non: ok = False; break
                    if din == r and rem_nb: ca ^= rem_nb; changed = True
                    elif din + drem == r and rem_nb: ch |= rem_nb; ca ^= rem_nb; changed = True
                if not ok: break
                if changed: continue
                m = ca
                while m:
                    lsb = m & -m; v = lsb.bit_length() - 1; m ^= lsb
                    win, wrem = (adj[v] & ch).bit_count(), (adj[v] & ca).bit_count()
                    if win > r or win + wrem < r or (tot - 1 - win - wrem) < min_non: ca ^= lsb; changed = True
                if not changed: break
            if not ok: continue
            best_u, best_sl, m = -1, n + 1, ch
            while m:
                lsb = m & -m; v = lsb.bit_length() - 1; m ^= lsb; din = (adj[v] & ch).bit_count()
                if din < r and din + (adj[v] & ca).bit_count() - r < best_sl: best_sl, best_u = din + (adj[v] & ca).bit_count() - r, v
            if best_u >= 0:
                bv = (adj[best_u] & ca) & -(adj[best_u] & ca); stack.append((ch, ca ^ bv)); stack.append((ch | bv, ca ^ bv))
            elif ch and ch.bit_count() >= req:
                vs = [v for v in range(n) if (ch >> v) & 1]
                if len(vs) >= k and all((adj[v] & ch).bit_count() == r for v in vs): return r, vs
            elif ca:
                m, bv, bd = ca, 0, n + 1
                while m:
                    lsb = m & -m; v = lsb.bit_length() - 1; m ^= lsb; d = (adj[v] & ca).bit_count()
                    if d < bd: bd, bv = d, lsb
                stack.append((ch, ca ^ bv)); stack.append((ch | bv, ca ^ bv))
    return None

def main():
    if len(sys.argv) < 2: print("Usage: python verify_exact_pure.py <file.g6> [k=7]"); sys.exit(2)
    path, k, t0 = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 7, time.perf_counter()
    with open(path, "r", encoding="utf-8") as f: lines = [ln.strip() for ln in f if ln.strip()]
    for idx, ln in enumerate(lines, 1):
        n, adj = decode_g6(ln); hit = find_regular_ge_k(adj, n, k)
        if hit is not None: print(f"FOUND_REGULAR_SUBGRAPH graph={idx} n={n} r={hit[0]} order={len(hit[1])} vertices={hit[1]}"); sys.exit(1)
    print(f"CERTIFIED_FREE_OF_REGULAR_SUBGRAPHS_GE_{k} graphs={len(lines)} elapsed={time.perf_counter() - t0:.4f}s")

if __name__ == "__main__": main()
