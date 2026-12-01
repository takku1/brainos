"""Tiny Forest visualizer demo (throwaway, stdlib only).

Runs a small Forest for a few cycles and shows what happens:
  - terminal: per-cycle probe MSE per net + active-edge count (ASCII bars)
  - browser: demo/forest_demo.html with an SVG cell/edge graph + loss curves

Usage (from repo root):
    py demo/visualizer.py [--cycles 12] [--nets 6] [--seed 11]

Nothing here is part of the kernel; it lives outside src/ on purpose.
"""
import argparse
import math
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from brainos.kernel.authority import Authority  # noqa: E402
from brainos.ecology.forest import Forest  # noqa: E402
from brainos.kernel.resources import Budgets  # noqa: E402
from brainos.kernel.store import Store  # noqa: E402


def run(nets=6, cycles=12, seed=11, capacity=2_000_000):
    tmp = tempfile.mkdtemp(prefix="forest-demo-")
    store = Store(str(Path(tmp) / "demo.db"))
    auth = Authority(store)
    bud = Budgets(store)
    bid = bud.create("operator", {"flops": capacity})
    forest = Forest(store, auth, bud, bid, "operator", seed=seed,
                    n_nets=nets, hidden=4, arm="F-E", edge_mode="learn")
    regimes = forest.seasons.schedule()
    history = []  # per cycle: {mse: {id: v}, active: int, regime: str}
    for c in range(cycles):
        regime = regimes[c % len(regimes)]
        train, probe = forest.seasons.train_block(regime, seed + c)
        forest.phase1(train, probe)
        for nid in forest._pick():
            net = forest.by_id[nid]
            delta, _, ran = forest._train_slot(net, train, probe)
            if not ran:
                continue
            flops = forest.epochs * len(train) * net.n_params()
            forest.rho[nid] = 0.7 * forest.rho[nid] + 0.3 * (delta / max(1, flops))
            forest.probe[nid] = forest._eval_consult(net, probe)
            forest.last_trained[nid] = forest.cycle
            forest.slot_counts[nid] += 1
        forest.cycle += 1
        history.append({
            "cycle": c,
            "regime": regime,
            "mse": {nid: forest._eval_consult(forest.by_id[nid], probe)
                    for nid in forest.by_id},
            "active": sum(1 for e in forest.edges.values() if e.state == "active"),
            "states": {e.id: e.state for e in forest.edges.values()},
        })
    return forest, history


def bar(v, vmax, width=24):
    n = 0 if vmax <= 0 else min(width, int(width * v / vmax))
    return "#" * n + "." * (width - n)


def report(forest, history):
    vmax = max(v for h in history for v in h["mse"].values())
    print(f"cycles={len(history)} nets={len(forest.nets)} "
          f"edges={len(forest.edges)} active={history[-1]['active']}")
    print(f"{'cyc':>3} {'regime':<10} {'avg_mse':>8}  "
          f"{'best_net':<12} active  loss-map (each # = one net)")
    for h in history:
        mses = h["mse"]
        avg = sum(mses.values()) / len(mses)
        best = min(mses, key=mses.get)
        cells = " ".join(f"{nid}:{bar(v, vmax, 10)} {v:.3f}" for nid, v in sorted(mses.items()))
        print(f"{h['cycle']:>3} {h['regime']:<10} {avg:>8.4f}  "
              f"{best}@{mses[best]:.3f}   {h['active']:>3}    {cells}")
    print("\nedges (final state):")
    for e in sorted(forest.edges.values(), key=lambda e: e.id):
        print(f"  {e.id:<10} {e.state:<8} w={e.w:+.3f} sends={e.sends}")
    print("\nslots trained per net:", dict(forest.slot_counts))


