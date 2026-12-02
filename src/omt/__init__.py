"""Open Model Tiering (OMT) reference implementation."""

__version__ = "0.1.0"

from omt.classifier import classify_evaluations, optimal_1d_kmeans
from omt.models import (
    ClassifiedModel,
    MethodologyConfig,
    RawEvaluationSnapshot,
    RawModelEvaluation,
    RegistryDocument,
)

__all__ = [
    "__version__",
    "ClassifiedModel",
    "MethodologyConfig",
    "RawEvaluationSnapshot",
    "RawModelEvaluation",
    "RegistryDocument",
    "classify_evaluations",
    "optimal_1d_kmeans",
]
