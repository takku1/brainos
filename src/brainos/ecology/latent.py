"""Latent key alignment between cells: the "Plato's Key" map, stdlib only.

Source: Cheng, Liu, Yau & Re, "Plato's Key", Hazy Research blog,
2026-11-25 (notes: docs/current/104; application: 105). Their result:
one LLM can use another's hidden state (the "key" at the last subject
token) after a closed-form map, an orthogonal rotation plus ONE global
scale, fit on paired examples both models get right. No gradients.

    z_B_hat = mu_B + s * R (z_A - mu_A)
    R = U V^T  where  Zc_B Zc_A^T = U S V^T   (orthogonal Procrustes)
    s = ||Zc_B||_F / ||Zc_A||_F   (one global scale: match B's spread)

Here the "key" is a cell's hidden activation (TinyNet layer 1) and the
"value lookup" is the recipient's own readout. Nothing in this module
touches the kernel, the store or a budget: it is pure math with an
explicit flop count so a caller can charge the work through
`governed` / the Exchange like any other operation. Maps carry a digest
of rounded fit data for provenance. They are mutable records, not
version-bound or integrity-checked transport envelopes.

Matrices are lists of rows. Keys are plain lists of floats. Sizes in
BrainOS are small (hidden widths 8-64), so a one-sided Jacobi SVD in
pure Python is adequate and exact enough (tested to 1e-9).

Public API:
  svd(M)                       thin SVD, M = U diag(S) V^T
  fit_rotation(ZA, ZB, ...)    LatentMap (rotation + scale), Procrustes
  fit_ridge(ZA, ZB, lam)       LatentMap (linear least squares baseline)
  random_rotation(ZA, ZB, rng) control map
  compose(m1, m2)              A->B then B->C as one A->C map
  pca(Z, k)                    top-k principal axes (for compression)
  fit_hub(spaces, k, ...)      one map per cell into a shared space
  mknn(ZA, ZB, k)              mutual k-NN similarity (PRH metric)
"""
import math

from ..kernel.contracts import digest

__all__ = ["LatentMap", "svd", "fit_rotation", "fit_ridge",
           "random_rotation", "compose", "pca", "fit_hub", "mknn",
           "mean", "center", "compress", "orthogonality_error"]


# ------------------------------------------------------------ linalg
def _zeros(r, c):
    return [[0.0] * c for _ in range(r)]


def _T(M):
    return [list(col) for col in zip(*M)] if M else []


def _matmul(A, B):
    Bt = _T(B)
    return [[sum((a * b for a, b in zip(row, col)), 0.0) for col in Bt]
            for row in A]


def _matvec(M, v):
    return [sum(a * b for a, b in zip(row, v)) for row in M]


def _fro(M):
    return math.sqrt(sum(x * x for row in M for x in row))


def mean(Z):
    """Column mean of a list of keys (each key one row here)."""
    n = len(Z)
    return [sum(z[j] for z in Z) / n for j in range(len(Z[0]))]


def center(Z, mu=None):
    mu = mean(Z) if mu is None else mu
    return [[x - m for x, m in zip(z, mu)] for z in Z]


def svd(M, *, tol=1e-12, sweeps=60):
    """Thin SVD by one-sided Jacobi (Hestenes). M is r x c.

    Returns (U, S, Vt): U r x k, S length k, Vt k x c, k = min(r, c),
    singular values descending. Works on columns of M^T when r < c so
    the rotated set is always the smaller side.
    """
    r, c = len(M), len(M[0])
    if r < c:
        U, S, Vt = svd(_T(M), tol=tol, sweeps=sweeps)
        return _T(Vt), S, _T(U)
    # Jacobi repeatedly reads and rotates columns. Store them directly
    # to avoid two-dimensional indexing in the inner products. Keep the
    # summation and rotation order unchanged for fixture reproducibility.
    A = _T(M)                              # c columns of length r
    V = [[1.0 if i == j else 0.0 for i in range(c)] for j in range(c)]
    for _ in range(sweeps):
        off = 0.0
        for p in range(c - 1):
            for q in range(p + 1, c):
                ap_col, aq_col = A[p], A[q]
                a = sum(x * x for x in ap_col)
                b = sum(x * x for x in aq_col)
                g = sum(x * y for x, y in zip(ap_col, aq_col))
                if abs(g) <= tol * math.sqrt(a * b) or g == 0.0:
                    continue
                off = max(off, abs(g) / math.sqrt(a * b))
                zeta = (b - a) / (2.0 * g)
                t = math.copysign(1.0, zeta) / (abs(zeta)
                                                + math.sqrt(1.0 + zeta * zeta))
                cs = 1.0 / math.sqrt(1.0 + t * t)
                sn = cs * t
                for i, (ap, aq) in enumerate(zip(ap_col, aq_col)):
                    ap_col[i] = cs * ap - sn * aq
                    aq_col[i] = sn * ap + cs * aq
                vp_col, vq_col = V[p], V[q]
                for i, (vp, vq) in enumerate(zip(vp_col, vq_col)):
                    vp_col[i] = cs * vp - sn * vq
                    vq_col[i] = sn * vp + cs * vq
        if off <= tol:
            break
    S = [math.sqrt(sum(x ** 2 for x in column)) for column in A]
    order = sorted(range(c), key=lambda j: -S[j])
    U = _zeros(r, c)
    for k, j in enumerate(order):
        if S[j] > 1e-300:
            for i in range(r):
                U[i][k] = A[j][i] / S[j]
    U = _complete_columns(U, [S[j] for j in order])
    Ss = [S[j] for j in order]
    Vt = [V[j] for j in order]
    return U, Ss, Vt


