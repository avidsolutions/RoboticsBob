"""Export bounded BC heads. Only locally constructed graphs go to the native runtime."""

from __future__ import annotations
from pathlib import Path
import numpy as np
from . import learning
from .common import put, read, require


def export(out: Path):
    import onnx, onnxruntime as ort
    from onnx import helper as h, numpy_helper as nh, TensorProto

    m = read(out / "policy.json")
    held = read(out / "held-out.json")
    stats = {}
    for stage, (x, y, dx, dy) in learning.ZONES.items():
        params = {
            "center": [[x, y]],
            "scale": [[dx, dy]],
            "one": [[1.0]],
            "weights": m["weights"][stage],
        }
        init = [
            nh.from_array(np.asarray(value, dtype=np.float64), key)
            for key, value in params.items()
        ]
        nodes = []

        def op(name, inputs, outputs, **kw):
            nodes.append(h.make_node(name, inputs, outputs, **kw))

        op("Sub", ["xy_m", "center"], ["shift"])
        op("Div", ["shift", "scale"], ["norm"])
        op("Split", ["norm"], ["u", "v"], axis=1)
        for a, b in (
            ("u", "u"),
            ("u", "v"),
            ("v", "v"),
            ("uu", "u"),
            ("uu", "v"),
            ("uv", "v"),
            ("vv", "v"),
        ):
            op("Mul", [a, b], [a + b])
        op(
            "Concat",
            ["one", "u", "v", "uu", "uv", "vv", "uuu", "uuv", "uvv", "vvv"],
            ["phi"],
            axis=1,
        )
        op("MatMul", ["phi", "weights"], ["angles_rad"])
        tensor = lambda name: h.make_tensor_value_info(name, TensorProto.DOUBLE, [1, 2])
        graph = h.make_graph(
            nodes, stage, [tensor("xy_m")], [tensor("angles_rad")], init
        )
        proto = h.make_model(
            graph,
            producer_name="RoboticsBob",
            ir_version=9,
            opset_imports=[h.make_opsetid("", 13)],
        )
        onnx.checker.check_model(proto)
        data = proto.SerializeToString(deterministic=True)
        (out / (stage + ".onnx")).write_bytes(data)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1
        opts.inter_op_num_threads = 1
        session = ort.InferenceSession(
            data, sess_options=opts, providers=["CPUExecutionProvider"]
        )
        errors = []
        for row in held:
            if row["stage"] != stage:
                continue
            xy = row["observation_m"]
            q = learning.predict(m, m["spec"], stage, xy)[0]
            z = session.run(None, {"xy_m": np.asarray([xy], dtype=np.float64)})[0][0]
            errors.append(float(np.max(abs(z - q))))
        require(len(errors) == 64 and max(errors) < 1e-10, "runtime mismatch")
        stats[stage] = {"samples": len(errors), "peak_difference_rad": max(errors)}
    return put(
        out / "portable.json",
        {
            "onnx": onnx.__version__,
            "runtime": ort.__version__,
            "version": 13,
            "heads": stats,
            "input": "xy_m, float64 [1,2]",
            "output": "angles_rad, float64 [1,2]",
            "boundary": "Require the same input domain, robot revision and residual gates as the JSON runtime. Standalone graphs have no safety or distribution checks.",
        },
    )
