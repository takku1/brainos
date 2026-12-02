"""Dataset generators for Track G (doc 88 section 6).

A  associative recall      tokens: keys, values, distractors, query marker; answer = value of queried key
B  selective delayed memory symbols with an update-cue flag; answer = most recently cued symbol
C  pointer chasing          random function f on N nodes, given as a fresh adjacency table each example;
                           answer = f^k(start). Train k in 1..8, test 9..16 and 17..32.
D  sequential MNIST        14x14 pixel-by-pixel (196 steps), optionally with a fixed recorded permutation.

All procedural generators are numpy, seeded explicitly. Test sets are generated once from sealed seeds
and training tables that collide with a test table are resampled (C).
"""
from __future__ import annotations

import hashlib
import itertools
import math
from functools import lru_cache
from dataclasses import dataclass

import numpy as np
import torch


@dataclass
class Batch:
    x: torch.Tensor          # (T, B, d) float
    y: torch.Tensor          # (B,) long
    meta: dict               # per-example condition columns (numpy arrays)


# ------------------------------------------------------------------ A: associative recall
A_KEYS, A_VALS, A_DIST = 16, 16, 4
A_QUERY = A_KEYS + A_VALS + A_DIST
A_VOCAB = A_QUERY + 1
A_CLASSES = A_VALS


def gen_assoc(rng: np.random.Generator, B: int, pairs: int, density: float, delay: int) -> Batch:
    """pairs key-value pairs (distinct keys), distractors inserted with probability `density` after each
    token, then `delay` distractors, then QUERY, key. Answer: the paired value."""
    seqs, ys = [], []
    for _ in range(B):
        keys = rng.choice(A_KEYS, pairs, replace=False)
        vals = rng.integers(0, A_VALS, pairs)
        s = []
        for k, v in zip(keys, vals):
            for tok in (k, A_KEYS + v):
                s.append(tok)
                s += list(A_KEYS + A_VALS + rng.integers(0, A_DIST, rng.poisson(density)))
        s += list(A_KEYS + A_VALS + rng.integers(0, A_DIST, delay))
        i = rng.integers(0, pairs)
        s += [A_QUERY, keys[i]]
        seqs.append(s)
        ys.append(vals[i])
    T = max(map(len, seqs))
    x = np.zeros((T, B, A_VOCAB + 1), np.float32)      # last channel: padding flag (left padding)
    for b, s in enumerate(seqs):
        off = T - len(s)
        x[:off, b, A_VOCAB] = 1
        x[np.arange(off, T), b, s] = 1
    meta = dict(pairs=np.full(B, pairs), density=np.full(B, density), delay=np.full(B, delay),
                length=np.array([len(s) for s in seqs]))
    return Batch(torch.from_numpy(x), torch.tensor(ys), meta)


A_TRAIN = dict(pairs=(2, 4), density=(0.0, 0.5), delay=(0, 10))
A_EVAL = [dict(pairs=p, density=dn, delay=dl) for p in (2, 4, 6) for dn in (0.25, 0.75) for dl in (5, 20, 60)]


def sample_assoc_train(rng, B):
    p = int(rng.integers(A_TRAIN["pairs"][0], A_TRAIN["pairs"][1] + 1))
    return gen_assoc(rng, B, p, float(rng.uniform(*A_TRAIN["density"])), int(rng.integers(A_TRAIN["delay"][0], A_TRAIN["delay"][1] + 1)))


# ------------------------------------------------------------------ B: selective delayed memory
B_SYM = 8
B_DIM = B_SYM + 3      # symbol one-hot, cue flag, end flag, padding flag


def gen_select(rng: np.random.Generator, B: int, n_cues: int, noise: float, delay: int, length: int = 20) -> Batch:
    """A stream of `length` symbols; `n_cues` of them carry the update cue. Uncued symbols are distractors.
    `noise` scales distractor density by inserting extra uncued symbols. After the last cued symbol,
    `delay` further uncued symbols follow, then END. Answer: the most recently cued symbol."""
    seqs, ys = [], []
    for _ in range(B):
        base = [(int(rng.integers(0, B_SYM)), 0) for _ in range(length)]
        cue_pos = sorted(rng.choice(length, n_cues, replace=False))
        for p in cue_pos:
            base[p] = (base[p][0], 1)
        stream = []
        for tok in base:
            stream.append(tok)
            for _ in range(rng.poisson(noise)):     # mean `noise` distractors after each token
                stream.append((int(rng.integers(0, B_SYM)), 0))
        last = max(i for i, t in enumerate(stream) if t[1] == 1)
        stream = stream[: last + 1] + [(int(rng.integers(0, B_SYM)), 0) for _ in range(delay)]
        seqs.append(stream)
        ys.append(stream[last][0])
    T = max(map(len, seqs)) + 1
    x = np.zeros((T, B, B_DIM), np.float32)
    for b, s in enumerate(seqs):
        off = T - len(s) - 1
        x[:off, b, B_SYM + 2] = 1
        for j, (sym, cue) in enumerate(s):
            x[off + j, b, sym] = 1
            x[off + j, b, B_SYM] = cue
        x[T - 1, b, B_SYM + 1] = 1
    meta = dict(cues=np.full(B, n_cues), noise=np.full(B, noise), delay=np.full(B, delay))
    return Batch(torch.from_numpy(x), torch.tensor(ys), meta)


