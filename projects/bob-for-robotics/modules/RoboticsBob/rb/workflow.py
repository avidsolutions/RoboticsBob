"""Local, fixed-operation engineering workflow. Never executes a project-supplied file."""

from __future__ import annotations
import os, sys, fcntl, math, shutil, tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from dataclasses import dataclass
from pathlib import Path
from importlib.metadata import version
from .common import VERSION, read, put, require, canonical, sha, files
from . import requirements, monitor, learning, sim

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Stage:
    key: str
    needs: tuple[str, ...]
    skill: str
    disc: str


STAGES = (
    Stage("spec", (), "robotics-lifecycle", "Specify measurable requirements"),
    Stage(
        "mechanical",
        ("spec",),
        "robotics-design",
        "Generate CAD, size components, inspect fit and prepare fabrication",
    ),
    Stage(
        "simulation",
        ("spec", "mechanical"),
        "robotics-simulation",
        "Simulate contact and validate kinematics and dynamics",
    ),
    Stage(
        "controls",
        ("simulation",),
        "robotics-hardware",
        "Check monitor firmware and generate an isolated ROS workspace",
    ),
    Stage(
        "vision",
        ("spec",),
        "robotics-perception",
        "Estimate the cube position from a calibrated RGB-D fixture",
    ),
    Stage(
        "training",
        ("simulation", "vision"),
        "robotics-policy",
        "Fit and test an offline manipulation policy",
    ),
    Stage(
        "qualification",
        ("training", "controls", "mechanical"),
        "robotics-policy",
        "Qualify the candidate and inject failures",
    ),
    Stage(
        "bundle",
        ("qualification",),
        "robotics-lifecycle",
        "Stage an immutable simulation candidate",
    ),
    Stage(
        "operation",
        ("bundle", "vision"),
        "robotics-lifecycle",
        "Load staged model and execute the simulated task",
    ),
    Stage(
        "analysis",
        ("operation",),
        "robotics-operations",
        "Replay the fitted trajectory against joint limits and summarize errors",
    ),
)
ORDER = [x.key for x in STAGES]
BLOCKED = {
    "installed_bob": "UNOBSERVED",
    "physical": "BLOCKED",
    "hil": "BLOCKED",
    "production": "HOLD",
    "fabrication": "HOLD",
}


def software():
    deps = [
        "numpy",
        "torch",
        "mujoco",
        "cadquery",
        "opencv-python-headless",
        "jsonschema",
        "cryptography",
        "onnx",
        "onnxruntime",
        "pyarrow",
    ]
    code = {
        p.relative_to(ROOT).as_posix(): sha(p.read_bytes())
        for p in [
            ROOT / "engine.py",
            ROOT / "partner.py",
            *sorted((ROOT / "rb").rglob("*")),
        ]
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
    }
    return {
        "release": VERSION,
        "engine_sha256": sha(canonical(code)),
        "packages": {k: version(k) for k in deps},
        "python": sys.version.split()[0],
    }


def overview(text):
    p = requirements.interpret(text)
    p["stages"] = (
        [s.__dict__ for s in STAGES] if p["scope"] == "SIMULATION_ONLY" else []
    )
    return p


def event(root, key, status, **fields):
    file = root / "events.jsonl"
    require(
        not file.is_symlink()
        and (not file.exists() or (file.is_file() and file.stat().st_nlink == 1)),
        "bad event log",
    )
    with file.open("ab") as f:
        f.write(
            canonical(
                dict(
                    stage=key,
                    status=status,
                    utc=datetime.now(timezone.utc).isoformat(),
                    **fields,
                )
            )
            + b"\n"
        )


