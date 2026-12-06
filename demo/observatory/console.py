"""OperatorConsole: the one owner of the operator command vocabulary.

Every operator command arrives here (HTTP /api/control, the crash-loop
breaker, tests): it is validated, applied to the setting's owner,
journaled as an "operator-*" event and appended to the run manifest's
interventions. Autonomous controllers (routing, legacy DevOps, measured
development) record their interventions through the same op() journal,
so the manifest lists every intervention in one place.

The console owns no run state. Run settings (pacing, pin, income,
reserve cap, shares, auto-regulation) stay on the engine, which
checkpoints them and which the Treasury and regulator read; measurement
cadence belongs to Measurement; budgets belong to the Treasury; opening
a fresh run belongs to the engine, which composes every service.
"""
import time

from ._shared import EDGE_MODES, ENVIRONMENTS, _guard_seed
from brainos.kernel.contracts import Refused

CYBER_MODES = ("procedural", "fixture")


def check_workers(workers):
    """Training workers: an integer in 1..32, or ValueError."""
    if type(workers) is not int or not 1 <= workers <= 32:
        raise ValueError("training_workers must be an integer in 1..32")
    return workers


class OperatorConsole:
    def __init__(self, engine):
        self.e = engine
        self._commands = {
            "pause": self._pause, "resume": self._resume,
            "speed": self._speed, "pin": self._pin, "topup": self._topup,
            "sunlight": self._sunlight, "economics": self._economics,
            "auto_regulate": self._auto_regulate, "fresh": self._fresh,
            "save": self._save, "restore": self._restore,
            "reclaim": self._reclaim, "replay": self._replay,
            "telemetry_clear": self._telemetry_clear,
            "goal0_run": self._goal0_run,
            "research_request": self._research_request,
        }

    # ---------------- intervention journal ----------------
    def op(self, kind, **fields):
        """Journal one intervention and append it to the run manifest."""
        e = self.e
        with e.store.transaction():
            e.store.event("operator-" + kind, cycle=e.forest.cycle, **fields)
        e.manifest["interventions"].append(
            {"cycle": e.forest.cycle, "op": kind, "fields": fields,
             "t": time.time()})

    # ---------------- command dispatch ----------------
    def control(self, op, args):
        """Apply one operator command; return the operator snapshot after
        it (a manual step returns that cycle's snapshot instead)."""
        e = self.e
        with e.lock:
            if e.integration_profile is not None and op in ('fresh', 'replay'):
                raise Refused('named integration profile requires a new isolated directory; legacy reset/replay is unsupported')
            if op == "step":
                self.op("step")
                return e.step_one()
            command = self._commands.get(op)
            if command is None:
                raise ValueError("unknown op")
            result = command(args)
            e.fail_streak = 0     # a human is driving; fault clears only
            snap = e.operator_snapshot(competence_history=True)
            e.viewers.broadcast({"type": "snapshot", "snapshot": snap})
            if result is not None:
                snap["control_result"] = result
            return snap

    def _pause(self, args):
        self.e.running = False
        self.op("pause")

    def _resume(self, args):
        self.e.running = True
        self.op("resume")

    def _speed(self, args):
        self.e.speed = max(0.1, min(20.0, float(args.get("v", 1))))
        self.op("speed", v=self.e.speed)

    def _pin(self, args):
        name = args.get("regime")
        sched = self.e.forest.seasons.schedule()
        if name is not None and name not in sched:
            raise ValueError("unknown regime for current environment")
        self.e.pinned = name
        self.op("pin", regime=name)

    def _topup(self, args):
        e = self.e
        flops = int(args.get("flops", 1_000_000))
        if flops <= 0:
            raise ValueError("topup must be positive")
        e.capacity += flops
        e.reserve_cap += flops
        avail, _ = e.treasury.fund(flops)
        self.op("topup", flops=flops, reserve_before=avail)

    def _sunlight(self, args):
        e = self.e
        if "on" in args:
            e.sun_on = bool(args["on"])
        if "income" in args:
            e.income = max(0, int(args["income"]))
        if "cap" in args:
            e.reserve_cap = max(0, int(args["cap"]))
        self.op("sunlight", on=e.sun_on, income=e.income, cap=e.reserve_cap)

    def _economics(self, args):
        e, m = self.e, self.e.measurement
        if "comm_share" in args:
            v = args["comm_share"]
            e.comm_share = (None if v is None
                            else min(1.0, max(0.0, float(v))))
            e.organ_reg.organism_comm_share = None
        if "science_every" in args:
            m.science_every = max(1, int(args["science_every"]))
        self.op("economics", comm_share=e.comm_share,
                science_every=m.science_every)

    def _auto_regulate(self, args):
        e = self.e
        e.auto_regulate = bool(args.get("on", True))
        e.organ_reg.auto_regulate = e.auto_regulate
        self.op("auto-regulate", on=e.auto_regulate)

    def _fresh(self, args):
        """A fresh run on the same store. Arguments are checked in order
        and the seed is taken first (a later refusal keeps it)."""
        e = self.e
        seed = int(args.get("seed_start", e.seed_start + 1000))
        _guard_seed(seed)
        e.seed_start = seed
        edge_mode = str(args.get("edge_mode", e.edge_mode))
        if edge_mode not in EDGE_MODES:
            raise ValueError("unknown edge mode")
        growth = bool(args.get("growth", e.growth))
        env_name = str(args.get("env", e.env_name))
        if env_name not in ENVIRONMENTS:
            raise ValueError("unknown environment")
        measured = e.development == "measured"
        cyber_mode = args.get("cyber_mode", (
            "procedural" if measured else "fixture"))
        workers = args.get("training_workers", (
            2 if env_name == "cyber" and measured else 1))
        if cyber_mode not in CYBER_MODES:
            raise ValueError("unknown cyber mode")
        check_workers(workers)
        e.cyber_mode, e.training_workers = cyber_mode, workers
        e.edge_mode, e.growth = edge_mode, growth
        e.open_fresh_run(seed, env_name)
        self.op("fresh", seed_start=seed, edge_mode=edge_mode,
                growth=growth, env=env_name)

    def _save(self, args):
        name = str(args.get("name", "manual"))
        self.e._save_checkpoint(name)
        self.op("save", name=name)

    def _restore(self, args):
        name = str(args.get("name", "manual"))
        self.e._restore_checkpoint(name)
        self.op("restore", name=name)

    def _reclaim(self, args):
        counts = self.e.treasury.reclaim()
        self.op("reclaim", **counts)

    def _replay(self, args):
        e = self.e
        depth = int(args.get("cycles", len(e.manifest["cycles"])))
        e._replay(depth)
        self.op("replay", cycles=depth)

    def _telemetry_clear(self, args):
        self.e.monitor.telemetry.clear()
        self.op("telemetry-clear")

    def _goal0_run(self, args):
        # Governed Goal-0 sequential probe in a temp store; never touches
        # the live DB or spent/sealed seeds. Async: results land in the
        # monitor's goal0_cache (about a minute).
        started = self.e.monitor.start_goal0_probe()
        self.op("goal0-run", started=started)

    def _research_request(self, args):
        e = self.e
        ticket = e.framework.request(args.get('regime') or e._regime(),
                                     requester='operator')
        self.op('research-request', key=ticket['key'], status=ticket['status'])
        return dict(status=ticket['status'], key=ticket['key'])
