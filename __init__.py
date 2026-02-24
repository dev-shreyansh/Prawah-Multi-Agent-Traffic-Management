"""
agent/madrl_agent.py
---------------------
Multi-Agent Deep Reinforcement Learning (MADRL) core for PRAWAH.

Each traffic light junction is treated as an independent agent that:
  1. Observes its local STATE  (per-lane waiting times / queue lengths)
  2. Selects an ACTION         (which signal phase to activate)
  3. Receives a REWARD         (negative of current average waiting time)
  4. Updates its policy        (via model.py DRLAgentNetwork)

The agents share no weights but operate simultaneously on every simulation
step, making this a decentralised MADRL setup.

Usage
-----
Import and call from main_controller.py, or run standalone for a quick
sanity-check against a running SUMO instance:

    python agent/madrl_agent.py

Dependencies
------------
    pip install traci sumolib torch
"""

import os
import random
import traci
import sumolib
import torch
import numpy as np
from collections import deque

from model import DRLAgentNetwork  # sibling module


# ── Configuration ──────────────────────────────────────────────────────────────
# Resolved relative to this file; override via env vars for flexibility.
_HERE = os.path.dirname(os.path.abspath(__file__))
SUMO_CONFIG_FILE = os.environ.get(
    "SUMO_CFG",
    os.path.join(_HERE, "..", "simulation", "sumo_config", "bhubaneswar.sumocfg"),
)

# Intersection IDs to control — must match IDs in bhubaneswar.net.xml.
# Override via env var (comma-separated): export TRAFFIC_LIGHT_IDS=J1,J2,J3
_tl_env = os.environ.get("TRAFFIC_LIGHT_IDS", "")
TRAFFIC_LIGHT_IDS: list[str] = _tl_env.split(",") if _tl_env else ["J1", "J2"]

# ── Hyper-parameters ───────────────────────────────────────────────────────────
GAMMA          = 0.95    # Discount factor for future rewards
EPSILON        = 1.0     # Initial exploration rate
EPSILON_MIN    = 0.05    # Minimum exploration (5 % random actions)
EPSILON_DECAY  = 0.995   # Multiplicative decay per episode
LEARNING_RATE  = 1e-3
BATCH_SIZE     = 64
REPLAY_CAPACITY = 10_000
NUM_ACTIONS    = 4       # Number of discrete signal phases (adjust per junction)
MAX_STEPS      = 900     # Simulation steps per episode (~15 min at 1 s/step)


# ── State ──────────────────────────────────────────────────────────────────────
def get_state(traffic_light_id: str) -> tuple:
    """
    Build the state vector for one junction agent.

    State = per-lane waiting time for every lane controlled by this TLS.
    Using waiting time (seconds) as a proxy for queue length — vehicles
    that have been stationary longest contribute most to the state signal.

    Parameters
    ----------
    traffic_light_id : str
        SUMO traffic light (junction) ID.

    Returns
    -------
    tuple of float
        One value per controlled lane; length varies by junction.
    """
    state_vector = []
    controlled_lanes = traci.trafficlight.getControlledLanes(traffic_light_id)
    for lane_id in controlled_lanes:
        waiting_time = traci.lane.getWaitingTime(lane_id)
        state_vector.append(waiting_time)
    return tuple(state_vector)


# ── Reward ─────────────────────────────────────────────────────────────────────
def compute_reward(traffic_light_id: str) -> float:
    """
    Compute the scalar reward for one junction agent.

    Reward = −(average waiting time across all controlled lanes).
    Minimising waiting time maximises cumulative reward.

    A delta-based variant (commented below) is often more stable:
      reward = previous_avg_wait − current_avg_wait

    Parameters
    ----------
    traffic_light_id : str
        SUMO traffic light ID.

    Returns
    -------
    float
        Negative waiting time (higher = better).
    """
    controlled_lanes = traci.trafficlight.getControlledLanes(traffic_light_id)
    if not controlled_lanes:
        return 0.0
    avg_wait = sum(
        traci.lane.getWaitingTime(lane) for lane in controlled_lanes
    ) / len(controlled_lanes)
    return -avg_wait


# ── Action ─────────────────────────────────────────────────────────────────────
def apply_action(traffic_light_id: str, action: int) -> None:
    """
    Apply a discrete action to a junction by setting its signal phase.

    Parameters
    ----------
    traffic_light_id : str
        SUMO traffic light ID.
    action : int
        Phase index to switch to (0 … NUM_ACTIONS-1).
        Phase 0 / 2 / … are typically green phases.
        Phase 1 / 3 / … are typically yellow transition phases.
    """
    num_phases = len(traci.trafficlight.getAllProgramLogics(traffic_light_id)[0].phases)
    safe_action = action % num_phases  # guard against out-of-range
    traci.trafficlight.setPhase(traffic_light_id, safe_action)


# ── Experience Replay Buffer ───────────────────────────────────────────────────
class ReplayBuffer:
    """Fixed-size circular buffer storing (s, a, r, s', done) tuples."""

    def __init__(self, capacity: int = REPLAY_CAPACITY):
        self.buffer: deque = deque(maxlen=capacity)

    def push(self, state, action, reward, next_state, done):
        self.buffer.append((state, action, reward, next_state, done))

    def sample(self, batch_size: int) -> list:
        return random.sample(self.buffer, batch_size)

    def __len__(self) -> int:
        return len(self.buffer)


