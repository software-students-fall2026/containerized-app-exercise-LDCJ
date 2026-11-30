"""Tests for turning gestures and finger positions into moves."""

from types import SimpleNamespace

from ml_client.gestures import move_from_gesture, move_from_landmarks


def make_hand(index, middle, ring, pinky):
    """A fake hand: 1 means that finger is straight, 0 means it is curled."""
    hand = [SimpleNamespace(x=0.5, y=0.9) for _ in range(21)]  # wrist at the bottom
    for straight, (joint, tip) in zip(
        [index, middle, ring, pinky], [(6, 8), (10, 12), (14, 16), (18, 20)]
    ):
        hand[joint] = SimpleNamespace(x=0.5, y=0.6)
        hand[tip] = SimpleNamespace(x=0.5, y=0.4 if straight else 0.75)
    return hand


