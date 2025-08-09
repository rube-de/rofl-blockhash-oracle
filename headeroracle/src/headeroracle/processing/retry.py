"""Retry mechanisms with exponential backoff."""

import asyncio
import random
import time
from dataclasses import dataclass
from typing import Callable, List, Optional, Type, TypeVar

from ..core.logging import get_logger
from ..exceptions.errors import RetryableError, MaxRetriesExceededError

logger = get_logger(__name__)

T = TypeVar('T')


class ExponentialBackoff:
    """Exponential backoff retry policy with jitter."""
    
    def __init__(
        self,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        exponential_base: float = 2.0,
        max_retries: int = 3,
        jitter: bool = True,
        retryable_exceptions: Optional[List[Type[Exception]]] = None
    ):
        """Initialize exponential backoff policy.
        
        Args:
            base_delay: Initial delay in seconds
            max_delay: Maximum delay in seconds
            exponential_base: Base for exponential calculation
            max_retries: Maximum number of retries
            jitter: Add randomization to delays
            retryable_exceptions: List of exceptions to retry on
        """
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.exponential_base = exponential_base
        self.max_retries = max_retries
        self.jitter = jitter
        self.retryable_exceptions = retryable_exceptions or [RetryableError]
    
    def get_delay(self, retry_count: int) -> float:
        """Calculate delay with exponential backoff.
        
        Args:
            retry_count: Current retry count
            
        Returns:
            Delay in seconds
        """
        # Calculate exponential delay
        delay = min(
            self.base_delay * (self.exponential_base ** retry_count),
            self.max_delay
        )
        
        # Add jitter if enabled
        if self.jitter:
            # Add random jitter between 0.5x and 1.5x the delay
            delay = delay * (0.5 + random.random())
        
        return delay
    
    def should_retry(self, retry_count: int, exception: Exception) -> bool:
        """Determine if we should retry.
        
        Args:
            retry_count: Current retry count
            exception: Exception that occurred
            
        Returns:
            True if should retry
        """
        # Check retry count
        if retry_count >= self.max_retries:
            return False
        
        # Check if exception is retryable
        return any(
            isinstance(exception, exc_type)
            for exc_type in self.retryable_exceptions
        )


@dataclass
class RetryContext:
    """Context information for retry operations."""
    attempt: int
    total_attempts: int
    elapsed_time: float
    last_exception: Optional[Exception]
    delays: List[float]


async def retry_with_policy(
    func: Callable[[], T],
    policy: ExponentialBackoff,
    on_retry: Optional[Callable[[RetryContext], None]] = None
) -> T:
    """Execute async function with retry policy.
    
    Args:
        func: Async function to execute
        policy: Retry policy to use
        on_retry: Optional callback on each retry
        
    Returns:
        Function result
        
    Raises:
        MaxRetriesExceededError: If all retries exhausted
    """
    start_time = time.time()
    last_exception = None
    delays = []
    
    for attempt in range(policy.max_retries + 1):
        try:
            # Execute function
            if asyncio.iscoroutinefunction(func):
                result = await func()
            else:
                result = func()
                # If func() returns a coroutine, await it
                if asyncio.iscoroutine(result):
                    result = await result
            return result
                
        except Exception as e:
            last_exception = e
            
            # Check if we have more attempts (attempt is 0-indexed, so on the last attempt we should raise)
            if attempt >= policy.max_retries:
                logger.error(
                    "Max retries exhausted",
                    attempts=attempt + 1,
                    error=str(e)
                )
                raise MaxRetriesExceededError(
                    f"Failed after {attempt + 1} attempts: {str(e)}"
                ) from e
            
            # Check if we should retry
            if not policy.should_retry(attempt, e):
                logger.error(
                    "Exception not retryable",
                    attempt=attempt + 1,
                    error=str(e)
                )
                raise
            
            # Calculate delay
            delay = policy.get_delay(attempt)
            delays.append(delay)
            
            # Create retry context
            context = RetryContext(
                attempt=attempt + 1,
                total_attempts=policy.max_retries + 1,
                elapsed_time=time.time() - start_time,
                last_exception=e,
                delays=delays
            )
            
            # Call retry callback if provided
            if on_retry:
                on_retry(context)
            
            logger.warning(
                "Retrying after error",
                attempt=attempt + 1,
                max_attempts=policy.max_retries + 1,
                delay=delay,
                error=str(e)
            )
            
            # Wait before retry
            await asyncio.sleep(delay)
    
    # Should never reach here
    raise MaxRetriesExceededError(
        f"Failed after {policy.max_retries + 1} attempts"
    )