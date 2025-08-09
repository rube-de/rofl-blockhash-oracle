"""Custom exception hierarchy for Header Oracle service."""


class HeaderOracleError(Exception):
    """Base exception for all Header Oracle errors."""



class ConfigurationError(HeaderOracleError):
    """Configuration-related errors."""



class NetworkConnectionError(HeaderOracleError):
    """Network connection errors."""



class EventProcessingError(HeaderOracleError):
    """Event processing pipeline errors."""



class ProcessingError(EventProcessingError):
    """General processing error."""



class TransactionError(HeaderOracleError):
    """Transaction submission errors."""



class RetryableError(HeaderOracleError):
    """Errors that can be retried."""

    def __init__(self, message: str, retry_after: float | None = None):
        super().__init__(message)
        self.retry_after = retry_after


class MaxRetriesExceededError(RetryableError):
    """Maximum retry attempts exceeded."""



class FatalError(HeaderOracleError):
    """Fatal errors that require service restart."""



class QueueFullError(HeaderOracleError):
    """Event queue is full."""



class QueueEmptyError(HeaderOracleError):
    """Event queue is empty."""



class CircuitOpenError(HeaderOracleError):
    """Circuit breaker is open."""



class CircuitHalfOpenError(HeaderOracleError):
    """Circuit breaker is half-open and at max calls."""

