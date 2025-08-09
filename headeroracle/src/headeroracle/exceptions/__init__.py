"""Custom exceptions for Header Oracle service."""

from .errors import (
    ConfigurationError,
    ConnectionError,
    EventProcessingError,
    FatalError,
    HeaderOracleError,
    RetryableError,
    TransactionError,
)

__all__ = [
    "ConfigurationError",
    "ConnectionError",
    "EventProcessingError",
    "FatalError",
    "HeaderOracleError",
    "RetryableError",
    "TransactionError",
]
