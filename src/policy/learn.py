"""Phase 5: turn training-half predictions into assignment policies.

Options are columns: column 0 is control (effect 0, cost 0), then the chosen arms. A policy is an
n x options matrix of assignment probabilities, so random and mixed policies use the same evaluation
code as deterministic ones.
"""

import numpy as np


def one_hot(choice: np.ndarray, options: int) -> np.ndarray:
    return (np.asarray(choice)[:, None] == np.arange(options)[None, :]).astype(float)


def everyone(option: int, n: int, options: int) -> np.ndarray:
    return one_hot(np.full(n, option), options)


def random_arms(n: int, options: int) -> np.ndarray:
    """Equal chance of each arm, never control."""
    policy = np.zeros((n, options))
    policy[:, 1:] = 1 / (options - 1)
    return policy


def personalised(effect: np.ndarray) -> np.ndarray:
    """Each person gets the option with the highest predicted effect (control counts as 0)."""
    return one_hot(np.argmax(effect, axis=1), effect.shape[1])


def assign_with_price(effect: np.ndarray, cost: np.ndarray, price: float) -> np.ndarray:
    return np.argmax(effect - price * cost, axis=1)


def predicted_spend(cost: np.ndarray, choice: np.ndarray) -> float:
    return float(cost[np.arange(len(choice)), choice].mean())


def within_budget(effect: np.ndarray, cost: np.ndarray, budget: float, iterations: int = 200) -> tuple[np.ndarray, float]:
    """Highest predicted effect minus price x cost, with the lowest price whose predicted spend fits the budget.

    Predicted spend never rises as the price rises, so bisection finds that price. Control costs nothing,
    so a high enough price always fits. Returns the policy and the price (extra weekly visits per dollar).
    """
    if predicted_spend(cost, assign_with_price(effect, cost, 0.0)) <= budget:
        return one_hot(assign_with_price(effect, cost, 0.0), effect.shape[1]), 0.0
    low, high = 0.0, 1.0
    while predicted_spend(cost, assign_with_price(effect, cost, high)) > budget:
        high *= 2
    for _ in range(iterations):
        middle = (low + high) / 2
        if predicted_spend(cost, assign_with_price(effect, cost, middle)) > budget:
            low = middle
        else:
            high = middle
    return one_hot(assign_with_price(effect, cost, high), effect.shape[1]), high


def uniform_within_budget(mean_effect: np.ndarray, mean_cost: np.ndarray, budget: float) -> tuple[int, float]:
    """The best non-personalised use of a budget: one arm, given to a random share of people.

    mean_effect and mean_cost cover the arms only (not control). Returns the arm's option column
    (1-based, as in the policy matrix) and the share treated.
    """
    share = np.minimum(1.0, budget / np.maximum(mean_cost, 1e-12))
    best = int(np.argmax(share * mean_effect))
    return best + 1, float(share[best])


def mixed(option: int, share: float, n: int, options: int) -> np.ndarray:
    """A random share of people get `option`; the rest get control."""
    policy = np.zeros((n, options))
    policy[:, 0], policy[:, option] = 1 - share, share
    return policy
