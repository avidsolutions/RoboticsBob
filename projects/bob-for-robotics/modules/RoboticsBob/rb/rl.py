"""Optional RL experiment on a discrete pre-grasp correction task. Never deployed."""

from pathlib import Path
import gymnasium as gym
import numpy as np
from .common import put, require


class Center(gym.Env):
    """Correct a one-dimensional signed image offset in integer millimeters."""

    observation_space = gym.spaces.Box(-1.0, 1.0, (1,), dtype=np.float32)
    action_space = gym.spaces.Discrete(2)

    def obs(self):
        return np.array([self.x / 8.0], np.float32)

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.x = (
            int(self.np_random.choice([-6, -5, -4, -3, -2, -1, 1, 2, 3, 4, 5, 6]))
            if not options
            else options["offset"]
        )
        self.steps = 0
        return self.obs(), {}

    def step(self, a):
        require(self.action_space.contains(a), "invalid action")
        old = abs(self.x)
        self.x += 2 * int(a) - 1
        self.steps += 1
        done = self.x == 0
        return (
            self.obs(),
            float(old - abs(self.x)) + 2.0 * done,
            done,
            abs(self.x) >= 8 or self.steps >= 10,
            {},
        )


def experiment(out: Path):
    import torch, stable_baselines3 as sb

    torch.set_num_threads(1)
    env = Center()
    model = sb.PPO(
        "MlpPolicy",
        env,
        seed=41,
        n_steps=128,
        batch_size=64,
        learning_rate=0.004,
        device="cpu",
        policy_kwargs={"net_arch": [16, 16]},
    )
    model.learn(4096)
    # Export all states of the finite policy, so no pickle ingestion is needed.
    actions = {
        str(x): int(
            model.predict(np.array([x / 8.0], np.float32), deterministic=True)[0]
        )
        for x in range(-7, 8)
        if x
    }
    put(out / "centering-policy.json", actions)
    scores = {}
    for start in (-7, -4, -1, 1, 4, 7):
        env.reset(options={"offset": start})
        while True:
            _, _, done, stop, _ = env.step(actions[str(env.x)])
            if done or stop:
                break
        scores[str(start)] = {"success": done, "actions": env.steps}
    score = put(
        out / "rl-evaluation.json",
        dict(
            scope="1D synthetic alignment only, no robot trajectory",
            sb3=sb.__version__,
            timesteps=4096,
            seed=41,
            results=scores,
            pass_all=all(x["success"] for x in scores.values()),
        ),
    )
    require(score["pass_all"], "centering failed")
    return score
