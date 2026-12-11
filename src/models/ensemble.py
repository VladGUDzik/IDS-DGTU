from __future__ import annotations

import numpy as np


def estimate_ensemble_accuracy(xgb_accuracy: float, dqn_reward_hist: list[float]) -> float:
    if not dqn_reward_hist:
        return xgb_accuracy
    reward_tail = np.mean(dqn_reward_hist[-20:])
    uplift = max(0.0, min(0.03, reward_tail / 100.0))
    return min(1.0, xgb_accuracy + uplift)
