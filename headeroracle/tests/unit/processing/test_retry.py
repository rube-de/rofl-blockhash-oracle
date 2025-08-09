"""Unit tests for retry mechanisms."""

import asyncio
import pytest
from unittest.mock import Mock, AsyncMock

from headeroracle.processing.retry import (
    ExponentialBackoff,
    retry_with_policy
)
from headeroracle.exceptions.errors import RetryableError, MaxRetriesExceededError


@pytest.mark.asyncio
class TestRetryPolicies:
    """Test different retry policies."""
    
    def test_exponential_backoff_delay(self):
        """Test exponential backoff delay calculation."""
        policy = ExponentialBackoff(
            base_delay=1.0,
            max_delay=10.0,
            exponential_base=2.0,
            jitter=False
        )
        
        # Test exponential growth
        assert policy.get_delay(0) == 1.0  # 1 * 2^0
        assert policy.get_delay(1) == 2.0  # 1 * 2^1
        assert policy.get_delay(2) == 4.0  # 1 * 2^2
        assert policy.get_delay(3) == 8.0  # 1 * 2^3
        assert policy.get_delay(4) == 10.0  # Capped at max_delay
    
    def test_exponential_backoff_with_jitter(self):
        """Test exponential backoff with jitter."""
        policy = ExponentialBackoff(
            base_delay=1.0,
            jitter=True
        )
        
        # With jitter, delay should be between 0.5x and 1.5x base
        delay = policy.get_delay(0)
        assert 0.5 <= delay <= 1.5
    
    def test_should_retry(self):
        """Test retry decision logic."""
        policy = ExponentialBackoff(
            max_retries=3,
            retryable_exceptions=[RetryableError]
        )
        
        # Should retry for retryable errors
        assert policy.should_retry(0, RetryableError("test")) is True
        assert policy.should_retry(2, RetryableError("test")) is True
        
        # Should not retry after max retries
        assert policy.should_retry(3, RetryableError("test")) is False
        
        # Should not retry for non-retryable errors
        assert policy.should_retry(0, ValueError("test")) is False


@pytest.mark.asyncio
class TestRetryExecution:
    """Test retry execution functions."""
    
    async def test_retry_with_policy_success(self):
        """Test successful execution without retries."""
        policy = ExponentialBackoff(max_retries=3)
        
        async def success_func():
            return "success"
        
        result = await retry_with_policy(success_func, policy)
        assert result == "success"
    
    async def test_retry_with_policy_eventual_success(self):
        """Test eventual success after retries."""
        policy = ExponentialBackoff(
            base_delay=0.01,
            max_retries=3
        )
        
        call_count = 0
        
        async def eventual_success():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise RetryableError("Temporary failure")
            return "success"
        
        result = await retry_with_policy(eventual_success, policy)
        assert result == "success"
        assert call_count == 3
    
    async def test_retry_with_policy_max_retries(self):
        """Test max retries exceeded."""
        policy = ExponentialBackoff(
            base_delay=0.01,
            max_retries=2
        )
        
        async def always_fails():
            raise RetryableError("Always fails")
        
        with pytest.raises(MaxRetriesExceededError):
            await retry_with_policy(always_fails, policy)
    
    async def test_retry_with_policy_non_retryable(self):
        """Test non-retryable error."""
        policy = ExponentialBackoff(
            retryable_exceptions=[RetryableError]
        )
        
        async def raises_value_error():
            raise ValueError("Not retryable")
        
        with pytest.raises(ValueError):
            await retry_with_policy(raises_value_error, policy)
    
    async def test_retry_callback(self):
        """Test retry callback execution."""
        policy = ExponentialBackoff(
            base_delay=0.01,
            max_retries=2
        )
        
        callbacks = []
        
        def on_retry(context):
            callbacks.append(context.attempt)
        
        async def fails_once():
            if len(callbacks) == 0:
                raise RetryableError("First failure")
            return "success"
        
        result = await retry_with_policy(fails_once, policy, on_retry)
        
        assert result == "success"
        assert callbacks == [1]  # Called on first retry