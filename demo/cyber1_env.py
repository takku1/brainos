"""Cyber-1a environment (doc 73): phenomena, not departments.

Demo-only. Detection stage: the organism assesses risk for alerts
of ten attack techniques from partial, noisy telemetry across four
sources plus two entity attributes. It is never told how security
is organized. Techniques are generated from FIVE latent mechanisms
(evaluator-only ground truth), so shared structure exists to be
discovered and organization can pay.

Observation x (15 inputs, roughly [-1, 1]; a whole source can be
missing for a sample -> zeros, partial observability):
  auth      0 failed-login rate      1 geo anomaly
            2 privilege change       3 session anomaly
  network   4 east-west novelty      5 outbound volume
            6 beacon periodicity     7 port-scan activity
  endpoint  8 process anomaly        9 file-entropy churn
           10 persistence artifacts
  vuln     11 exposed-vuln score    12 exploit attempts
  entity   13 asset criticality     14 identity privilege

Latent mechanisms (functions of their own source; entity
attributes modulate): credential-abuse (auth), malware-execution
(endpoint), propagation (network east-west/scan), data-staging
(network outbound/beacon), exploitation (vuln). Each technique is a
dominant mechanism plus a weaker secondary one and its own twist,
so techniques sharing a mechanism cooperate without being copies.

LATENT (dominant mechanism per technique) and HUMAN (a common
human domain map) are evaluator-side references only: never
inputs, labels, rewards, or roles for the developmental arm.
"""
import hashlib
import math
import random

__all__ = ["TECHNIQUES", "LATENT", "HUMAN", "N_IN", "samples",
           "MECHANISMS"]

N_IN = 15
SOURCES = {"auth": (0, 1, 2, 3), "network": (4, 5, 6, 7),
           "endpoint": (8, 9, 10), "vuln": (11, 12)}
MISSING_P = 0.15
NOISE = 0.05


def _cred(x):
    return (math.sin(1.6 * x[0]) + 0.8 * x[1] * x[3]
            + 0.5 * x[2] * (1 + x[14]))


def _mal(x):
    return 0.9 * x[8] * x[9] + 0.7 * math.tanh(2 * x[10]) - 0.3 * x[9] ** 2


def _prop(x):
    return 0.9 * math.sin(1.4 * x[4]) * (1 + 0.5 * x[13]) + 0.6 * x[7] ** 2


def _stage(x):
    return 0.8 * x[5] * x[6] + 0.6 * math.cos(1.8 * x[5])


def _expl(x):
    return 0.9 * x[11] * x[12] + 0.5 * x[12] * (1 + x[13]) - 0.3 * x[11]


MECHANISMS = {"credential-abuse": _cred, "malware-execution": _mal,
              "propagation": _prop, "data-staging": _stage,
              "exploitation": _expl}

# technique -> (dominant, secondary, twist sign, twist scale)
TECHNIQUES = {
    "phishing": ("credential-abuse", "malware-execution", 1.0, 1.0),
    "password-spray": ("credential-abuse", None, 1.0, 0.8),
    "priv-escalation": ("credential-abuse", "exploitation", 1.0, 1.2),
    "ransomware": ("malware-execution", "propagation", 1.0, 1.1),
    "cryptomining": ("malware-execution", None, 1.0, 0.9),
    "lateral-movement": ("propagation", "credential-abuse", 1.0, 1.0),
    "insider": ("data-staging", "credential-abuse", 1.0, 1.0),
    "exfiltration": ("data-staging", "propagation", 1.0, 1.1),
    "web-exploit": ("exploitation", "malware-execution", 1.0, 1.0),
    "supply-chain": ("exploitation", None, 1.0, 0.9),
}

LATENT = {t: v[0] for t, v in TECHNIQUES.items()}
HUMAN = {
    "password-spray": "identity-and-access",
    "priv-escalation": "identity-and-access",
    "insider": "identity-and-access",
    "ransomware": "endpoint-security",
    "cryptomining": "endpoint-security",
    "lateral-movement": "network-security",
    "exfiltration": "network-security",
    "web-exploit": "vulnerability-management",
    "supply-chain": "vulnerability-management",
    "phishing": "security-awareness",
}


def _seed(*keys):
    return int(hashlib.sha256(repr(("cyber1",) + keys).encode())
               .hexdigest(), 16) % (2 ** 31)


def _target(tech, x):
    dom, sec, sign, scale = TECHNIQUES[tech]
    y = scale * MECHANISMS[dom](x)
    if sec is not None:
        y += 0.3 * MECHANISMS[sec](x)
    return sign * y


def samples(tech, n, *key):
    """n (x, y) pairs for one technique's alerts. Deterministic per
    key. A whole telemetry source is missing (zeros) with
    probability MISSING_P per sample; the target is computed from
    the true (unobserved) state, so missing data costs accuracy."""
    rng = random.Random(_seed(tech, *key))
    out = []
    for _ in range(n):
        true = [rng.uniform(-1, 1) for _ in range(N_IN)]
        y = _target(tech, true) + rng.gauss(0.0, NOISE)
        x = list(true)
        for idx in SOURCES.values():
            if rng.random() < MISSING_P:
                for i in idx:
                    x[i] = 0.0
        out.append((x, y))
    return out
