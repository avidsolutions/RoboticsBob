import tempfile, unittest
from pathlib import Path
from rb import episodes, portable, sim, learning, teach
from rb.requirements import DEFAULT, interpret
from rb.common import put

S = interpret(DEFAULT)["spec"]


class Data(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def test_onnx_equivalence(self):
        """All 128 holdout predictions agree with the exported double-precision heads."""
        learning.train(S, self.root)
        stats = portable.export(self.root)
        self.assertLess(stats["heads"]["pick"]["peak_difference_rad"], 1e-10)

    def test_csv_import(self):
        p = self.root / "sample.csv"
        head = "stage,x_m,y_m,shoulder_rad,elbow_rad\n"
        q = sim.ik(S, 0.14, 0.04)
        p.write_text(head + f"pick,0.14,0.04,{q[0]},{q[1]}\n")
        self.assertEqual(teach.ingest(S, p)[0]["action_rad"], list(q))
        p.write_text(head + "pick,0.14,0.04,nan,1\n")
        with self.assertRaises(ValueError):
            teach.ingest(S, p)

    def test_approved_data_columns(self):
        """Read a v3-shaped synthetic shard and reject mislabeled axes and clock gaps."""
        import pyarrow as pa, pyarrow.parquet as pq

        root = self.root
        (root / "meta").mkdir()
        folder = root / "data/chunk-000"
        folder.mkdir(parents=True)

        def col(names):
            return dict(shape=[2], dtype="float32", names=names)

        info = dict(
            codebase_version="v3.0",
            robot_type="picoscara",
            total_frames=2,
            total_episodes=1,
            fps=50,
            features={
                "observation.state": col(["x_m", "y_m"]),
                "action": col(["shoulder_rad", "elbow_rad"]),
            },
        )
        put(root / "meta/info.json", info)
        obs = [sim.PICK, sim.PLACE]
        vector = pa.list_(pa.float32(), 2)
        data = {
            "episode_index": [0, 0],
            "frame_index": [0, 1],
            "timestamp": [0.0, 0.02],
            "task_index": [0, 1],
            "observation.state": pa.array(obs, type=vector),
            "action": pa.array([sim.ik(S, *xy) for xy in obs], type=vector),
        }
        pq.write_table(pa.table(data), folder / "file-000.parquet")
        self.assertEqual(len(episodes.ingest(S, root)), 2)
        data["timestamp"][1] = 0.05
        pq.write_table(pa.table(data), folder / "file-000.parquet")
        with self.assertRaises(ValueError):
            episodes.ingest(S, root)
        info["features"]["action"]["names"].reverse()
        put(root / "meta/info.json", info)
        with self.assertRaises(ValueError):
            episodes.ingest(S, root)
