from __future__ import annotations

import random

import numpy as np


class DQNAgent:
   

    def __init__(self, config: dict):
        cfg = config["dqn"]
        self.state_dim = cfg["state_dim"]
        self.action_dim = cfg["action_dim"]
        self.gamma = cfg["gamma"]
        self.lr = cfg["learning_rate"]
        self.epsilon = cfg["epsilon_start"]
        self.eps_end = cfg["epsilon_end"]
        self.eps_decay = cfg["epsilon_decay"]
        self.episodes = cfg["episodes"]
        self.history = {"loss_history": [], "reward_history": [], "epsilon_history": []}

        # Linear Q approximator: Q(s, a) = s @ W[:, a]
        self.w = np.zeros((self.state_dim, self.action_dim), dtype=np.float32)

    def build_state(self, risk_score: float, confidence: float, asset_crit: float, class_proba: np.ndarray, hour: int = 12):
        base = np.array(
            [risk_score / 10.0, confidence, asset_crit / 10.0, hour / 24.0, float(hour in range(8, 19)), 0.0],
            dtype=np.float32,
        )
        need = self.state_dim - len(base)
        p = class_proba[:need] if len(class_proba) >= need else np.pad(class_proba, (0, need - len(class_proba)))
        return np.concatenate([base, p]).astype(np.float32)

    def _q_values(self, state: np.ndarray) -> np.ndarray:
        return state @ self.w

    def _reward(self, action: int, is_attack: bool):
        if not is_attack:
            return {0: -2.0, 1: -0.5, 2: 1.0, 3: 2.0}[action]
        return {0: 10.0, 1: 5.0, 2: 1.0, 3: -5.0}[action]

    def select_action(self, state: np.ndarray) -> int:
        if random.random() < self.epsilon:
            return random.randrange(self.action_dim)
        return int(np.argmax(self._q_values(state)))

    def _optimize_step(self, state: np.ndarray, action: int, reward: float, next_state: np.ndarray):
        q_pred = float(self._q_values(state)[action])
        q_next = float(np.max(self._q_values(next_state)))
        target = reward + self.gamma * q_next
        td_error = target - q_pred
        # Gradient ascent on Q value for chosen action
        self.w[:, action] += self.lr * td_error * state
        return abs(td_error)

    def train(self, y_test_str: np.ndarray, xgb_proba: np.ndarray, risk_scores: np.ndarray) -> dict:
        n = len(y_test_str)
        for _ in range(self.episodes):
            idx = np.random.permutation(n)[: min(500, n)]
            total_reward = 0.0
            losses = []
            for i in idx:
                is_attack = y_test_str[i] != "Normal"
                conf = float(np.max(xgb_proba[i]))
                hour = int(i % 24)
                st = self.build_state(float(risk_scores[i]), conf, 5.0, xgb_proba[i], hour=hour)
                action = self.select_action(st)
                reward = self._reward(action, is_attack)
                ns = st + np.random.normal(0, 0.01, size=st.shape).astype(np.float32)
                losses.append(self._optimize_step(st, action, reward, ns))
                total_reward += reward
            self.epsilon = max(self.eps_end, self.epsilon * self.eps_decay)
            self.history["loss_history"].append(float(np.mean(losses)))
            self.history["reward_history"].append(total_reward / len(idx))
            self.history["epsilon_history"].append(self.epsilon)
        return self.history

    def assign_priority(self, state: np.ndarray) -> str:
        return ["P1", "P2", "P3", "P4"][self.select_action(state)]