def write_html(forest, history, out):
    ids = [n.id for n in forest.nets]
    n = len(ids)
    cx, cy, R = 260, 170, 120
    pos = {nid: (cx + R * math.cos(2 * math.pi * i / n - math.pi / 2),
                 cy + R * math.sin(2 * math.pi * i / n - math.pi / 2))
           for i, nid in enumerate(ids)}
    colors = {"active": "#2ca02c", "proposed": "#999", "dormant": "#d62728",
              "retired": "#444"}

    edges_svg = []
    for e in forest.edges.values():
        x1, y1 = pos[e.source]
        x2, y2 = pos[e.target]
        c = colors.get(e.state, "#999")
        w = 2.5 if e.state == "active" else 1.0
        edges_svg.append(
            f'<line x1="{x1:.0f}" y1="{y1:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" '
            f'stroke="{c}" stroke-width="{w}" opacity="0.8">'
            f'<title>{e.id} {e.state} w={e.w:.3f}</title></line>')

    nodes_svg = []
    for nid in ids:
        x, y = pos[nid]
        mse = history[-1]["mse"][nid]
        nodes_svg.append(
            f'<g><circle cx="{x:.0f}" cy="{y:.0f}" r="26" fill="#1f77b4" '
            f'fill-opacity="0.85" stroke="#fff" stroke-width="2">'
            f'<title>{nid} mse={mse:.4f}</title></circle>'
            f'<text x="{x:.0f}" y="{y - 2:.0f}" text-anchor="middle" '
            f'fill="#fff" font-size="13">{nid}</text>'
            f'<text x="{x:.0f}" y="{y + 13:.0f}" text-anchor="middle" '
            f'fill="#fff" font-size="10">{mse:.3f}</text></g>')

    # loss curves: one polyline per net over cycles
    W, H, pad = 520, 180, 30
    allv = [v for h in history for v in h["mse"].values()]
    lo, hi = min(allv), max(allv)
    span = max(hi - lo, 1e-9)
    C = len(history)
    palette = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd",
               "#8c564b", "#e377c2", "#7f7f7f"]

    def xy(c, v):
        x = pad + (W - 2 * pad) * (c / max(1, C - 1))
        y = pad + (H - 2 * pad) * (1 - (v - lo) / span)
        return f"{x:.1f},{y:.1f}"

    curves = []
    for i, nid in enumerate(ids):
        pts = " ".join(xy(h["cycle"], h["mse"][nid]) for h in history)
        curves.append(
            f'<polyline points="{pts}" fill="none" '
            f'stroke="{palette[i % len(palette)]}" stroke-width="2">'
            f'<title>{nid}</title></polyline>')

    legend = "".join(
        f'<span style="color:{palette[i % len(palette)]}">\u25a0 {nid}</span> '
        for i, nid in enumerate(ids))

    html = f"""<!doctype><html><head><meta charset="utf-8">
<title>Forest demo — {C} cycles, {n} nets</title></head>
<body style="font-family:sans-serif;max-width:560px;margin:24px auto">
<h2>Forest demo — {C} cycles, {n} nets, {history[-1]['active']} active edges</h2>
<svg width="520" height="340" style="border:1px solid #ccc">
{chr(10).join(edges_svg)}
{chr(10).join(nodes_svg)}
</svg>
<p style="font-size:12px">green = active edge, grey = proposed, red = dormant.
Hover a node/edge for numbers.</p>
<h3>Probe MSE per cycle</h3>
<svg width="520" height="180" style="border:1px solid #ccc">
{chr(10).join(curves)}
</svg>
<p style="font-size:13px">{legend}</p>
<p style="font-size:12px;color:#666">log range {lo:.4f} – {hi:.4f}; lower is better.</p>
</body></html>"""
    out.write_text(html, encoding="utf-8")
    print(f"\nwrote {out} — open it in a browser")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cycles", type=int, default=12)
    ap.add_argument("--nets", type=int, default=6)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--html", default="demo/forest_demo.html")
    args = ap.parse_args()
    forest, history = run(args.nets, args.cycles, args.seed)
    report(forest, history)
    write_html(forest, history, Path(args.html))
    forest.store.close()


if __name__ == "__main__":
    main()
