"""Retry mechanisms with exponential backoff."""

import asyncio
import random
from typing import Callable, TypeVar, Optional
import structlog

logger = structlog.get_logger(__name__)

T = TypeVar('T')


class RetryStrategy:
    """Configurable retry strategy with exponential backoff."""
    
    def __init__(
        self,
        max_retries: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        exponential_base: float = 2.0,
        jitter: bool = True
    ):
        """Initialize retry strategy."""
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.exponential_base = exponential_base
        self.jitter = jitter
        
    def calculate_delay(self, attempt: int) -> float:
        """Calculate delay for given attempt number."""
        # TODO: Implement in HO-CORE-002
        delay = min(
            self.base_delay * (self.exponential_base ** attempt),
            self.max_delay
        )
        
        if self.jitter:
            delay = delay * (0.5 + random.random())
        
        return delay


async def retry_with_backoff(
    func: Callable,
    strategy: RetryStrategy,
    retryable_exceptions: tuple = (Exception,)
) -> T:
    """Execute function with retry logic."""
    # TODO: Implement in HO-CORE-002
    last_exception = None
    
    for attempt in range(strategy.max_retries):
        try:
            return await func()
        except retryable_exceptions as e:
            last_exception = e
            if attempt < strategy.max_retries - 1:
                delay = strategy.calculate_delay(attempt)
                logger.warning(
                    "Retry attempt failed, backing off",
                    attempt=attempt + 1,
                    delay=delay,
                    error=str(e)
                )
                await asyncio.sleep(delay)
            else:
                logger.error("All retry attempts exhausted", error=str(e))
    
    raise last_exception