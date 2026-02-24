[README.md](https://github.com/user-attachments/files/25509680/README.md)
# 🚦 PRAWAH — Proactive Real-time Adaptive With Autonomous Highway-intelligence

[![Python](https://img.shields.io/badge/Python-3.12%2B-blue)](https://www.python.org/)
[![SUMO](https://img.shields.io/badge/SUMO-1.19%2B-green)](https://sumo.dlr.de/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.x-orange)](https://pytorch.org/)
[![AWS Lambda](https://img.shields.io/badge/AWS-Lambda%20%2B%20DynamoDB-yellow)](https://aws.amazon.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-brightgreen)](LICENSE)

> **An intelligent, cloud-connected traffic signal control system for Bhubaneswar urban corridors — powered by Deep Reinforcement Learning (DRL), SUMO microscopic traffic simulation, and a real-time AWS analytics dashboard.**

---

## 📋 Table of Contents

- [Project Overview](#-project-overview)
- [System Architecture](#-system-architecture)
- [Repository Structure](#-repository-structure)
- [Components](#-components)
- [Getting Started](#-getting-started)
- [AWS Cloud Setup](#-aws-cloud-setup)
- [Running the Simulation](#-running-the-simulation)
- [Dashboard](#-dashboard)
- [Roadmap](#-roadmap)
- [References](#-references)

---

## 🔬 Project Overview

PRAWAH addresses chronic urban traffic congestion in Bhubaneswar by replacing fixed-time traffic signals with an adaptive, AI-driven control system. The system operates at three levels:

1. **Local Edge (Simulation):** A SUMO-based microscopic traffic simulator models real Bhubaneswar road networks using OpenStreetMap data. A Deep Reinforcement Learning agent monitors each intersection in real-time and adjusts signal phases dynamically based on queue lengths and waiting times.

2. **Cloud Analytics (AWS):** Aggregated traffic metrics are streamed every 15 seconds to an AWS API Gateway → Lambda → DynamoDB pipeline, enabling persistent storage and historical analysis.

3. **Real-Time Dashboard:** A lightweight HTML/JS dashboard visualises live KPIs (average wait time, queue length, active intersections, emergency alerts) with Chart.js time-series plots.

---

## 🏗 System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    SUMO Simulation                          │
│   bhubaneswar.net.xml + bhubaneswar.rou.xml + trips.xml    │
│              (Real Bhubaneswar OSM network)                 │
└───────────────────────┬─────────────────────────────────────┘
                        │ TraCI (real-time control)
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                  main_controller.py                         │
│  ┌──────────────────────┐   ┌──────────────────────────┐   │
│  │  DRL Agent (model.py)│   │  Cloud Reporter          │   │
│  │  MLP Policy Network  │   │  POST every 15s          │   │
│  │  PyTorch (8→128→2)   │   │  JSON payload            │   │
│  └──────────────────────┘   └──────────┬───────────────┘   │
└─────────────────────────────────────────┼───────────────────┘
                                          │ HTTPS
                                          ▼
                          ┌───────────────────────────┐
                          │  AWS API Gateway (REST)   │
                          └──────────────┬────────────┘
                                         │ trigger
                                         ▼
                          ┌───────────────────────────┐
                          │  Lambda Function          │
                          │  lambda_function.py       │
                          └──────────────┬────────────┘
                                         │ put_item
                                         ▼
                          ┌───────────────────────────┐
                          │  DynamoDB                 │
                          │  Table: PrawahTrafficData │
                          └───────────────────────────┘
                                         │ query
                                         ▼
                          ┌───────────────────────────┐
                          │  dashboard/index.html     │
                          │  Chart.js KPI Dashboard   │
                          └───────────────────────────┘
```

---

## 📁 Repository Structure

```
prawah-traffic/
│
├── agent/
│   ├── model.py                 # DRL policy network (PyTorch MLP)
│   ├── madrl_agent.py           # MADRL core: MADRLAgent, replay buffer, full training loop
│   └── main_controller.py       # SUMO TraCI controller + cloud reporter
│
├── simulation/
│   ├── sumo_config/
│   │   ├── bhubaneswar.net.xml  # Road network (from SUMO netconvert)
│   │   ├── bhubaneswar.rou.xml  # Vehicle routes & traffic demand
│   │   ├── bhubaneswar.sumocfg  # SUMO configuration file
│   │   └── trips.xml            # Raw trip definitions
│   └── osm_data/
│       └── map_osm.xml          # Raw OpenStreetMap extract for Bhubaneswar
│
├── cloud/
│   └── lambda/
│       └── lambda_function.py   # AWS Lambda handler (API GW → DynamoDB)
│
├── dashboard/
│   └── index.html               # Real-time KPI dashboard (vanilla JS + Chart.js)
│
├── scripts/
│   └── generate_routes.sh       # Helper: regenerate routes from OSM + SUMO tools
│
├── docs/
│   ├── architecture.md          # Detailed system design
│   └── aws_setup.md             # Step-by-step AWS deployment guide
│
├── requirements.txt
├── .gitignore
├── LICENSE
└── README.md
```

---

## 🧩 Components

### `agent/madrl_agent.py` — MADRL Core

The heart of the PRAWAH intelligence layer. Implements full **Multi-Agent Deep Q-Network (DQN)** training across all controlled junctions simultaneously.

| Component | Description |
|-----------|-------------|
| `get_state(tl_id)` | Per-lane waiting times → state tuple |
| `compute_reward(tl_id)` | −(avg waiting time) across controlled lanes |
| `apply_action(tl_id, action)` | Set SUMO phase (bounds-checked) |
| `ReplayBuffer` | Fixed-size deque storing `(s, a, r, s', done)` |
| `MADRLAgent` | ε-greedy selection, Bellman-target updates, save/load |
| `run_simulation()` | Standalone full-episode training entry point |

**Key hyper-parameters:**
```python
GAMMA=0.95  EPSILON_MIN=0.05  EPSILON_DECAY=0.995
BATCH_SIZE=64  REPLAY_CAPACITY=10_000  NUM_ACTIONS=4
```

**Run standalone MADRL training:**
```bash
python agent/madrl_agent.py
```
Trained weights are saved to `saved_models/<junction_id>_policy.pt` after each episode.

---

### `agent/model.py` — DRL Policy Network

A Multi-Layer Perceptron (MLP) implemented in PyTorch that acts as the traffic signal agent's brain.

```
Input (8 state features)
  → Linear(128) + ReLU
  → Linear(128) + ReLU
  → Linear(output_size)   ← Q-values for each action
```

**State vector** (per intersection):
- Queue lengths on each incoming lane (×N)
- Current signal phase
- Time elapsed in current phase

**Action space:** `[Stay in current phase | Switch to next phase]`

### `agent/main_controller.py` — Simulation Controller

- Launches SUMO via `traci.start()`
- Loops over every simulation step
- For each junction: reads state → agent selects action → applies via TraCI
- Every 15 seconds: aggregates metrics and POSTs to AWS API Gateway

### `cloud/lambda/lambda_function.py` — AWS Lambda

- Triggered by API Gateway POST requests
- Parses JSON payload, adds `PartitionKey` + `Timestamp`
- Writes to DynamoDB table `PrawahTrafficData`
- Returns CORS-enabled JSON response

### `dashboard/index.html` — Live Dashboard

| KPI | Description |
|-----|-------------|
| ⏱️ Avg. Wait Time | Mean vehicle waiting time (seconds) |
| 🚗 Avg. Queue Length | Mean number of queued vehicles |
| 🌐 Active Intersections | Number of controlled junctions |
| 🚨 Emergency Alerts | Triggered when anomalous congestion detected |

Updates every 3 seconds. Powered by Chart.js time-series line chart.

### `simulation/sumo_config/` — SUMO Network Files

| File | Description |
|------|-------------|
| `bhubaneswar.net.xml` | Road network topology (nodes, edges, connections) |
| `bhubaneswar.rou.xml` | Vehicle demand: routes, vehicle types, departure times |
| `trips.xml` | Raw trip definitions (input for `duarouter`) |
| `bhubaneswar.sumocfg` | Master config (references net + route files, sim time 0–1000s) |
| `map_osm.xml` | Source OSM data used to generate the network |

---

## 🛠 Getting Started

### Prerequisites

```bash
# 1. SUMO Traffic Simulator
# Download from: https://sumo.dlr.de/docs/Downloads.php
# Ensure 'sumo' and 'sumo-gui' are on your PATH

# 2. Python dependencies
pip install -r requirements.txt
```

### Clone & Install

```bash
git clone https://github.com/<your-username>/prawah-traffic.git
cd prawah-traffic
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

---

## ☁️ AWS Cloud Setup

See [`docs/aws_setup.md`](docs/aws_setup.md) for the full guide. Quick summary:

1. **DynamoDB** — Create table `PrawahTrafficData` with partition key `PartitionKey` (String) and sort key `Timestamp` (Number).

2. **Lambda** — Upload `cloud/lambda/lambda_function.py`. Set environment variable `DYNAMODB_TABLE=PrawahTrafficData`. Attach IAM role with `dynamodb:PutItem` permission.

3. **API Gateway** — Create REST API → POST method → Lambda proxy integration. Deploy to a stage and copy the endpoint URL.

4. **Controller** — Paste your endpoint URL into `agent/main_controller.py`:
   ```python
   API_ENDPOINT = "https://xxxx.execute-api.ap-south-1.amazonaws.com/prod/ingest"
   ```

---

## 🚀 Running the Simulation

```bash
# GUI mode (recommended for development)
cd agent
python main_controller.py

# Headless mode — edit main_controller.py line:
# SUMO_BINARY = "sumo"
```

The controller will:
- Open the SUMO GUI with the Bhubaneswar network
- Run the DRL agent loop at every simulation step
- Print cloud update confirmations every 15 real-time seconds

---

## 📊 Dashboard

Open `dashboard/index.html` directly in a browser for a live demo with simulated data.

For production, connect the dashboard to your API Gateway using a `fetch()` call to retrieve the latest DynamoDB records and replace the simulated data update function.

---

## 🗺 Roadmap

- [x] SUMO network from OpenStreetMap (Bhubaneswar corridor)
- [x] TraCI-based real-time signal control
- [x] DRL policy network (MLP)
- [x] AWS Lambda + DynamoDB cloud pipeline
- [x] Real-time KPI dashboard
- [x] Full DQN training loop with replay buffer (`madrl_agent.py`)
- [ ] Multi-agent coordination across intersections
- [ ] Emergency vehicle preemption (green corridor)
- [ ] Live API Gateway → Dashboard data feed
- [ ] Docker containerization for deployment

---

## 📚 References

1. Lopez, P.A. et al. (2018). *Microscopic Traffic Simulation using SUMO.* IEEE ITSC.
2. Wei, H. et al. (2019). *IntelliLight: A Reinforcement Learning Approach for Intelligent Traffic Light Control.* KDD.
3. Mnih, V. et al. (2015). *Human-level control through deep reinforcement learning.* Nature.
4. OpenStreetMap Contributors. https://www.openstreetmap.org — Bhubaneswar road network data.
5. AWS Documentation. https://docs.aws.amazon.com/

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

*Built with Python · SUMO · PyTorch · AWS Lambda · DynamoDB · Chart.js*
