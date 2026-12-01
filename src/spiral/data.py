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
                while rng.random() < density:
                    s.append(A_KEYS + A_VALS + rng.integers(0, A_DIST))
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
            while rng.random() < noise:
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
C_N = 8
C_KMAX = 32
C_DIM = C_N * C_N + C_N + 1     # adjacency (row i one-hot f(i)), start one-hot, k/KMAX scalar
C_CLASSES = C_N


def _table_hash(f: np.ndarray) -> bytes:
    return hashlib.blake2b(f.astype(np.int8).tobytes(), digest_size=8).digest()


def gen_pointer(rng: np.random.Generator, B: int, ks: np.ndarray, exclude: set | None = None) -> Batch:
    """f is a uniformly random function on N nodes (fresh per example, so node roles are not reusable).
    ks: hop counts per example. Tables in `exclude` (test hashes) are resampled."""
    f = rng.integers(0, C_N, (B, C_N))
    if exclude:
        for b in range(B):
            while _table_hash(f[b]) in exclude:
                f[b] = rng.integers(0, C_N, C_N)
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
