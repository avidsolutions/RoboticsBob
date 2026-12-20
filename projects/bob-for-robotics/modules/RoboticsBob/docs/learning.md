# From pixels to joint targets

The tabletop demonstration uses an aligned synthetic cube, a calibrated orthographic overhead fixture and a fixed destination. It does not learn from live cameras. The camera image and MuJoCo scene share the design pose. Perception is a separately generated test fixture. No human recording was used to fit the shipped example.

## Measurement and annotation

`rb.vision` uses OpenCV 5.1.0 on 400 × 400 BGR and millimeter depth arrays. Six control points fit the top-plane homography. Three consecutive frames must contain one visible color component, the expected size, valid depth, matching color and depth centroids, and bounded motion. The result includes a top-surface cloud, height and yaw modulo 90 degrees. This is a single-object pose check with known scale and color. It does not reconstruct arbitrary scenes, resolve occlusion, or estimate an arbitrary grasp. A contrasting object, multiple masks, bad calibration or a depth mismatch requires new evidence.

The demonstration generator samples two regions. Pickup X is 130–150 mm and Y is 25–55 mm. Placement X is 90–110 mm and Y is 120–140 mm. The positive-elbow inverse kinematics solver supplies shoulder and elbow labels. Each region contains 160 training and 64 evaluation examples, using different seeds, 537 and 173. The training code rejects duplicate observations, split leakage, nonfinite inputs, bad joint bounds, incompatible poses and ill-conditioned coverage.

To add supervised annotations from an isolated simulator, use the header in [teaching-template.csv](../samples/teaching-template.csv). Record one label per row with stage `pick` or `place`, table X and Y in meters and two observed joint angles in radians. Use the same model geometry and verified frame. Preserve the source and review identity separately. For example, from the package root with an existing matching digital project and a new reviewed CSV, run the following.

```sh
python -B -m rb.teach ../PicoSCARA-demo/spec/requirements.json ../recording.csv > ../teaching.json
python -B -m rb iterate ../annotated "Design a tabletop arm for a 10 g cube." --previous ../PicoSCARA-demo --teaching ../teaching.json
```

Only verified labels within 0.5 mm of the specified simulated pose are admitted. These extend the analytic teacher. The source field is a declaration, not an identity proof. The tests exercise this path with fabricated labels only.

The optional `python -B -m rb.episodes REQUIREMENTS DATASET` adapter prints the same input format using PyArrow 23.0.1. It expects a reviewed local single-shard [LeRobot v3](https://huggingface.co/docs/lerobot/lerobot-dataset-v3) profile under `data/chunk-000/file-000.parquet` and `meta/info.json`. Its two float32 vectors must be [x_m, y_m] in observation.state and [shoulder_rad, elbow_rad] in action. This project fixes task indices 0/1 as pickup/placement, robot_type picoscara and fps 50. It checks episode, frame and time order. Only the synthetic schema fixture ran. General LeRobot datasets, videos, Hub access and SDK training remain unqualified.

## Training and operation

A CPU PyTorch 2.10.0 least-squares fit learns a cubic mapping per region from normalized position to two rotary targets. This is supervised behavior cloning with a known teacher. The gripper schedule, clearance, IK branch and trajectory interpolation remain explicit. The policy returns two joint angles. Forward kinematics maps them into the motion planner’s coordinates. Independent goal residuals are measured against the requested destination. Cloning measures approximation accuracy on this distribution. It does not prove general manipulation.

The data-only policy.json is bound to geometry and training digest. The simulator checks joint bounds and a maximum 0.5 mm forward error on every prediction. An iteration may worsen held-out maximum error by at most 0.05 mm, with the absolute limit still enforced. It repeats two unseen physics rollouts, injected faults and an explicit revision-bound simulated operation. No automatic replacement is possible.

ONNX 1.21.0 exports two opset 13 heads, each mapping a float64 [1,2] position to float64 [1,2] angles. ONNX Runtime 1.25.1 must agree on all 128 held-out positions to within 1e-10 rad. Only locally generated graph bytes are executed. Exported graphs have no model identity or operational limits in isolation. The packaged runtime uses the checked JSON path.

## Separate reinforcement experiment

`python -B -m rb rl ../centering` runs CPU Stable-Baselines3 2.9.2 PPO with Gymnasium 1.2.3 for 4,096 steps at seed 41. The environment represents a signed one-axis alignment error. Actions change it by 1 mm and a bounded episode ends at center or timeout. The JSON table exports actions for all nonterminal offsets. Evaluation covers six starts including two outside the training start distribution. A failed evaluation stops the command. This policy is never loaded into the arm.

Vision-language-action, robot foundation models and Isaac Lab remain research routes. The current paired XY labels cannot evaluate language, image-conditioned behavior or generalization to a physical camera. Evaluating those models requires a separate license, model pin, hardware profile, representative observations and a held-out task benchmark. No model download, cloud training, or transfer to a robot was performed.
