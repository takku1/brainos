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

from brainos.ecology.seasons import Seasons, g1, g2, interact

__all__ = ["CyberSeasons", "ProceduralCyber", "REGIMES", "SCHEDULE", "INTEL"]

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


class CyberSeasons(Seasons):
    """Seasons with cyber campaigns: own regimes, seed derivation and schedule.

    train_block (70/30 split, sealed QUAL seeds, recurrence salt) is inherited.
    """

    name = "cyber"

    def __init__(self, n_train=240, noise=0.05):
        super().__init__(n_train=n_train, noise=noise)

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

    def schedule(self):
        return list(SCHEDULE)


class ProceduralCyber(Seasons):
    """Uncatalogued context stream; task handles are not learned concepts.

    Four observable channels keep the existing Forest contract. Random
    projections, nonlinearities and coupling vary continuously rather than
    selecting named security professions. Every fourth block revisits a
    recent context; parameters are reconstructible from its integer handle.
    No generator parameters or scenario truth enter a cell's input.
    """

    name = "cyber"
    window = 32
    block_cycles = 24

    def __init__(self, n_train=240, noise=0.05):
        super().__init__(n_train=n_train, noise=noise)
        self.cycle = 0
        self.current = "context-0"

    def regime_at(self, cycle):
        if type(cycle) is not int or cycle < 0:
            raise ValueError("nonnegative integer cycle required")
        self.cycle = cycle
        block = cycle // self.block_cycles
        latest = block - (block + 1) // 4
        if block and block % 4 == 3:
            rng = random.Random(_eff_seed("cyber-open-recurrence-v1", block))
            latest = rng.randrange(max(0, latest - self.window + 1), latest + 1)
        self.current = "context-%d" % latest
        return self.current

    def schedule(self):
        block = self.cycle // self.block_cycles
        block -= (block + 1) // 4
        return ["context-%d" % i
                for i in range(max(0, block - self.window + 1), block + 1)]

    @staticmethod
    def _index(regime):
        if not isinstance(regime, str) or not regime.startswith("context-"):
            raise ValueError("unknown procedural context")
        index = int(regime[8:])
        if index < 0 or regime != "context-%d" % index:
            raise ValueError("invalid procedural context")
        return index

    def _samples(self, regime, n, seed):
        index = self._index(regime)
        physics = random.Random(_eff_seed("cyber-open-physics-v1", index))
        # Sparse/dense mixtures and arbitrary projections allow cross-channel
        # specializations, including patterns outside the old {0,1}/{2,3} split.
        weights = [[physics.uniform(-1, 1) if physics.random() < .65 else 0.0
                    for _ in range(4)] for _ in range(4)]
        amplitudes = [physics.uniform(-1, 1) for _ in range(4)]
        shifts = [physics.uniform(-.5, .5) for _ in range(4)]
        coupling = physics.uniform(-.4, .4)
        rng = random.Random(_eff_seed("cyber-open-samples-v1", index, seed))
        out = []
        for _ in range(n):
            x = [rng.uniform(-1, 1) + s for s in shifts]
            z = [sum(w * v for w, v in zip(row, x)) for row in weights]
            y = sum(a * math.sin(2 * v) for a, v in zip(amplitudes, z))
            y += coupling * x[index % 4] * x[(index + 1) % 4]
            out.append((x, y + rng.gauss(0, self.noise)))
        return out

    def intel(self, regime):
        self._index(regime)
        return {"tactic": "unclassified telemetry context",
                "severity": 1 + _eff_seed("cyber-open-severity-v1", regime) % 5,
                "playbook": "measure outcomes; investigate unexplained telemetry"}