# ── Per-agent DQN wrapper ──────────────────────────────────────────────────────
class MADRLAgent:
    """
    Wraps a DRLAgentNetwork with an ε-greedy policy and a replay buffer.

    One instance is created per traffic light junction.

    Parameters
    ----------
    state_size : int
        Length of the state vector (= number of controlled lanes).
    action_size : int
        Number of discrete actions (signal phases).
    tl_id : str
        Human-readable label for logging.
    """

    def __init__(self, state_size: int, action_size: int, tl_id: str):
        self.tl_id       = tl_id
        self.state_size  = state_size
        self.action_size = action_size
        self.epsilon     = EPSILON

        self.policy_net = DRLAgentNetwork(state_size, action_size)
        self.optimizer  = torch.optim.Adam(
            self.policy_net.parameters(), lr=LEARNING_RATE
        )
        self.replay     = ReplayBuffer()
        self.loss_fn    = torch.nn.MSELoss()

    def choose_action(self, state: tuple) -> int:
        """ε-greedy action selection."""
        if random.random() < self.epsilon:
            return random.randrange(self.action_size)
        state_t = torch.FloatTensor(state).unsqueeze(0)
        with torch.no_grad():
            q_values = self.policy_net(state_t)
        return int(q_values.argmax(dim=1).item())

    def store(self, state, action, reward, next_state, done):
        """Store a transition in the replay buffer."""
        self.replay.push(state, action, reward, next_state, done)

    def learn(self):
        """Sample a mini-batch and perform one gradient update."""
        if len(self.replay) < BATCH_SIZE:
            return  # Not enough data yet

        batch       = self.replay.sample(BATCH_SIZE)
        states      = torch.FloatTensor([t[0] for t in batch])
        actions     = torch.LongTensor([t[1] for t in batch]).unsqueeze(1)
        rewards     = torch.FloatTensor([t[2] for t in batch])
        next_states = torch.FloatTensor([t[3] for t in batch])
        dones       = torch.FloatTensor([t[4] for t in batch])

        # Current Q-values
        q_vals = self.policy_net(states).gather(1, actions).squeeze(1)

        # Target Q-values (Bellman equation)
        with torch.no_grad():
            next_q = self.policy_net(next_states).max(1)[0]
        targets = rewards + GAMMA * next_q * (1 - dones)

        loss = self.loss_fn(q_vals, targets)
        self.optimizer.zero_grad()
        loss.backward()
        self.optimizer.step()

    def decay_epsilon(self):
        """Reduce exploration rate after each episode."""
        self.epsilon = max(EPSILON_MIN, self.epsilon * EPSILON_DECAY)

    def save(self, path: str):
        torch.save(self.policy_net.state_dict(), path)
        print(f"[{self.tl_id}] Model saved → {path}")

    def load(self, path: str):
        self.policy_net.load_state_dict(torch.load(path))
        self.policy_net.eval()
        print(f"[{self.tl_id}] Model loaded ← {path}")


# ── Main simulation loop ───────────────────────────────────────────────────────
def run_simulation(config_file: str = SUMO_CONFIG_FILE,
                   tl_ids: list[str] = None,
                   gui: bool = False):
    """
    Full MADRL training loop.

    Parameters
    ----------
    config_file : str
        Path to the .sumocfg file.
    tl_ids : list[str]
        Intersection IDs to control. Defaults to TRAFFIC_LIGHT_IDS.
    gui : bool
        If True, launches sumo-gui instead of headless sumo.
    """
    if tl_ids is None:
        tl_ids = TRAFFIC_LIGHT_IDS

    sumo_binary = "sumo-gui" if gui else "sumo"

    try:
        traci.start([sumo_binary, "-c", config_file])
        print(f"SUMO started | config: {config_file}")
        print(f"Controlling junctions: {tl_ids}")

        # ── Determine state size per agent ────────────────────────────────
        # Run one dummy step so TraCI can answer lane queries
        traci.simulationStep()
        agents: dict[str, MADRLAgent] = {}
        for tl_id in tl_ids:
            n_lanes = len(traci.trafficlight.getControlledLanes(tl_id))
            agents[tl_id] = MADRLAgent(
                state_size=n_lanes,
                action_size=NUM_ACTIONS,
                tl_id=tl_id,
            )
            print(f"  Agent [{tl_id}]: state_size={n_lanes}, actions={NUM_ACTIONS}")

        # ── Simulation / training loop ────────────────────────────────────
        step = 0
        states = {tl: get_state(tl) for tl in tl_ids}

        while traci.simulation.getMinExpectedNumber() > 0 and step < MAX_STEPS:
            traci.simulationStep()

            for tl_id in tl_ids:
                agent      = agents[tl_id]
                state      = states[tl_id]

                action     = agent.choose_action(state)
                apply_action(tl_id, action)

                reward     = compute_reward(tl_id)
                next_state = get_state(tl_id)
                done       = (traci.simulation.getMinExpectedNumber() == 0)

                agent.store(state, action, reward, next_state, float(done))
                agent.learn()

                states[tl_id] = next_state

            step += 1
            if step % 100 == 0:
                print(f"  Step {step}/{MAX_STEPS} | "
                      + " | ".join(
                          f"{tl}: ε={agents[tl].epsilon:.3f}" for tl in tl_ids
                      ))

        # ── Post-episode housekeeping ─────────────────────────────────────
        for tl_id, agent in agents.items():
            agent.decay_epsilon()
            save_dir = os.path.join(_HERE, "..", "saved_models")
            os.makedirs(save_dir, exist_ok=True)
            agent.save(os.path.join(save_dir, f"{tl_id}_policy.pt"))

        print("Simulation complete.")

    except traci.TraCIException as e:
        print(f"TraCI Error: {e}")
    except Exception as e:
        print(f"Unexpected error: {e}")
        raise
    finally:
        traci.close()


# ── Entry point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    run_simulation(gui=False)