def checkpoint(root, state):
    with tempfile.NamedTemporaryFile(dir=root, delete=False) as f:
        f.write(canonical(state) + b"\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, root / "state.json")


@contextmanager
def exclusive(root):
    require(
        not root.is_symlink()
        and root.is_dir()
        and not root.resolve().is_relative_to(ROOT),
        "choose a separate local project directory",
    )
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def artifact_root(root, key):
    p = root / key
    require(not p.is_symlink() and p.is_dir(), "missing stage or symlink")
    return p


def verify(root: Path, strict=True):
    require(
        root.is_dir() and not root.is_symlink(), "expected a real project directory"
    )
    state = read(root / "state.json")
    require(
        state["gates"] == BLOCKED and state["target"] == "simulation",
        "invalid target or approval claim",
    )
    if strict:
        require(
            state["software"] == software(),
            "source or dependency revision changed, start a new project",
        )
    require(
        type(state["done"]) is list and state["done"] == ORDER[: len(state["done"])],
        "out-of-order stage",
    )
    require(set(state["records"]) == set(state["done"]), "stage ledger mismatch")
    require(state["plan"]["scope"] == "SIMULATION_ONLY", "not a simulation project")
    requirements.validate(state["plan"]["spec"])
    prior = sha(
        canonical(
            {
                k: state[k]
                for k in (
                    "plan",
                    "software",
                    "target",
                    "gates",
                    "extra_sha256",
                    "parent",
                )
            }
        )
    )
    require(prior == state["project"], "project identity mismatch")
    if state["extra_sha256"]:
        require(
            sha(canonical(read(root / "operator.json"))) == state["extra_sha256"],
            "teaching data changed",
        )
    for key in state["done"]:
        record = state["records"][key]
        content = files(artifact_root(root, key))
        require(
            content
            and record["stage"] == key
            and record["artifacts"] == content
            and record["previous"] == prior,
            "artifact changed at " + key,
        )
        prior = sha(canonical(record))
    require(state["head"] == prior, "ledger digest mismatch")
    return state


def start(root: Path, text: str, extra=None, parent=None):
    plan = requirements.interpret(text)
    require(
        plan["scope"] == "SIMULATION_ONLY",
        "concept available, no executable twin for this robot",
    )
    require(
        not root.resolve().is_relative_to(ROOT),
        "choose an output folder outside the package",
    )
    if extra is not None:
        require(
            isinstance(extra, list)
            and len(extra) > 0
            and all(
                isinstance(r, dict) and r.get("source") == "operator" for r in extra
            ),
            "supply measured operator examples only",
        )
        learning.clean(plan["spec"], learning.collect(plan["spec"]) + extra)
    state = dict(
        target="simulation",
        gates=BLOCKED.copy(),
        plan=plan,
        software=software(),
        extra_sha256=sha(canonical(extra)) if extra else None,
        parent=parent,
    )
    uid = sha(canonical(state))
    state.update(project=uid, head=uid, done=[], records={})
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    if extra:
        put(root / "operator.json", extra)
    checkpoint(root, state)
    event(root, "project", "CREATED", revision=uid)
    return state


def gate(spec, root, out, previous=None):
    model = read(root / "training/policy.json")
    score = learning.evaluate(spec, model, read(root / "training/held-out.json"))
    require(
        score["pass"]
        and score["held_out"] == 128
        and model["training_sha256"]
        == sha(canonical(read(root / "training/demonstrations.json"))),
        "unqualified training run",
    )
    if previous:
        require(
            score["max_mm"] <= previous["max_mm"] + 0.05,
            "policy regression exceeds 0.05 mm budget",
        )
    for name, xy in (("pick", sim.PICK), ("place", sim.PLACE)):
        angles = read(root / "mechanical/assessment.json")["angles_rad"][name]
        require(
            math.dist(angles, sim.ik(spec, *xy)) < 1e-6, "CAD and simulation disagree"
        )
    trials = []
    for i, (pick, place) in enumerate(
        [((0.136, 0.032), (0.096, 0.126)), ((0.145, 0.049), (0.104, 0.134))]
    ):
        d = out / f"generalization-{i + 1}"
        result = learning.exercise(spec, model, d, pick, place, pick)
        monitor.inspect(d / "telemetry.csv", result)
        trials.append(result["goal_error_mm"])
    failed = {}
    for fault, expected in {
        "encoder": "encoder timeout",
        "stop": "operator stop",
        "jam": "no bilateral grip",
        "obstacle": "unexpected contact",
    }.items():
        result = sim.run(spec, out / fault, fault=fault)
        diagnosis = monitor.diagnose(result)
        require(
            not result["success"] and result["reason"] == expected,
            "fault injection missed: " + fault,
        )
        failed[fault] = {
            "expected": expected,
            "actual": result["reason"],
            "diagnosis": diagnosis,
            "test": "PASS",
        }
    return put(
        out / "acceptance.json",
        {
            "status": "SIMULATION_ONLY",
            "score": score,
            "goal_errors_mm": trials,
            "faults": failed,
            "prior": previous,
            "physical": "BLOCKED",
        },
    )


def package(root, out, spec):
    evidence = read(root / "qualification/acceptance.json")
    require(
        evidence["status"] == "SIMULATION_ONLY" and evidence["score"]["pass"],
        "candidate did not qualify",
    )
    for name in (
        "training/policy.json",
        "training/pick.onnx",
        "training/place.onnx",
        "training/portable.json",
        "simulation/picoscara.urdf",
        "simulation/scene.xml",
        "controls/monitor.json",
        "spec/requirements.json",
        "qualification/acceptance.json",
    ):
        shutil.copyfile(root / name, out / Path(name).name)
    doc = {
        "target": "simulation",
        "scope": "local data-only package",
        "robot": spec,
        "software": software(),
        "files": files(out),
    }
    return put(out / "candidate.json", doc)


def deploy(spec, candidate, out, observed):
    doc = read(candidate / "candidate.json")
    table = files(candidate)
    del table["candidate.json"]
    require(
        doc["target"] == "simulation"
        and table == doc["files"]
        and doc["robot"] == spec
        and doc["software"] == software(),
        "deployment rejected",
    )
    # Never run, import or load arbitrary code or XML from a candidate. Regenerate
    # the scene from the trusted local adapter and the bounded specification.
    require(
        read(candidate / "requirements.json")["spec"] == spec,
        "bundle targets different geometry",
    )
    result = learning.exercise(
        spec, read(candidate / "policy.json"), out, observed, sim.PLACE, sim.PICK
    )
    require(
        (out / "scene.xml").read_bytes() == (candidate / "scene.xml").read_bytes()
        and (out / "picoscara.urdf").read_bytes()
        == (candidate / "picoscara.urdf").read_bytes(),
        "runtime model drift",
    )
    return result


def execute(key, root, out, state):
    spec = state["plan"]["spec"]
    if key == "spec":
        return requirements.build(state["plan"], out)
    if key == "mechanical":
        from . import mechanical

        return mechanical.build(spec, out)
    if key == "simulation":
        result = sim.build(spec, out)
        monitor.inspect(out / "telemetry.csv", result)
        return result
    if key == "controls":
        from . import controls

        report = controls.build(spec, out)
        report["ros"] = controls.attach_urdf(out, root / "simulation/picoscara.urdf")
        return report
    if key == "vision":
        from . import vision

        return vision.build(spec, out)
    if key == "training":
        from .portable import export

        result = learning.train(
            spec, out, read(root / "operator.json") if state["extra_sha256"] else None
        )
        result["portable"] = export(out)
        return result
    if key == "qualification":
        return gate(spec, root, out, state["parent"] and state["parent"]["score"])
    if key == "bundle":
        return package(root, out, spec)
    if key == "operation":
        return deploy(
            spec, root / "bundle", out, read(root / "vision/observations.json")["xy_m"]
        )
    if key == "analysis":
        from .controls import replay_simulation

        result = monitor.build(root / "operation", out)
        adc = replay_simulation((root / "operation" / "telemetry.csv").read_bytes())
        require(adc["status"] == "PASS", "operator trajectory monitor failed")
        put(out / "monitor-loopback.json", adc)
        run = read(root / "operation/policy-result.json")
        target = read(root / "simulation/result.json")
        result.update(
            goal_error_mm=run["goal_error_mm"],
            versus_analytic_mm=run["goal_error_mm"] - 1000 * target["final_error_m"],
            peak_lift_mm=run["peak_lift_m"] * 1000,
        )
        result.update(
            recommendations=[
                "Check printed fit samples and measured structural compliance against stand-off before design release.",
                "Repeat held-out rollouts at new poses. Maintain the 0.5 mm maximum prediction error.",
                "Investigate triggered faults independently. Preserve the previous candidate until a new review.",
            ],
            gates=BLOCKED,
        )
        return put(out / "comparison.json", result)
    raise ValueError("unknown stage")


def advance(root: Path, until="bundle", confirm=None):
    require(until in ORDER, "unknown stage")
    with exclusive(root):
        state = verify(root)
        for step in STAGES[: ORDER.index(until) + 1]:
            key = step.key
            if key in state["done"]:
                continue
            require(set(step.needs) <= set(state["done"]), "missing prerequisite")
            if key == "operation":
                require(
                    confirm == state["head"],
                    "simulation checkpoint requires the exact candidate revision",
                )
            dest = root / key
            require(
                not dest.exists() and not dest.is_symlink(),
                "untracked stage output, preserve the folder and start a clean run",
            )
            event(root, key, "STARTED", revision=state["head"])
            try:
                with tempfile.TemporaryDirectory(dir=root, prefix=".pending-") as name:
                    out = Path(name) / key
                    out.mkdir()
                    result = execute(key, root, out, state)
                    if key != "bundle":
                        put(out / "stage.json", result)
                    record = dict(
                        previous=state["head"],
                        stage=key,
                        skill=step.skill,
                        artifacts=files(out),
                    )
                    require(
                        software() == state["software"], "source changed during run"
                    )
                    out.rename(dest)
                state["done"].append(key)
                state["records"][key] = record
                state["head"] = sha(canonical(record))
                checkpoint(root, state)
                event(root, key, "PASS", revision=state["head"])
            except Exception as exc:
                event(root, key, "HOLD", error=type(exc).__name__)
                raise
        return verify(root)


def summary(state):
    return {
        **{k: state[k] for k in ("project", "head", "done", "gates")},
        "next": (
            ORDER[len(state["done"])]
            if len(state["done"]) < len(ORDER)
            else "independent review"
        ),
    }
