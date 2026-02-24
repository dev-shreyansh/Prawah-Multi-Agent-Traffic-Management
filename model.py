import os
import traci
import time
import requests
import json
import random

# Import MADRL helpers so this controller shares the same state/reward
# definitions as the full training loop in madrl_agent.py
from madrl_agent import get_state, compute_reward, SUMO_CONFIG_FILE

# --- Configuration ---

SUMO_BINARY = "sumo-gui"  # Use "sumo" for headless / CI mode

# Resolve config path relative to this file so the project is portable.
# Override with SUMO_CFG env var if needed: export SUMO_CFG=/path/to/bhubaneswar.sumocfg
_HERE = os.path.dirname(os.path.abspath(__file__))
SUMO_CFG_PATH = os.environ.get(
    "SUMO_CFG",
    os.path.join(_HERE, "..", "simulation", "sumo_config", "bhubaneswar.sumocfg")
)
SUMO_CMD = [SUMO_BINARY, "-c", SUMO_CFG_PATH]

# Set your AWS API Gateway endpoint here, or via the API_ENDPOINT env var.
# Example: https://xxxx.execute-api.ap-south-1.amazonaws.com/prod/ingest
API_ENDPOINT = os.environ.get("API_ENDPOINT", "YOUR_AWS_API_GATEWAY_ENDPOINT_URL")

def get_state(junction_id):
    """
    Retrieves the current state for a given junction.
    Placeholder function: In a real scenario, this would be more complex.
    """
    lanes = traci.trafficlight.getControlledLanes(junction_id)
    # Simple state: total number of vehicles waiting on all incoming lanes
    wait_count = sum(traci.lane.getLastStepHaltingNumber(lane) for lane in lanes)
    return wait_count

def send_data_to_cloud(data):
    """Sends aggregated data to the cloud analytics platform."""
    try:
        headers = {'Content-Type': 'application/json'}
        response = requests.post(API_ENDPOINT, data=json.dumps(data), headers=headers, timeout=5)
        print(f"Cloud update sent. Status: {response.status_code}")
    except requests.exceptions.RequestException as e:
        print(f"Error sending data to cloud: {e}")

def run_simulation():
    """Starts the SUMO simulation and runs the control loop."""
    print("Starting SUMO simulation...")
    traci.start(SUMO_CMD)

    step = 0
    last_cloud_update_time = time.time()
    
    # Main simulation loop
    while traci.simulation.getMinExpectedNumber() > 0:
        traci.simulationStep()
        
        # --- MADRL Agent Logic for each intersection ---
        # Full DQN training (with replay buffer, epsilon-greedy, Bellman updates)
        # lives in madrl_agent.py.  Run it standalone for full training:
        #   python agent/madrl_agent.py
        # Here we use helper functions from madrl_agent for live telemetry.
        junctions = traci.trafficlight.getIDList()
        for junction_id in junctions:
            state  = get_state(junction_id)    # tuple of per-lane waiting times
            reward = compute_reward(junction_id)  # used in cloud payload below

        # --- Centralized Analytics (run periodically) ---
        current_time = time.time()
        if current_time - last_cloud_update_time > 15: # Update cloud every 15 seconds
            total_waiting_vehicles = sum(get_state(j_id) for j_id in junctions)
            avg_wait_time = traci.edge.getAverageWaitingTime("global") # Fictional global metric
            
            payload = {
                "timestamp": int(current_time),
                "active_intersections": len(junctions),
                "total_waiting_vehicles": total_waiting_vehicles,
                "average_wait_time": random.uniform(50, 90) # Mock data for demo
            }
            send_data_to_cloud(payload)
            last_cloud_update_time = current_time

        step += 1
        
    print("Simulation finished.")

if __name__ == "__main__":
    try:
        run_simulation()
    except Exception as e:
        print(f"An error occurred: {e}")
    finally:
        traci.close()