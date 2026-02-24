import torch
import torch.nn as nn
import torch.nn.functional as F

class DRLAgentNetwork(nn.Module):
    """
    A simple Multi-Layer Perceptron (MLP) to act as the DRL agent's policy network.
    It takes a state representation and outputs a value for each possible action.
    """
    def __init__(self, input_size, output_size):
        """
        Initializes the neural network layers.
        :param input_size: The number of features in the state vector.
        :param output_size: The number of possible discrete actions (e.g., change phase, extend green).
        """
        super(DRLAgentNetwork, self).__init__()
        
        # Define the network layers
        self.layer1 = nn.Linear(input_size, 128)
        self.layer2 = nn.Linear(128, 128)
        self.output_layer = nn.Linear(128, output_size)
        
        print(f"🧠 DRL Agent Network initialized with input size {input_size} and output size {output_size}.")

    def forward(self, state):
        """
        Defines the forward pass of the network.
        :param state: A tensor representing the current state of the environment.
        :return: A tensor of Q-values for each possible action.
        """
        # Pass the state through the network with ReLU activation functions
        x = F.relu(self.layer1(state))
        x = F.relu(self.layer2(x))
        
        # The output layer provides the final action values
        action_values = self.output_layer(x)
        return action_values

# --- Example Usage ---
if __name__ == '__main__':
    # Example: State could be [queue_length_lane1, queue_length_lane2, ..., current_phase]
    STATE_FEATURES = 8 
    # Example: Actions could be [Stay in Phase, Switch to Next Phase]
    NUM_ACTIONS = 2     
    
    # Create the model
    model = DRLAgentNetwork(input_size=STATE_FEATURES, output_size=NUM_ACTIONS)
    
    # Create a dummy state tensor (batch size of 1)
    dummy_state = torch.randn(1, STATE_FEATURES)
    
    # Get the action values from the model
    action_values = model(dummy_state)
    
    print(f"\nDummy state:\n{dummy_state}")
    print(f"\nPredicted action values:\n{action_values}")