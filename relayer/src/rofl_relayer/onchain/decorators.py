"""
Decorators and utility functions for on-chain operations.

This module provides retry logic and other decorators used across
the on-chain state reading functionality.
"""

import asyncio
import time
from functools import wraps
from typing import Callable
from web3.exceptions import Web3Exception
from .models import RPCError


def async_retry(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    exceptions: tuple = (Web3Exception, RPCError, ConnectionError, TimeoutError)
) -> Callable:
    """
    Async retry decorator with exponential backoff.
    
    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Initial delay between retries in seconds
        max_delay: Maximum delay between retries in seconds
        exponential_base: Base for exponential backoff calculation
        exceptions: Tuple of exceptions to catch and retry on
    
    Returns:
        Decorated function with retry logic
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            import structlog
            logger = structlog.get_logger(__name__)
            last_exception = None
            
            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    
                    if attempt == max_retries:
                        logger.error(
                            "Max retries exceeded for function",
                            func_name=func.__name__,
                            attempt=attempt + 1,
                            error=str(e)
                        )
                        break
                    
                    # Calculate delay with exponential backoff and jitter
                    delay = min(base_delay * (exponential_base ** attempt), max_delay)
                    jitter = delay * 0.1  # 10% jitter
                    actual_delay = delay + (time.time() % jitter)
                    
                    logger.warning(
                        "RPC call failed, retrying",
                        func_name=func.__name__,
                        attempt=attempt + 1,
                        max_retries=max_retries,
                        delay=actual_delay,
                        error=str(e)
                    )
                    
                    await asyncio.sleep(actual_delay)
            
            # Re-raise the last exception if all retries failed
            raise last_exception or RPCError("Max retries exceeded")
        
        return wrapper
    return decorator