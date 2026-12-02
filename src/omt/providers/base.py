"""Pluggable benchmark provider interface for Open Model Tiering (OMT)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from omt.models import RawEvaluationSnapshot


class BenchmarkProvider(ABC):
    """Abstract base class for independent AI evaluation providers."""

    name: str = ""
    description: str = ""

    @abstractmethod
    def fetch(self) -> RawEvaluationSnapshot:
        """Fetch and normalize current model evaluations from the provider."""