B_TRAIN = dict(cues=(1, 4), noise=(0.0, 0.5), delay=(0, 15))
B_EVAL = [dict(n_cues=c, noise=nz, delay=dl) for c in (2,) for nz in (0.0, 0.5, 1.0) for dl in (5, 30, 90)]


def sample_select_train(rng, B):
    return gen_select(rng, B, int(rng.integers(B_TRAIN["cues"][0], B_TRAIN["cues"][1] + 1)),
                      float(rng.uniform(*B_TRAIN["noise"])), int(rng.integers(B_TRAIN["delay"][0], B_TRAIN["delay"][1] + 1)))


# ------------------------------------------------------------------ C: pointer chasing
# Design correction found in smoke (doc 88 section 6): with uniformly random functions on 8 nodes, f^k
# collapses onto short cycles and a fixed heuristic ("the start's eventual cycle node") scores 0.59-0.66,
# above every trained model. Tables are therefore single random N-cycles (a fresh random cyclic order per
# example): every hop moves to a new node, and no hop-free heuristic beats 1/N except one-hop at k = 1 mod N.
C_N = 10
C_KMAX = 32
C_DIM = C_N * C_N + C_N + 1     # adjacency (row i one-hot f(i)), start one-hot, last channel: hop flag or k/KMAX
C_CLASSES = C_N


def configure_pointer(n: int):
    """Set the node count for task C (one process = one run, so module-level state is safe)."""
    if not isinstance(n, int) or isinstance(n, bool) or not 2 <= n <= 128:
        raise ValueError("pointer node count must be an integer in [2, 128]")
    global C_N, C_DIM, C_CLASSES, C_SEQ_DIM
    C_N, C_CLASSES = n, n
    C_DIM = n * n + n + 1
    C_SEQ_DIM = 3 * n + 3


def _table_hash(f: np.ndarray) -> bytes:
    return hashlib.blake2b(f.astype(np.int8).tobytes(), digest_size=8).digest()


def _random_cycles(rng, B):
    order = np.argsort(rng.random((B, C_N)), axis=1)          # random cyclic order of the N nodes
    f = np.empty((B, C_N), np.int64)
    f[np.arange(B)[:, None], order] = np.roll(order, -1, axis=1)
    return f


@lru_cache(maxsize=8)
def _allowed_cycles(n, excluded):
    allowed = []
    for tail in itertools.permutations(range(1, n)):
        order = np.array((0,) + tail)
        table = np.empty(n, np.int64)
        table[order] = np.roll(order, -1)
        if _table_hash(table) not in excluded:
            allowed.append(table)
    if not allowed:
        raise ValueError(f"No training cycles remain for C_N={n}: "
                         "evaluation exclusions cover every table")
    return np.stack(allowed)


def pointer_inputs(b: "Batch", mode: str) -> torch.Tensor:
    """mode 'flags': (KMAX, B, d) with the last channel = 1 on the first k steps (fixed-depth setting).
    mode 'k': (1, B, d) with the last channel = k/KMAX (adaptive setting; the model decides when to stop)."""
    x = b.x[0]
    if mode == "k":
        x = x.clone(); x[:, -1] = torch.from_numpy(b.meta["k"] / C_KMAX).float()
        return x[None]
    T = C_KMAX
    xs = x[None].repeat(T, 1, 1)
    ks = torch.from_numpy(b.meta["k"])
    xs[:, :, -1] = (torch.arange(T)[:, None] < ks[None, :]).float()
    return xs


C_SEQ_DIM = 3 * C_N + 3    # src one-hot, dst one-hot, start one-hot, [read flag, query flag, hop flag or k]