def _complete_columns(U, S):
    """Replace columns for zero singular values with an orthonormal
    completion (Gram-Schmidt against unit vectors), so U stays
    semi-orthogonal even for rank-deficient input."""
    r, k = len(U), len(U[0])
    good = [j for j in range(k) if S[j] > 1e-12 * (S[0] or 1.0)]
    if len(good) == k:
        return U
    cols = [[U[i][j] for i in range(r)] for j in good]
    e = 0
    for j in range(k):
        if j in good:
            continue
        while e < r:
            v = [1.0 if i == e else 0.0 for i in range(r)]
            e += 1
            for c in cols:
                d = sum(a * b for a, b in zip(v, c))
                v = [a - d * b for a, b in zip(v, c)]
            n = math.sqrt(sum(a * a for a in v))
            if n > 1e-8:
                v = [a / n for a in v]
                cols.append(v)
                for i in range(r):
                    U[i][j] = v[i]
                break
    return U


def _solve(A, b):
    """Gaussian elimination with partial pivoting, A square."""
    n = len(A)
    M = [list(A[i]) + [b[i]] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda i: abs(M[i][col]))
        M[col], M[piv] = M[piv], M[col]
        d = M[col][col]
        if abs(d) < 1e-300:
            raise ValueError("singular system")
        for i in range(col + 1, n):
            f = M[i][col] / d
            if f:
                for j in range(col, n + 1):
                    M[i][j] -= f * M[col][j]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (M[i][n] - sum(M[i][j] * x[j] for j in range(i + 1, n))) / M[i][i]
    return x


# ------------------------------------------------------------ maps
class LatentMap:
    """Affine map from cell A's key space into cell B's:

        z_B_hat = mu_B + s * W (z_A - mu_A)

    W is dB x dA (a semi-orthogonal rotation for kind 'rotation').
    `fit_digest` names paired fit data rounded to nine decimal places,
    not the complete map or cell versions. `fit_flops` is the declared
    cost of fitting, `apply_flops` the cost per key. Construction copies
    the matrix and means; the resulting attributes remain mutable.
    """

    __slots__ = ("kind", "src", "dst", "W", "mu_a", "mu_b", "scale",
                 "fit_digest", "fit_flops", "n_fit")

    def __init__(self, kind, src, dst, W, mu_a, mu_b, scale, fit_digest,
                 fit_flops, n_fit):
        self.kind, self.src, self.dst = kind, src, dst
        self.W = [list(r) for r in W]
        self.mu_a, self.mu_b = list(mu_a), list(mu_b)
        self.scale = float(scale)
        self.fit_digest = fit_digest
        self.fit_flops = int(fit_flops)
        self.n_fit = n_fit

    @property
    def d_in(self):
        return len(self.mu_a)

    @property
    def d_out(self):
        return len(self.mu_b)

    @property
    def apply_flops(self):
        return 2 * self.d_in * self.d_out + self.d_in + 2 * self.d_out

    def apply(self, z):
        if len(z) != self.d_in:
            raise ValueError(f"key width {len(z)} != map input {self.d_in}")
        zc = [a - m for a, m in zip(z, self.mu_a)]
        y = _matvec(self.W, zc)
        return [m + self.scale * v for m, v in zip(self.mu_b, y)]

    def record(self):
        """JSON-safe description (no matrices), for journals/messages."""
        return {"kind": self.kind, "src": self.src, "dst": self.dst,
                "d_in": self.d_in, "d_out": self.d_out,
                "scale": round(self.scale, 9), "n_fit": self.n_fit,
                "fit_digest": self.fit_digest, "fit_flops": self.fit_flops}


def _check_pairs(ZA, ZB):
    if not ZA or len(ZA) != len(ZB):
        raise ValueError("need equal, nonempty paired key lists")
    if len({len(z) for z in ZA}) != 1 or len({len(z) for z in ZB}) != 1:
        raise ValueError("ragged keys")


