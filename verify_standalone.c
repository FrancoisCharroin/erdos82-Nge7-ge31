/* Standalone C99 exact discrete verifier (zero external libraries).
 * Compile: gcc -O3 -std=c99 -Wall -Wextra -Werror verify_standalone.c -o verify
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static inline int pop32(uint32_t x) {
    x = x - ((x >> 1) & 0x55555555u);
    x = (x & 0x33333333u) + ((x >> 2) & 0x33333333u);
    return (int)((((x + (x >> 4)) & 0x0F0F0F0Fu) * 0x01010101u) >> 24);
}
static int decode_g6(const char *s, int *n_out, uint32_t *adj) {
    size_t len = strlen(s);
    while (len > 0 && (s[len - 1] == '\n' || s[len - 1] == '\r')) len--;
    if (len == 0 || (unsigned char)s[0] == 126u) return -1;
    int n = (unsigned char)s[0] - 63;
    if (n <= 0 || n > 32 || len != 1u + (size_t)((n * (n - 1) / 2 + 5) / 6)) return -1;
    memset(adj, 0, sizeof(uint32_t) * 32);
    size_t pos = 1; int bit_idx = 5;
    for (int j = 1; j < n; j++) {
        for (int i = 0; i < j; i++) {
            int val = (unsigned char)s[pos] - 63;
            if (val < 0 || val > 63) return -1;
            if ((val >> bit_idx) & 1) { adj[i] |= (1u << j); adj[j] |= (1u << i); }
            if (--bit_idx < 0) { bit_idx = 5; pos++; }
        }
    }
    *n_out = n; return 0;
}
static int find_regular_ge_k(const uint32_t *adj, int n, int k, int *out_r, uint32_t *out_mask) {
    uint32_t full = (n == 32) ? 0xFFFFFFFFu : ((1u << n) - 1u), st_ch[128], st_ca[128];
    for (int r = 0; r < n; r++) {
        int req = (k > r + 1) ? k : (r + 1);
        if ((r & 1) && (req & 1)) req++;
        if (req > n) continue;
        int min_non = req - 1 - r; uint32_t alive = full;
        while (alive) {
            int na = pop32(alive), changed = 0;
            if (na < req) { alive = 0; break; }
            for (uint32_t m = alive; m; ) {
                uint32_t lsb = m & (~m + 1u); int v = pop32(lsb - 1u); m ^= lsb; int dv = pop32(adj[v] & alive);
                if (dv < r || (na - 1 - dv) < min_non) { alive ^= lsb; changed = 1; }
            }
            if (!changed) break;
        }
        if (pop32(alive) < req) continue;
        int top = 0; st_ch[top] = 0u; st_ca[top] = alive; top++;
        while (top > 0) {
            top--; uint32_t ch = st_ch[top], ca = st_ca[top]; int ok = 1;
            for (;;) {
                int tot = pop32(ch) + pop32(ca), changed = 0;
                if (tot < req) { ok = 0; break; }
                for (uint32_t m = ch; m; ) {
                    uint32_t lsb = m & (~m + 1u); int v = pop32(lsb - 1u); m ^= lsb;
                    int din = pop32(adj[v] & ch); uint32_t rem_nb = adj[v] & ca; int drem = pop32(rem_nb);
                    if (din > r || din + drem < r || (tot - 1 - din - drem) < min_non) { ok = 0; break; }
                    if (din == r && rem_nb) { ca ^= rem_nb; changed = 1; }
                    else if (din + drem == r && rem_nb) { ch |= rem_nb; ca ^= rem_nb; changed = 1; }
                }
                if (!ok) break;
                if (changed) continue;
                for (uint32_t m = ca; m; ) {
                    uint32_t lsb = m & (~m + 1u); int v = pop32(lsb - 1u); m ^= lsb;
                    int win = pop32(adj[v] & ch), wrem = pop32(adj[v] & ca);
                    if (win > r || win + wrem < r || (tot - 1 - win - wrem) < min_non) { ca ^= lsb; changed = 1; }
                }
                if (!changed) break;
            }
            if (!ok) continue;
            int best_u = -1, best_sl = n + 1;
            for (uint32_t m = ch; m; ) {
                uint32_t lsb = m & (~m + 1u); int v = pop32(lsb - 1u); m ^= lsb; int din = pop32(adj[v] & ch);
                if (din < r) { int sl = din + pop32(adj[v] & ca) - r; if (sl < best_sl) { best_sl = sl; best_u = v; } }
            }
            if (best_u >= 0) {
                uint32_t cands = adj[best_u] & ca, bv = cands & (~cands + 1u);
                st_ch[top] = ch; st_ca[top] = ca ^ bv; top++; st_ch[top] = ch | bv; st_ca[top] = ca ^ bv; top++;
            } else if (ch && pop32(ch) >= req) {
                int valid = (pop32(ch) >= k);
                for (int v = 0; v < n && valid; v++) if (((ch >> v) & 1u) && pop32(adj[v] & ch) != r) valid = 0;
                if (valid) { *out_r = r; *out_mask = ch; return 1; }
            } else if (ca) {
                uint32_t bv = 0; int bd = n + 1;
                for (uint32_t m = ca; m; ) {
                    uint32_t lsb = m & (~m + 1u); int v = pop32(lsb - 1u); m ^= lsb;
                    int d = pop32(adj[v] & ca); if (d < bd) { bd = d; bv = lsb; }
                }
                st_ch[top] = ch; st_ca[top] = ca ^ bv; top++; st_ch[top] = ch | bv; st_ca[top] = ca ^ bv; top++;
            }
        }
    }
    return 0;
}
int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "Usage: %s <file.g6> [k=7]\n", argv[0]); return 2; }
    int k = (argc > 2) ? atoi(argv[2]) : 7, graphs = 0; FILE *fp = fopen(argv[1], "r");
    if (!fp) { perror("fopen"); return 2; }
    clock_t t0 = clock(); char line[256]; uint32_t adj[32];
    while (fgets(line, sizeof(line), fp)) {
        if (line[0] == '\n' || line[0] == '\r') continue;
        int n = 0, out_r = -1; uint32_t out_mask = 0;
        if (decode_g6(line, &n, adj) != 0) { fprintf(stderr, "Invalid graph6 line\n"); fclose(fp); return 2; }
        graphs++;
        if (find_regular_ge_k(adj, n, k, &out_r, &out_mask)) {
            printf("FOUND_REGULAR_SUBGRAPH graph=%d n=%d r=%d order=%d mask=%u\n", graphs, n, out_r, pop32(out_mask), (unsigned)out_mask);
            fclose(fp); return 1;
        }
    }
    fclose(fp);
    printf("CERTIFIED_FREE_OF_REGULAR_SUBGRAPHS_GE_%d graphs=%d elapsed=%.4fs\n", k, graphs, (double)(clock() - t0) / CLOCKS_PER_SEC);
    return 0;
}

