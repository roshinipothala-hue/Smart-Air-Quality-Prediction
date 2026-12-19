"""PyTorch ConvLSTM spatiotemporal forecasting architecture.

Honestly checks runtime availability of PyTorch so the platform never claims
a deep-learning model is trained unless execution actually succeeds.
"""
from __future__ import annotations

try:
    import torch
    import torch.nn as nn

    HAS_TORCH = True
except Exception:
    torch = None  # type: ignore
    nn = None  # type: ignore
    HAS_TORCH = False


def get_convlstm_status() -> dict:
    return {
        "architecture": "ConvLSTM",
        "pytorch_available": HAS_TORCH,
        "torch_version": getattr(torch, "__version__", None) if HAS_TORCH else None,
        "note": (
            "PyTorch ConvLSTM module ready for training."
            if HAS_TORCH
            else "PyTorch is not installed in this Python runtime (install torch on Python 3.10-3.12 or Docker image)."
        ),
    }


if HAS_TORCH:

    class ConvLSTMCell(nn.Module):
        def __init__(self, in_channels: int, hidden_channels: int, kernel_size: int = 3):
            super().__init__()
            pad = kernel_size // 2
            self.hidden_channels = hidden_channels
            self.conv = nn.Conv2d(
                in_channels + hidden_channels, 4 * hidden_channels, kernel_size, padding=pad
            )

        def forward(self, x: torch.Tensor, h_prev: torch.Tensor, c_prev: torch.Tensor):
            combined = torch.cat([x, h_prev], dim=1)
            gates = self.conv(combined)
            i, f, o, g = torch.chunk(gates, 4, dim=1)
            i = torch.sigmoid(i)
            f = torch.sigmoid(f)
            o = torch.sigmoid(o)
            g = torch.tanh(g)
            c = f * c_prev + i * g
            h = o * torch.tanh(c)
            return h, c

    class SpatioTemporalConvLSTM(nn.Module):
        """Compact ConvLSTM for regional Delhi NCR gridded pollutant sequences."""

        def __init__(self, in_channels: int = 8, hidden_channels: int = 24, out_channels: int = 4):
            super().__init__()
            self.cell = ConvLSTMCell(in_channels, hidden_channels, kernel_size=3)
            self.head = nn.Conv2d(hidden_channels, out_channels, kernel_size=1)

        def forward(self, x_seq: torch.Tensor) -> torch.Tensor:
            # x_seq: (batch, time, channels, height, width)
            b, t, _, h, w = x_seq.shape
            device = x_seq.device
            h_cur = torch.zeros(b, self.cell.hidden_channels, h, w, device=device)
            c_cur = torch.zeros(b, self.cell.hidden_channels, h, w, device=device)
            for step in range(t):
                h_cur, c_cur = self.cell(x_seq[:, step], h_cur, c_cur)
            return self.head(h_cur)