def _fit_digest(ZA, ZB, kind):
    return digest({"kind": kind,
                   "a": [[round(x, 9) for x in z] for z in ZA],
                   "b": [[round(x, 9) for x in z] for z in ZB]})


def fit_rotation(ZA, ZB, *, src="A", dst="B", scale=True):
    """Orthogonal Procrustes + one global scale (the article's map).

    ZA, ZB: paired keys, ZA[i] and ZB[i] for the same item, each a row.
    Different widths are allowed: W is then semi-orthogonal (dB x dA).
    scale=True uses s = ||Zc_B||_F / ||Zc_A||_F, i.e. the map preserves
    B's overall spread (the article writes the ratio for the reverse
    direction; the intent is "match the recipient's norm").
    """
    _check_pairs(ZA, ZB)
    n, dA, dB = len(ZA), len(ZA[0]), len(ZB[0])
    mu_a, mu_b = mean(ZA), mean(ZB)
    A, B = center(ZA, mu_a), center(ZB, mu_b)
    C = _matmul(_T(B), A)                       # dB x dA cross-covariance
    U, _S, Vt = svd(C)
    W = _matmul(U, Vt)                          # dB x k  @ k x dA
    s = (_fro(B) / _fro(A)) if scale and _fro(A) > 0 else 1.0
    k = min(dA, dB)
    flops = 2 * n * dA * dB + 20 * max(dA, dB) * k * k + 2 * dA * dB * k
    return LatentMap("rotation", src, dst, W, mu_a, mu_b, s,
                     _fit_digest(ZA, ZB, "rotation"), flops, n)


def fit_ridge(ZA, ZB, lam=1e-3, *, src="A", dst="B", rescale=False):
    """Centered ridge regression A->B (the article's strongest rival).
    rescale=True then rescales outputs to B's Frobenius norm on the fit
    set ("rescaled ridge")."""
    _check_pairs(ZA, ZB)
    n, dA, dB = len(ZA), len(ZA[0]), len(ZB[0])
    mu_a, mu_b = mean(ZA), mean(ZB)
    A, B = center(ZA, mu_a), center(ZB, mu_b)
    G = _matmul(_T(A), A)
    for i in range(dA):
        G[i][i] += lam * n
    AtB = _matmul(_T(A), B)                     # dA x dB
    cols = [_solve(G, [AtB[i][j] for i in range(dA)]) for j in range(dB)]
    W = cols                                    # dB x dA (row j = col j of X)
    s = 1.0
    if rescale:
        pred = [_matvec(W, a) for a in A]
        pf = _fro(pred)
        s = _fro(B) / pf if pf > 0 else 1.0
    flops = 2 * n * dA * dA + 2 * n * dA * dB + dB * dA ** 3 // 3
    return LatentMap("ridge", src, dst, W, mu_a, mu_b, s,
                     _fit_digest(ZA, ZB, f"ridge:{lam}:{rescale}"), flops, n)


def random_rotation(ZA, ZB, rng, *, src="A", dst="B"):
    """Control: a random semi-orthogonal map with the same means and
    scale as the fitted one, i.e. right statistics, wrong alignment."""
    _check_pairs(ZA, ZB)
    dA, dB = len(ZA[0]), len(ZB[0])
    G = [[rng.gauss(0.0, 1.0) for _ in range(dA)] for _ in range(dB)]
    U, _S, Vt = svd(G)
    mu_a, mu_b = mean(ZA), mean(ZB)
    A, B = center(ZA, mu_a), center(ZB, mu_b)
    s = _fro(B) / _fro(A) if _fro(A) > 0 else 1.0
    return LatentMap("random", src, dst, _matmul(U, Vt), mu_a, mu_b, s,
                     "random", 0, 0)


def compose(m1, m2):
    """A->B (m1) then B->C (m2) as one A->C map, without running B and
    without any A-C paired data (the article's chaining)."""
    if m1.d_out != m2.d_in:
        raise ValueError("maps do not chain")
    # m2(m1(z)) = mu_c + s2 W2 (mu_b + s1 W1 (z - mu_a) - mu_b')
    off = [a - b for a, b in zip(m1.mu_b, m2.mu_a)]
    shift = [m2.scale * v for v in _matvec(m2.W, off)]
    W = _matmul(m2.W, m1.W)
    mu_c = [m + d for m, d in zip(m2.mu_b, shift)]
    return LatentMap(f"chain({m1.kind},{m2.kind})", m1.src, m2.dst, W,
                     m1.mu_a, mu_c, m1.scale * m2.scale,
                     digest([m1.fit_digest, m2.fit_digest]),
                     2 * m2.d_out * m2.d_in * m1.d_in, 0)


