"""
AI 代理模型引擎 - FFNN/GNN 本地推理

支持 ONNX 格式模型，用于:
  - 单元件频率/非谐性/T1 快速预测
  - 芯片级串扰与频率碰撞预测

无模型时使用简单经验公式作为回退。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from loguru import logger

from qeda.config import get_config


class SurrogateModelEngine:
    """
    AI 代理模型推理引擎。

    加载 ONNX 模型，对几何参数进行毫秒级预测。
    无模型时使用线性经验公式。
    """

    def __init__(self, model_path: Optional[Path] = None) -> None:
        cfg = get_config().ai
        self._model_path = Path(model_path or cfg.surrogate_model_path or "")
        self._session = None
        self._loaded = False
        if self._model_path.exists():
            self._load_onnx()

    def _load_onnx(self) -> None:
        try:
            import onnxruntime as ort
            self._session = ort.InferenceSession(
                str(self._model_path),
                providers=["CPUExecutionProvider"],
            )
            self._loaded = True
            logger.info("Surrogate ONNX model loaded: {}", self._model_path)
        except ImportError:
            logger.warning("onnxruntime not installed, using heuristic fallback")
        except Exception:
            logger.exception("Failed to load ONNX model")

    def predict_single_component(
        self,
        cross_width: float = 0.02,
        cross_length: float = 0.2,
        cross_gap: float = 0.02,
        jj_area: float = 0.04,
        **kwargs: Any,
    ) -> dict[str, float]:
        """
        预测单元件（如 Xmon）的量子参数。

        Returns:
            frequency_ghz, anharmonicity_mhz, t1_us (预测值)
        """
        if self._loaded and self._session:
            return self._predict_onnx(
                cross_width, cross_length, cross_gap, jj_area, **kwargs
            )
        return self._predict_heuristic(
            cross_width, cross_length, cross_gap, jj_area, **kwargs
        )

    def _predict_onnx(
        self,
        cross_width: float,
        cross_length: float,
        cross_gap: float,
        jj_area: float,
        **kwargs: Any,
    ) -> dict[str, float]:
        import numpy as np

        input_names = [inp.name for inp in self._session.get_inputs()]
        input_data = np.array([[
            cross_width * 1e3,  # mm -> um scale
            cross_length * 1e3,
            cross_gap * 1e3,
            jj_area,
        ]], dtype=np.float32)
        if len(input_names) > 1:
            input_data = {input_names[0]: input_data}

        outputs = self._session.run(None, input_data)
        return {
            "frequency_ghz": float(outputs[0][0][0]) if outputs else 5.0,
            "anharmonicity_mhz": float(outputs[0][0][1]) if len(outputs[0][0]) > 1 else 200.0,
            "t1_us": float(outputs[0][0][2]) if len(outputs[0][0]) > 2 else 80.0,
        }

    def _predict_heuristic(
        self,
        cross_width: float,
        cross_length: float,
        cross_gap: float,
        jj_area: float,
        **kwargs: Any,
    ) -> dict[str, float]:
        """经验公式回退：基于几何的粗略估计。"""
        f0 = 5.0 - (cross_width * 100) + (jj_area * 2)
        anharm = 200.0 - (cross_length * 50)
        t1 = 80.0 - (cross_gap * 500)
        return {
            "frequency_ghz": max(4.0, min(6.0, f0)),
            "anharmonicity_mhz": max(100.0, min(300.0, anharm)),
            "t1_us": max(10.0, min(150.0, t1)),
        }

    def predict_chip_crosstalk(
        self,
        adjacency: list[tuple[int, int]],
        node_features: list[dict[str, float]],
    ) -> list[list[float]]:
        """
        预测芯片级串扰矩阵。

        adjacency: [(i,j), ...] 耦合边
        node_features: 每个节点的几何/电学特征
        Returns: NxN 串扰矩阵 (Hz)
        """
        n = len(node_features)
        matrix = [[0.0] * n for _ in range(n)]
        for i, j in adjacency:
            if i < n and j < n:
                matrix[i][j] = matrix[j][i] = 1e6
        return matrix

    @property
    def is_loaded(self) -> bool:
        return self._loaded
