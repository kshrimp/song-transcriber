from __future__ import annotations


def resolve_device(setting: str) -> str:
    """'auto' -> 'cuda' when available, else 'cpu'. Imports torch lazily."""
    if setting != "auto":
        return setting
    import torch

    return "cuda" if torch.cuda.is_available() else "cpu"
