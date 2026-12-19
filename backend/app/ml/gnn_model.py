"""PyTorch Graph Neural Network (GNN) for inter-station transport & coupling."""
from __future__ import annotations

import numpy as np

from app.utils.meteorology import haversine_km

try:
    import torch
    import torch.nn as nn

    HAS_TORCH = True
except Exception:
    torch = None  # type: ignore
    nn = None  # type: ignore
    HAS_TORCH = False


def build_station_adjacency(stations: list[dict], sigma_km: float = 18.0) -> np.ndarray:
    """Build distance-weighted Gaussian kernel adjacency matrix (row-normalized)."""
    n = len(stations)
    adj = np.zeros((n, n), dtype=np.float32)
    for i in range(n):
        for j in range(n):
            d = haversine_km(
                stations[i]["latitude"],
                stations[i]["longitude"],
                stations[j]["latitude"],
                stations[j]["longitude"],
            )
            adj[i, j] = np.exp(-(d ** 2) / (2.0 * sigma_km ** 2))
    row_sums = adj.sum(axis=1, keepdims=True)
    return adj / np.maximum(row_sums, 1e-6)


def get_gnn_status() -> dict:
    return {
        "architecture": "SpatialGNN",
        "pytorch_available": HAS_TORCH,
        "torch_version": getattr(torch, "__version__", None) if HAS_TORCH else None,
        "note": (
            "PyTorch SpatialGNN module ready for training."
            if HAS_TORCH
            else "PyTorch is not installed in this Python runtime (install torch on Python 3.10-3.12 or Docker image)."
        ),
    }


if HAS_TORCH:

    class GraphConvLayer(nn.Module):
        def __init__(self, in_features: int, out_features: int):
            super().__init__()
            self.linear = nn.Linear(in_features, out_features)

        def forward(self, x: torch.Tensor, adj: torch.Tensor) -> torch.Tensor:
            support = self.linear(x)
            return torch.relu(torch.matmul(adj, support))

    class StationAirQualityGNN(nn.Module):
        """Two-layer graph convolution network over Delhi NCR station graph."""

        def __init__(self, in_features: int = 12, hidden: int = 32, out_features: int = 4):
            super().__init__()
            self.gc1 = GraphConvLayer(in_features, hidden)
            self.gc2 = GraphConvLayer(hidden, hidden)
            self.head = nn.Linear(hidden, out_features)

        def forward(self, x: torch.Tensor, adj: torch.Tensor) -> torch.Tensor:
            h = self.gc1(x, adj)
            h = self.gc2(h, adj)
            return self.head(h)