def pointer_seq_inputs(b: "Batch", mode: str, order_seed: int = 0) -> torch.Tensor:
    """Sequential presentation: N edge steps (src, dst) in a random order, one step showing the start node,
    then (mode 'flags') KMAX steps with the hop flag on the first k, or (mode 'k') nothing more: the start
    step also carries k/KMAX and the model thinks with that step repeated (adaptive setting)."""
    f, start, ks = b.meta["f"], b.meta["start"], b.meta["k"]
    B = len(start)
    rng = np.random.default_rng(order_seed)
    T = C_N + 1 + (C_KMAX if mode == "flags" else 0)
    x = np.zeros((T, B, C_SEQ_DIM), np.float32)
    for bi in range(B):
        for t, src in enumerate(rng.permutation(C_N)):
            x[t, bi, src] = 1; x[t, bi, C_N + f[bi, src]] = 1; x[t, bi, 3 * C_N] = 1
    x[C_N, np.arange(B), 2 * C_N + start] = 1
    x[C_N, :, 3 * C_N + 1] = 1
    if mode == "flags":
        steps = np.arange(C_KMAX)[:, None] < ks[None, :]
        x[C_N + 1:, :, 3 * C_N + 2] = steps
    else:
        x[C_N, :, 3 * C_N + 2] = ks / C_KMAX
    return torch.from_numpy(x)


def gen_pointer(rng: np.random.Generator, B: int, ks: np.ndarray, exclude: set | None = None) -> Batch:
    """f is a single random N-cycle per example. ks: hop counts. Tables in `exclude` are resampled."""
    f = _random_cycles(rng, B)
    if exclude:
        # Small-table probes can exclude the entire (N-1)! table space.
        # Enumerate it exactly rather than hanging in rejection sampling.
        if math.factorial(C_N - 1) <= 5040:
            allowed = _allowed_cycles(C_N, frozenset(exclude))
            f = allowed[rng.integers(len(allowed), size=B)]
        else:
            for b in range(B):
                for attempt in range(10000):
                    if _table_hash(f[b]) not in exclude:
                        break
                    f[b] = _random_cycles(rng, 1)[0]
                else:
                    raise ValueError("Pointer exclusion sampling exhausted 10000 attempts; "
                                     "reduce exclusions or increase the node count")
    start = rng.integers(0, C_N, B)
    cur = start.copy()
    for step in range(int(ks.max())):
        move = ks > step
        cur[move] = f[np.arange(B), cur][move]
    x = np.zeros((B, C_DIM), np.float32)
    adj = np.zeros((B, C_N, C_N), np.float32)
    adj[np.arange(B)[:, None], np.arange(C_N)[None, :], f] = 1
    x[:, : C_N * C_N] = adj.reshape(B, -1)
    x[np.arange(B), C_N * C_N + start] = 1
    x[:, -1] = ks / C_KMAX
    one_hop = f[np.arange(B), start]
    meta = dict(k=ks.copy(), one_hop_correct=(one_hop == cur), start=start, f=f)
    return Batch(torch.from_numpy(x)[None], torch.from_numpy(cur), meta)   # x: (1, B, d), repeated by model


def pointer_test_sets(seed: int, per_k: int):
    rng = np.random.default_rng(seed)
    sets = {}
    for name, lo, hi in [("k1-8", 1, 8), ("k9-16", 9, 16), ("k17-32", 17, 32)]:
        ks = np.repeat(np.arange(lo, hi + 1), per_k)
        sets[name] = gen_pointer(rng, len(ks), ks)
    hashes = {_table_hash(f) for s in sets.values() for f in s.meta["f"]}
    return sets, hashes


def sample_pointer_train(rng, B, exclude):
    return gen_pointer(rng, B, rng.integers(1, 9, B), exclude)


# ------------------------------------------------------------------ D: sequential MNIST
def mnist_sequences(root: str, train: bool, permute_seed: int | None):
    import torchvision
    ds = torchvision.datasets.MNIST(root, train=train, download=False)
    img = ds.data.float().div(255.0).unsqueeze(1)
    img = torch.nn.functional.avg_pool2d(img, 2).reshape(len(ds), -1)   # 14x14 -> 196 steps
    perm = None
    if permute_seed is not None:
        perm = torch.from_numpy(np.random.default_rng(permute_seed).permutation(196))
        img = img[:, perm]
    return img, ds.targets.clone(), perm


def mnist_batch(img: torch.Tensor, y: torch.Tensor, idx: torch.Tensor) -> Batch:
    x = img[idx].T.unsqueeze(-1)       # (196, B, 1)
    return Batch(x, y[idx], dict())
