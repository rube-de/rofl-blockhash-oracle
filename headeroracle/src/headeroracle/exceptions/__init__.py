"""Custom exceptions for Header Oracle service."""

from .errors import (
    HeaderOracleError,
    ConfigurationError,
    ConnectionError,
    EventProcessingError,
    TransactionError,
    RetryableError,
    FatalError,
)

__all__ = [
    "HeaderOracleError",
    "ConfigurationError",
    "ConnectionError",
    "EventProcessingError",
    "TransactionError",
    "RetryableError",
    "FatalError",
]