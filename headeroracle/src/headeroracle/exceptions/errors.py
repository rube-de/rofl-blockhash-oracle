"""Custom exception hierarchy for Header Oracle service."""


class HeaderOracleError(Exception):
    """Base exception for all Header Oracle errors."""
    pass


class ConfigurationError(HeaderOracleError):
    """Configuration-related errors."""
    pass


class ConnectionError(HeaderOracleError):
    """Network connection errors."""
    pass


class EventProcessingError(HeaderOracleError):
    """Event processing pipeline errors."""
    pass


class TransactionError(HeaderOracleError):
    """Transaction submission errors."""
    pass


class RetryableError(HeaderOracleError):
    """Errors that can be retried."""
    
    def __init__(self, message: str, retry_after: float = None):
        super().__init__(message)
        self.retry_after = retry_after


class FatalError(HeaderOracleError):
    """Fatal errors that require service restart."""
    pass