"""Logging configuration for the ROFL Relayer Service."""

import logging
import sys
from typing import Any, Dict, Optional

import structlog


def setup_logging(
    level: str = "INFO",
    json_logs: bool = True,
    correlation_id: Optional[str] = None,
) -> None:
    """
    Set up structured logging with JSON output.

    Args:
        level: Logging level (DEBUG, INFO, WARNING, ERROR)
        json_logs: Whether to output logs as JSON
        correlation_id: Optional correlation ID for distributed tracing
    """
    # Configure standard library logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, level.upper()),
    )

    # Configure structlog processors
    processors = [
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
    ]

    # Add correlation ID if provided
    if correlation_id:
        processors.append(lambda _, __, event_dict: {**event_dict, "correlation_id": correlation_id})

    # Add final renderer based on output format
    if json_logs:
        processors.append(structlog.processors.JSONRenderer())
    else:
        processors.append(structlog.dev.ConsoleRenderer())

    # Configure structlog
    structlog.configure(
        processors=processors,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str, **context: Any) -> structlog.BoundLogger:
    """
    Get a structured logger with optional context.

    Args:
        name: Logger name (usually __name__)
        **context: Additional context to bind to the logger

    Returns:
        Bound logger instance
    """
    logger = structlog.get_logger(name)
    if context:
        logger = logger.bind(**context)
    return logger


def log_event(
    logger: structlog.BoundLogger,
    event: str,
    level: str = "info",
    metrics: Optional[Dict[str, Any]] = None,
    **kwargs: Any,
) -> None:
    """
    Log an event with optional metrics.

    Args:
        logger: Logger instance
        event: Event name/description
        level: Log level
        metrics: Optional metrics dictionary
        **kwargs: Additional fields to log
    """
    log_method = getattr(logger, level.lower())
    
    # Prepare log data
    log_data = {"event": event, **kwargs}
    
    # Add metrics if provided
    if metrics:
        log_data["metrics"] = metrics
    
    log_method(**log_data)


class LogContext:
    """Context manager for temporary logging context."""

    def __init__(self, logger: structlog.BoundLogger, **context: Any):
        """Initialize log context."""
        self.logger = logger
        self.context = context
        self.original_logger = None

    def __enter__(self) -> structlog.BoundLogger:
        """Enter context and bind additional context."""
        self.original_logger = self.logger
        self.logger = self.logger.bind(**self.context)
        return self.logger

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Exit context and restore original logger."""
        self.logger = self.original_logger


def log_performance(logger: structlog.BoundLogger, operation: str):
    """
    Decorator to log performance metrics for a function.

    Args:
        logger: Logger instance
        operation: Name of the operation being measured
    """
    import functools
    import time

    def decorator(func):
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = await func(*args, **kwargs)
                duration = time.time() - start_time
                logger.info(
                    "Operation completed",
                    operation=operation,
                    duration_seconds=duration,
                    status="success",
                )
                return result
            except Exception as e:
                duration = time.time() - start_time
                logger.error(
                    "Operation failed",
                    operation=operation,
                    duration_seconds=duration,
                    status="error",
                    error=str(e),
                )
                raise

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = func(*args, **kwargs)
                duration = time.time() - start_time
                logger.info(
                    "Operation completed",
                    operation=operation,
                    duration_seconds=duration,
                    status="success",
                )
                return result
            except Exception as e:
                duration = time.time() - start_time
                logger.error(
                    "Operation failed",
                    operation=operation,
                    duration_seconds=duration,
                    status="error",
                    error=str(e),
                )
                raise

        # Return appropriate wrapper based on function type
        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator