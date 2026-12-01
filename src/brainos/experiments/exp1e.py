"""Slice E3 evidence run: executes docs/current/16-prereg-e3.md.

Composition (F-C, experimental flag) vs routing-only (F0), additive
consult (F-E), and matched capacity (F-P) on product + overlap
controls, full views, 12 cycles, 4 replicates. Runs through
Runtime.open_forest: the integrated governance path (shared store +
authority, carved training budget), not standalone scripts.
Analysis on MEASURE pools only. QUAL 903/904 never touched.
"""
import json
import os
import tempfile
from pathlib import Path

from brainos.ecology.controls import ENVS
from brainos.ecology.complement import compositional_index
from brainos.app.runtime import Runtime
from brainos.ecology.seasons import MEASURE_SEEDS

CAP = 12_000_000
POOL = 200_000_000
REPLICATES = (21, 77, 133, 7)
CYCLES = 12
N_NETS = 6

ARMS = {
    "F0": dict(arm="F0", edge_mode="none"),
    "F-E": dict(arm="F-E", edge_mode="learned"),
    "F-C": dict(arm="F-E", edge_mode="compose"),
    "F-P": dict(arm="F-P", edge_mode="none", hidden=7),
}


def run_arm(env_name, arm, init_seed, tmp):
    from brainos.experiments.exp1bc import analyze
    env = ENVS[env_name]()
    rt = Runtime(str(Path(tmp) / ("e3-%s-%s-%d.db" % (env_name, arm,
                                                      init_seed))),
                 flops_capacity={"flops": POOL})
    f, bid = rt.open_forest(n_nets=N_NETS, capacity={"flops": CAP},
                            seed=init_seed, seasons=env, **ARMS[arm])
    for c in range(CYCLES):
        f.run_cycle("main", 1000 + c)
    qual = env.qual_set(MEASURE_SEEDS[0]) + env.qual_set(
        MEASURE_SEEDS[1])
    a = analyze(f, rt.store, qual,
                "%s/%s/%d" % (env_name, arm, init_seed))
    a["interface_params"] = sum(
        n.n_params() for n in f.nets) + sum(
        e.interface_params() for e in f.edges.values()
        if e.state == "active")
    rt.close()
    return a


def main():
    tmp = tempfile.mkdtemp()
    out = {}
    for env_name in ("product", "overlap"):
        for arm in ("F0", "F-E", "F-C", "F-P"):
            key = "%s/%s" % (env_name, arm)
            out[key] = {}
            for init_seed in REPLICATES:
                a = run_arm(env_name, arm, init_seed, tmp)
                out[key][str(init_seed)] = a
                print("%s/%d deploy=%.4f oracle=%.4f compidx=%.3f "
                      "act=%d params=%d train=%d" % (
                          key, init_seed, a["deploy_global"],
                          a["oracle_bound"], a["complementarity"],
                          a["active"], a["interface_params"],
                          a["spent_train"]), flush=True)
    # compositional framing: joint deployable vs best solo
    for env_name in ("product", "overlap"):
        solo = min(out["%s/F0" % env_name][r]["best_solo"]
                   for r in out["%s/F0" % env_name])
        oracle = min(out["%s/F0" % env_name][r]["oracle_bound"]
                     for r in out["%s/F0" % env_name])
        for r in out["%s/F-C" % env_name]:
            j = out["%s/F-C" % env_name][r]["deploy_global"]
            out["%s/F-C" % env_name][r]["compositional_index"] = \
                compositional_index(solo, j, oracle)
    here = os.path.abspath(__file__)  # .../src/brainos/exp1e.py
    root = os.path.dirname(os.path.dirname(os.path.dirname(here)))
    outdir = os.path.join(root, "results", "forest-1e3")
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "report.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/forest-1e3/report.json (QUAL NOT executed)",
          flush=True)


if __name__ == "__main__":
    main()
