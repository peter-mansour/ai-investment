"""Application-level exceptions."""
from __future__ import annotations


class AppError(Exception):
    """Base class for all application errors."""


class NotFoundError(AppError):
    """Resource not found."""

    def __init__(self, resource: str, identifier: str | int) -> None:
        super().__init__(f"{resource} '{identifier}' not found")
        self.resource = resource
        self.identifier = identifier


class IngestionError(AppError):
    """Data ingestion failed."""


class ProviderError(AppError):
    """External provider (Yahoo, SEC, Gemini) returned an error."""


class ScoringError(AppError):
    """Quant scoring calculation failed."""
