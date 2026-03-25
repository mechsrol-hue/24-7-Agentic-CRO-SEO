import numpy as np

class MultiArmedBandit:
    """
    Thompson Sampling implementation for continuous A/B/n testing.
    Shifts traffic dynamically to the highest converting variant.
    """
    def __init__(self, n_variants: int):
        self.n_variants = n_variants
        # Successes and failures start at 1 for the Beta distribution
        self.successes = np.ones(n_variants)
        self.failures = np.ones(n_variants)
        
    def select_variant(self) -> int:
        """Draws samples from Beta distributions and returns the highest scoring variant index."""
        samples = [np.random.beta(self.successes[i], self.failures[i]) 
                   for i in range(self.n_variants)]
        return int(np.argmax(samples))
        
    def update(self, variant_id: int, reward: float):
        """
        Updates the bandit parameters based on performance.
        Reward should be 1.0 (success/conversion) or 0.0 (failure/bounce).
        """
        if reward > 0.0:
            self.successes[variant_id] += 1
        else:
            self.failures[variant_id] += 1
            
    def get_probabilities(self) -> list:
        """Returns the current expected conversion values (means of the beta distributions)."""
        expected_values = []
        for i in range(self.n_variants):
            alpha = self.successes[i]
            beta_param = self.failures[i]
            mean = alpha / (alpha + beta_param)
            expected_values.append(mean)
        return expected_values
