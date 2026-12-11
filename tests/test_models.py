import numpy as np

from src.models.dqn_agent import DQNAgent


def test_dqn_state_dimension():
    cfg = {
        "dqn": {
            "state_dim": 16,
            "action_dim": 4,
            "hidden_dims": [32, 16],
            "learning_rate": 0.001,
            "gamma": 0.95,
            "epsilon_start": 1.0,
            "epsilon_end": 0.1,
            "epsilon_decay": 0.99,
            "replay_buffer": 100,
            "batch_size": 8,
            "target_update": 10,
            "episodes": 2,
        }
    }
    agent = DQNAgent(cfg)
    state = agent.build_state(5.0, 0.8, 9.0, np.array([0.1] * 10), hour=11)
    assert state.shape[0] == 16
