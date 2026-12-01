"""Cyber threat environment (demo-only scenario, src stays pure).

A Seasons-compatible demand environment for the observatory: each
regime is an attack campaign, each sample is one telemetry window
from a monitored estate, and the target is incident risk. Cells
(TinyNets in src) learn to predict risk; regimes rotate which signal
family pays, so a sensor that was useful can go stale mid-campaign
— the same developmental pressure as Seasons, in SOC clothing.

Features (x, 4-dim, roughly [-1, 1]):
  x0 auth anomaly        (failed logins, impossible travel)
  x1 traffic spike       (volume / fan-out anomaly)
  x2 file entropy        (encryption-like file churn)
  x3 lateral movement    (east-west connection novelty)

Target y = risk = a*auth_net(x0,x1) + b*host_net(x2,x3) + coupling,
with regime weights (a, b) and input-range shifts. Labels exist only
in generated samples for scoring (train/probe split, as Seasons);
cell selection never sees them. QUAL seeds sealed, as in src.
"""
import hashlib
import math
import random

from brainos.ecology.seasons import QUAL_SEEDS, g1, g2, interact

__all__ = ["CyberSeasons", "REGIMES", "SCHEDULE", "INTEL"]

# regime -> (auth_weight, host_weight, input_lo, input_hi)
REGIMES = {
    "baseline": (0.4, 0.4, -1.0, 1.0),
    "phishing": (1.0, 0.2, -1.0, 1.0),      # identity-led
    "ddos": (0.2, 1.0, -1.0, 1.0),          # network-led (via host net)
    "ransomware": (0.3, 1.0, -0.4, 1.6),    # endpoint-led, shifted range
    "insider": (1.0, 0.6, -0.4, 1.6),       # auth + lateral, shifted
    "supply-chain": (0.7, 0.7, -1.0, 1.0),  # mixed, balanced
}
SCHEDULE = ("baseline", "phishing", "baseline", "ddos",
            "ransomware", "insider", "supply-chain", "baseline")

# Demo-side threat intel per regime (scenario labels, not src data).
INTEL = {
    "baseline": {"tactic": "recon / background noise",
                 "severity": 1, "playbook": "monitor; tune sensors"},
    "phishing": {"tactic": "initial access — credential phishing",
                 "severity": 3,
                 "playbook": "force password reset; hunt mailbox rules"},
    "ddos": {"tactic": "impact — network denial of service",
             "severity": 3,
             "playbook": "rate-limit upstream; shed non-critical load"},
    "ransomware": {"tactic": "impact — data encrypted for impact",
                   "severity": 5,
                   "playbook": "isolate endpoints; freeze backups; "
                               "declare incident"},
    "insider": {"tactic": "collection / exfiltration by insider",
                "severity": 4,
                "playbook": "step-up auth; snapshot access logs; "
                            "legal/HR hold"},
    "supply-chain": {"tactic": "initial access — trusted relationship",
                     "severity": 4,
                     "playbook": "pin vendor builds; verify signatures; "
                                 "segment vendor access"},
}


def _eff_seed(*keys):
    eff = int(hashlib.sha256(repr(keys).encode()).hexdigest(), 16)
    return eff % (2 ** 31)


class CyberSeasons:
    """Drop-in Seasons duck-type: schedule() + train_block()."""

    name = "cyber"

    def __init__(self, n_train=240, noise=0.05):
        self.n_train = n_train
        self.noise = noise

    def _samples(self, regime, n, seed):
        a, b, lo, hi = REGIMES[regime]
        rng = random.Random(_eff_seed("cyber", regime, seed))
        out = []
        for _ in range(n):
            x = [rng.uniform(lo, hi) for _ in range(4)]
            y = (a * g1(x[0], x[1]) + b * g2(x[2], x[3])
                 + interact(*x) + rng.gauss(0.0, self.noise))
            out.append((x, y))
        return out

    def train_block(self, regime, seed, salt=0):
        if seed in QUAL_SEEDS:
            raise ValueError("QUAL seed sealed: no training data")
        data = self._samples(regime, self.n_train, (seed, salt))
        k = int(len(data) * 0.7)
        return data[:k], data[k:]  # train, held-back probe

    def schedule(self):
        return list(SCHEDULE)
