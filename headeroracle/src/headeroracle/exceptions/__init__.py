"""Custom exceptions for Header Oracle service."""

from .errors import (
    ConfigurationError,
    EventProcessingError,
    FatalError,
    HeaderOracleError,
    NetworkConnectionError,
    RetryableError,
    TransactionError,
)

__all__ = [
    "ConfigurationError",
    "EventProcessingError",
    "FatalError",
    "HeaderOracleError",
    "NetworkConnectionError",
    "RetryableError",
    "TransactionError",
]
