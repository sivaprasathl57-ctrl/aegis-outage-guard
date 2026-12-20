from __future__ import annotations

import numpy as np
from typing import Any


class AutoencoderScorer:
    """Compact PyTorch autoencoder reconstruction-error scorer (NumPy fallback if torch missing)."""

    def __init__(self) -> None:
        self.backend = "numpy_pca_fallback"
        self._model: Any = None
        self._mean = np.zeros(4)
        self._std = np.ones(4)
        self._fit_nominal()

    def _fit_nominal(self) -> None:
        rng = np.random.default_rng(7)
        nominal = np.column_stack(
            [
                rng.normal(1.0, 0.04, 120),
                rng.normal(1.0, 0.06, 120),
                rng.normal(0.0, 0.12, 120),
                rng.normal(0.05, 0.1, 120),
            ]
        ).astype(np.float32)
        self._mean = nominal.mean(axis=0)
        self._std = nominal.std(axis=0) + 1e-6
        normed = (nominal - self._mean) / self._std

        try:
            import torch  # type: ignore
            import torch.nn as nn  # type: ignore

            torch.manual_seed(7)
            model = nn.Sequential(
                nn.Linear(4, 8),
                nn.ReLU(),
                nn.Linear(8, 2),
                nn.ReLU(),
                nn.Linear(2, 8),
                nn.ReLU(),
                nn.Linear(8, 4),
            )
            opt = torch.optim.Adam(model.parameters(), lr=0.03)
            loss_fn = nn.MSELoss()
            tensor_x = torch.from_numpy(normed)
            for _ in range(45):
                opt.zero_grad()
                out = model(tensor_x)
                loss = loss_fn(out, tensor_x)
                loss.backward()
                opt.step()
            model.eval()
            self._model = model
            self.backend = "pytorch_autoencoder"
        except Exception:
            self.backend = "numpy_residual_scorer"

    def score_nodes(self, feature_map: dict[str, list[float]]) -> dict[str, float]:
        if not feature_map:
            return {}
        ids = list(feature_map.keys())
        X = np.array([feature_map[i] for i in ids], dtype=np.float32)
        normed = (X - self._mean) / self._std

        if self.backend == "pytorch_autoencoder" and self._model is not None:
            import torch  # type: ignore

            with torch.no_grad():
                t = torch.from_numpy(normed)
                recon = self._model(t).numpy()
            mse = ((normed - recon) ** 2).mean(axis=1)
        else:
            mse = (normed ** 2).mean(axis=1)

        out: dict[str, float] = {}
        for i, nid in enumerate(ids):
            val = float(mse[i])
            out[nid] = round(min(1.0, val / (val + 6.0)), 3)
        return out