def pca(Z, k):
    """Top-k principal axes of keys Z: returns (mu, P) with P k x d
    (orthonormal rows). Projection: P (z - mu)."""
    mu = mean(Z)
    _U, _S, Vt = svd(center(Z, mu))
    return mu, Vt[:k]


def compress(m, ZA, ZB, k):
    """Low-dimensional transfer: send only the top-k donor components,
    map them, and keep only the top-k recipient components (the rest set
    to B's training mean), mirroring the article's compression test.
    Returns a callable z_A -> z_B_hat; the payload width is the supplied k.
    """
    mu_a, Pa = pca(ZA, k)
    mu_b, Pb = pca(ZB, k)

    def run(z):
        ca = _matvec(Pa, [a - m for a, m in zip(z, mu_a)])     # k numbers
        za = [m + sum(Pa[i][j] * ca[i] for i in range(len(ca)))
              for j, m in enumerate(mu_a)]
        zb = m.apply(za)
        cb = _matvec(Pb, [a - mm for a, mm in zip(zb, mu_b)])
        return [mm + sum(Pb[i][j] * cb[i] for i in range(len(cb)))
                for j, mm in enumerate(mu_b)]
    return run


def fit_hub(spaces, k, *, iters=10):
    """Generalized Procrustes: one map per cell into a shared k-dim hub.

    spaces: {cell: list_of_keys}, all lists paired item-for-item.
    Each cell's keys are first reduced to its top-k PCs, then rotated
    and scaled to the running consensus. Returns {cell: (to_hub,
    from_hub)} LatentMaps, so cell->hub->cell' costs O(N) maps, not
    O(N^2). Cell names are kept in the map src/dst fields.
    """
    names = sorted(spaces)
    n = len(spaces[names[0]])
    if any(len(spaces[c]) != n for c in names):
        raise ValueError("hub spaces must be paired")
    red = {}
    for c in names:
        mu, P = pca(spaces[c], k)
        red[c] = (mu, P, [_matvec(P, [a - m for a, m in zip(z, mu)])
                          for z in spaces[c]])
    ref = red[names[0]][2]
    for _ in range(iters):
        aligned = []
        for c in names:
            m = fit_rotation(red[c][2], ref, src=c, dst="hub")
            aligned.append([m.apply(z) for z in red[c][2]])
        new = [[sum(a[i][j] for a in aligned) / len(aligned)
                for j in range(k)] for i in range(n)]
        if _fro([[x - y for x, y in zip(r1, r2)]
                 for r1, r2 in zip(new, ref)]) < 1e-9 * (_fro(new) or 1):
            ref = new
            break
        ref = new
    out = {}
    for c in names:
        mu, P, Zr = red[c]
        to = fit_rotation(Zr, ref, src=c, dst="hub")
        # Fold the PCA projection into the map: W' = W P, mu_a = mu.
        W_in = _matmul(to.W, P)
        mu_r = to.mu_a                         # mean of reduced coords
        # z -> P(z - mu) - mu_r ; mean of P(z-mu) is ~0 so fold mu_r in.
        shift = _matvec(to.W, mu_r)
        to_hub = LatentMap("hub-in", c, "hub", W_in, mu,
                           [m - to.scale * s for m, s in zip(to.mu_b, shift)],
                           to.scale, to.fit_digest, to.fit_flops, n)
        hub_keys = [to_hub.apply(z) for z in spaces[c]]
        back = fit_rotation(hub_keys, spaces[c], src="hub", dst=c)
        out[c] = (to_hub, back)
    return out


def mknn(ZA, ZB, k=5):
    """Mutual k-nearest-neighbour alignment (Huh et al. 2024, PRH):
    mean overlap of each item's k-NN sets in the two spaces. A purely
    geometric similarity; the article shows it does not predict
    functional transfer, so report it beside transfer, never instead."""
    _check_pairs(ZA, ZB)

    def nn(Z):
        res = []
        for i, a in enumerate(Z):
            d = sorted((sum((x - y) ** 2 for x, y in zip(a, b)), j)
                       for j, b in enumerate(Z) if j != i)
            res.append({j for _, j in d[:k]})
        return res
    na, nb = nn(ZA), nn(ZB)
    return sum(len(a & b) / k for a, b in zip(na, nb)) / len(ZA)


def orthogonality_error(W):
    """max |W W^T - I| (rows) or |W^T W - I| (cols), whichever side is
    square: 0 for an exact (semi-)orthogonal map."""
    r, c = len(W), len(W[0])
    G = _matmul(W, _T(W)) if r <= c else _matmul(_T(W), W)
    return max(abs(G[i][j] - (1.0 if i == j else 0.0))
               for i in range(len(G)) for j in range(len(G)))
