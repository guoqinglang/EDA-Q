"""
Centralized configuration management for Q-EDA.

Supports YAML file config, environment variable overrides, and runtime updates.
Configuration sections map to each architectural layer.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any, Optional

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings


def _default_data_dir() -> Path:
    """Platform-appropriate user data directory."""
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "Q-EDA"


class UIConfig(BaseModel):
    """L0 - UI Layer configuration."""

    theme: str = "industrial_light"
    language: str = "zh"
    min_resolution: tuple[int, int] = (1024, 768)
    canvas_max_zoom: float = 100.0
    canvas_min_zoom: float = 0.01
    undo_history_limit: int = 100
    font_family: str = "Segoe UI"
    font_size: int = 10
    mdi_tab_position: str = "top"
    enable_3d_view: bool = True


class SidecarConfig(BaseModel):
    """L1 - Application Layer (FastAPI sidecar) configuration."""

    host: str = "127.0.0.1"
    port: int = 18800
    ws_path: str = "/ws"
    cors_origins: list[str] = ["*"]
    workers: int = 1
    log_level: str = "info"


class GeometryConfig(BaseModel):
    """Core Engine - Geometry kernel configuration."""

    default_engine: str = "gdstk"
    precision: float = 1e-9
    max_points_per_polygon: int = 8191
    default_unit: str = "um"
    default_database_unit: str = "nm"


class SimulationConfig(BaseModel):
    """Core Engine - Simulation configuration."""

    celery_broker: str = "redis://localhost:6379/0"
    celery_backend: str = "redis://localhost:6379/1"
    hfss_executable: str = ""
    ansys_version: str = "2024.1"
    max_concurrent_jobs: int = 4
    default_mesh_refinement: int = 3
    timeout_seconds: int = 7200


class AIConfig(BaseModel):
    """Core Engine - AI model engine configuration."""

    onnx_model_dir: str = "models/onnx"
    surrogate_model_path: str = ""
    rl_policy_path: str = ""
    enable_gpu_inference: bool = False
    max_rl_rounds: int = 1000
    bayesian_max_iterations: int = 50


class AetherQConfig(BaseModel):
    """AetherQ integration configuration."""

    gateway_url: str = "http://localhost:18789"
    gateway_ws_url: str = "ws://localhost:18789/ws"
    api_prefix: str = "/api/v1"
    reconnect_interval: float = 5.0
    max_reconnect_attempts: int = 20
    heartbeat_interval: float = 300.0
    session_timeout: float = 3600.0
    tool_call_timeout: float = 120.0


class DataConfig(BaseModel):
    """Data layer configuration."""

    local_db_path: str = "projects/.qeda/design.db"
    doris_host: str = ""
    doris_port: int = 9030
    doris_database: str = "qeda_warehouse"
    seatunnel_endpoint: str = ""
    enable_cloud_sync: bool = False


class ProjectConfig(BaseModel):
    """Project management configuration."""

    default_project_dir: str = "projects"
    auto_save_interval: int = 60
    git_auto_commit: bool = True
    max_recent_projects: int = 10
    sample_library_root: str = r"E:\work\Quantumchipdesin"


class LoggingConfig(BaseModel):
    """Logging configuration."""

    level: str = "INFO"
    log_dir: str = "logs"
    max_file_size: str = "50 MB"
    rotation: str = "1 day"
    retention: str = "30 days"
    format: str = (
        "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
        "<level>{message}</level>"
    )


class QEDASettings(BaseSettings):
    """
    Root configuration for Q-EDA.

    Priority: env vars > config file > defaults.
    Env var prefix: QEDA_ (e.g., QEDA_UI__THEME=dark)
    """

    ui: UIConfig = Field(default_factory=UIConfig)
    sidecar: SidecarConfig = Field(default_factory=SidecarConfig)
    geometry: GeometryConfig = Field(default_factory=GeometryConfig)
    simulation: SimulationConfig = Field(default_factory=SimulationConfig)
    ai: AIConfig = Field(default_factory=AIConfig)
    aetherq: AetherQConfig = Field(default_factory=AetherQConfig)
    data: DataConfig = Field(default_factory=DataConfig)
    project: ProjectConfig = Field(default_factory=ProjectConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    data_dir: Path = Field(default_factory=_default_data_dir)

    model_config = {"env_prefix": "QEDA_", "env_nested_delimiter": "__"}


class ConfigManager:
    """
    Singleton configuration manager (thread-safe).

    Loads configuration from YAML file, merges with environment overrides,
    and provides type-safe access to all settings.
    """

    _instance: Optional[ConfigManager] = None
    _settings: Optional[QEDASettings] = None
    _lock: threading.Lock = threading.Lock()

    def __new__(cls) -> ConfigManager:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    @property
    def settings(self) -> QEDASettings:
        if self._settings is None:
            self._settings = QEDASettings()
        return self._settings

    def load_from_file(self, path: Path | str) -> None:
        """Load configuration from a YAML file, merged with env overrides."""
        path = Path(path)
        if not path.exists():
            self._settings = QEDASettings()
            return

        with open(path, encoding="utf-8") as f:
            raw: dict[str, Any] = yaml.safe_load(f) or {}

        self._settings = QEDASettings(**raw)

    def load_from_dict(self, data: dict[str, Any]) -> None:
        """Load configuration from a dictionary."""
        self._settings = QEDASettings(**data)

    def save_to_file(self, path: Path | str) -> None:
        """Persist current configuration to a YAML file."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(
                self.settings.model_dump(mode="json"),
                f,
                default_flow_style=False,
                allow_unicode=True,
                sort_keys=False,
            )

    def reset(self) -> None:
        """Reset to default settings."""
        self._settings = QEDASettings()

    @classmethod
    def destroy(cls) -> None:
        """Destroy the singleton (for testing)."""
        cls._instance = None
        cls._settings = None


def get_config() -> QEDASettings:
    """Convenience accessor for the global configuration."""
    return ConfigManager().settings
