"""Explainable AI: TreeSHAP (основной) и LIME (перекрёстная проверка)."""

from src.xai.compare import run_xai_experiment
from src.xai.explainers import explain_instance, load_explainers

__all__ = ["run_xai_experiment", "explain_instance", "load_explainers"]
