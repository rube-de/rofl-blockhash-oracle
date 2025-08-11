"""Circuit breaker pattern for fault tolerance."""

import asyncio
import time
from collections.abc import Callable
from typing import Any, TypeVar

from headeroracle.core.logging import get_logger
from headeroracle.exceptions.errors import CircuitHalfOpenError, CircuitOpenError

from .circuit_breaker_metrics import CircuitBreakerMetrics, CircuitState

logger = get_logger(__name__)

T = TypeVar("T")


class CircuitBreaker:
    """Circuit breaker for preventing cascade failures."""

    def __init__(
        self,
        name: str = "default",
        failure_threshold: int = 5,
        success_threshold: int = 2,
        recovery_timeout: float = 60.0,
        half_open_max_calls: int = 1,
        failure_rate_threshold: float | None = None,
        slow_call_threshold: float | None = None,
        slow_call_rate_threshold: float | None = None,
        monitoring_window: float = 60.0,
    ):
        """Initialize circuit breaker.

        Args:
            name: Circuit breaker name for identification
            failure_threshold: Number of failures to open circuit
            success_threshold: Number of successes to close from half-open
            recovery_timeout: Seconds to wait before attempting recovery
            half_open_max_calls: Max concurrent calls in half-open state
            failure_rate_threshold: Failure rate percentage to open circuit
            slow_call_threshold: Response time threshold for slow calls
            slow_call_rate_threshold: Slow call rate to open circuit
            monitoring_window: Time window for rate calculations
        """
        self.name = name
        self.failure_threshold = failure_threshold
        self.success_threshold = success_threshold
        self.recovery_timeout = recovery_timeout
        self.half_open_max_calls = half_open_max_calls
        self.failure_rate_threshold = failure_rate_threshold
        self.slow_call_threshold = slow_call_threshold
        self.slow_call_rate_threshold = slow_call_rate_threshold
        self.monitoring_window = monitoring_window

        # State management
        self._state = CircuitState.CLOSED
        self._state_lock = asyncio.Lock()

        # Counters
        self._failure_count = 0
        self._success_count = 0
        self._half_open_calls = 0

        # Timing
        self._last_failure_time: float | None = None
        self._state_changed_at: float = time.time()

        # Metrics
        self.metrics = CircuitBreakerMetrics()

        # Call history for rate calculations
        self._call_history: list[tuple] = []  # (timestamp, success, response_time)

        logger.info(
            "Circuit breaker initialized",
            name=self.name,
            failure_threshold=self.failure_threshold,
        )

    @property
    def state(self) -> CircuitState:
        """Get current circuit state."""
        return self._state

    async def call(
        self, func: Callable[[], Any], fallback: Callable[[], Any] | None = None
    ) -> Any:
        """Execute function through circuit breaker.

        Args:
            func: Function to execute (sync or async)
            fallback: Optional fallback function if circuit is open

        Returns:
            Function result

        Raises:
            CircuitOpenError: If circuit is open and no fallback
            CircuitHalfOpenError: If half-open and max calls exceeded
        """
        # Check if circuit should transition
        await self._check_state_transition()

        # Handle based on current state
        if self._state == CircuitState.OPEN:
            return await self._handle_open_state(fallback)

        if self._state == CircuitState.HALF_OPEN:
            result = await self._handle_half_open_state(fallback)
            if result is not None:
                return result

        # Execute the function
        return await self._execute_function(func)

    async def _handle_open_state(self, fallback: Callable[[], Any] | None) -> Any:
        """Handle circuit open state."""
        self.metrics.record_rejection()

        if fallback:
            logger.debug("Circuit open, using fallback", circuit=self.name)
            return await self._execute_fallback(fallback)

        raise CircuitOpenError(f"Circuit breaker '{self.name}' is OPEN")

    async def _handle_half_open_state(
        self, fallback: Callable[[], Any] | None
    ) -> Any | None:
        """Handle circuit half-open state."""
        async with self._state_lock:
            if self._half_open_calls >= self.half_open_max_calls:
                self.metrics.record_rejection()

                if fallback:
                    return await self._execute_fallback(fallback)

                raise CircuitHalfOpenError(
                    f"Circuit breaker '{self.name}' is HALF_OPEN and at max calls"
                )

            self._half_open_calls += 1
        return None

    async def _execute_fallback(self, fallback: Callable[[], Any]) -> Any:
        """Execute fallback function."""
        if asyncio.iscoroutinefunction(fallback):
            return await fallback()
        result = fallback()
        if asyncio.iscoroutine(result):
            return await result
        return result

    async def _execute_function(self, func: Callable[[], Any]) -> Any:
        """Execute the main function with monitoring."""
        start_time = time.time()

        try:
            # Execute function
            if asyncio.iscoroutinefunction(func):
                result = await func()
            else:
                result = func()
                # If func() returns a coroutine, await it
                if asyncio.iscoroutine(result):
                    result = await result

            # Record success
            response_time = time.time() - start_time
            await self._on_success(response_time)

            return result

        except Exception as e:
            # Record failure
            response_time = time.time() - start_time
            await self._on_failure(response_time, e)
            raise

        finally:
            # Decrement half-open counter if needed
            if self._state == CircuitState.HALF_OPEN:
                async with self._state_lock:
                    self._half_open_calls -= 1

    async def _check_state_transition(self) -> None:
        """Check if state should transition."""
        async with self._state_lock:
            current_time = time.time()

            # Check if should transition from OPEN to HALF_OPEN
            if self._state == CircuitState.OPEN:
                if (
                    self._last_failure_time
                    and current_time - self._last_failure_time >= self.recovery_timeout
                ):
                    await self._transition_to(CircuitState.HALF_OPEN)

            # Check failure rate if configured
            elif self._state == CircuitState.CLOSED:
                if self.failure_rate_threshold:
                    failure_rate = self._calculate_failure_rate()
                    # Need both minimum failures AND failure rate threshold
                    if (
                        self._failure_count >= self.failure_threshold
                        and failure_rate >= self.failure_rate_threshold
                    ):
                        await self._transition_to(CircuitState.OPEN)
                        return

                # Check slow call rate if configured
                if self.slow_call_threshold and self.slow_call_rate_threshold:
                    slow_rate = self._calculate_slow_call_rate()
                    total_calls = len(self._call_history)
                    # Need minimum calls before considering slow call rate
                    if (
                        total_calls >= self.failure_threshold
                        and slow_rate >= self.slow_call_rate_threshold
                    ):
                        await self._transition_to(CircuitState.OPEN)

    async def _on_success(self, response_time: float) -> None:
        """Handle successful call.

        Args:
            response_time: Response time in seconds
        """
        async with self._state_lock:
            self.metrics.record_call(
                True, response_time, slow_call_threshold=self.slow_call_threshold
            )
            self._record_call(True, response_time)

            if self._state == CircuitState.HALF_OPEN:
                self._success_count += 1
                self._failure_count = 0

                logger.debug(
                    "Half-open success",
                    circuit=self.name,
                    successes=self._success_count,
                    threshold=self.success_threshold,
                )

                if self._success_count >= self.success_threshold:
                    await self._transition_to(CircuitState.CLOSED)
                    self._success_count = 0

            elif self._state == CircuitState.CLOSED:
                # Only reset failure count if not using rate-based thresholds
                if not self.failure_rate_threshold:
                    self._failure_count = 0

    async def _on_failure(self, response_time: float, error: Exception) -> None:
        """Handle failed call.

        Args:
            response_time: Response time in seconds
            error: Exception that occurred
        """
        async with self._state_lock:
            self.metrics.record_call(
                False,
                response_time,
                error,
                slow_call_threshold=self.slow_call_threshold,
            )
            self._record_call(False, response_time)
            self._last_failure_time = time.time()

            if self._state == CircuitState.HALF_OPEN:
                # Any failure in half-open goes back to open
                await self._transition_to(CircuitState.OPEN)
                self._success_count = 0

            elif self._state == CircuitState.CLOSED:
                self._failure_count += 1

                logger.debug(
                    "Circuit failure",
                    circuit=self.name,
                    failures=self._failure_count,
                    threshold=self.failure_threshold,
                )

                # Check if we should open based on failure threshold
                # Only use traditional failure count if no rate thresholds are configured
                if (
                    not self.failure_rate_threshold
                    and self._failure_count >= self.failure_threshold
                ):
                    await self._transition_to(CircuitState.OPEN)

    async def _transition_to(self, new_state: CircuitState) -> None:
        """Transition to new state.

        Args:
            new_state: State to transition to
        """
        if self._state == new_state:
            return

        old_state = self._state
        self._state = new_state
        self._state_changed_at = time.time()

        # Reset counters on state change
        if new_state == CircuitState.HALF_OPEN:
            self._half_open_calls = 0
            self._success_count = 0
            self._failure_count = 0

        self.metrics.record_state_transition(old_state, new_state)

        logger.info(
            "Circuit breaker state changed",
            circuit=self.name,
            from_state=old_state.value,
            to_state=new_state.value,
        )

    def _record_call(self, success: bool, response_time: float) -> None:
        """Record call in history for rate calculations.

        Args:
            success: Whether call succeeded
            response_time: Response time in seconds
        """
        current_time = time.time()
        self._call_history.append((current_time, success, response_time))

        # Clean old entries
        cutoff_time = current_time - self.monitoring_window
        self._call_history = [
            entry for entry in self._call_history if entry[0] > cutoff_time
        ]

    def _calculate_failure_rate(self) -> float:
        """Calculate current failure rate.

        Returns:
            Failure rate as percentage (0-100)
        """
        if not self._call_history:
            return 0.0

        total = len(self._call_history)
        failures = sum(1 for _, success, _ in self._call_history if not success)

        return (failures / total) * 100

    def _calculate_slow_call_rate(self) -> float:
        """Calculate slow call rate.

        Returns:
            Slow call rate as percentage (0-100)
        """
        if not self._call_history or not self.slow_call_threshold:
            return 0.0

        total = len(self._call_history)
        slow = sum(
            1
            for _, _, response_time in self._call_history
            if response_time > self.slow_call_threshold
        )

        return (slow / total) * 100

    async def reset(self) -> None:
        """Manually reset circuit breaker to closed state."""
        async with self._state_lock:
            await self._transition_to(CircuitState.CLOSED)
            self._failure_count = 0
            self._success_count = 0
            self._half_open_calls = 0
            self._last_failure_time = None

            logger.info("Circuit breaker manually reset", circuit=self.name)

    def get_metrics(self) -> dict[str, Any]:
        """Get circuit breaker metrics.

        Returns:
            Dictionary of metrics
        """
        uptime = time.time() - self._state_changed_at

        return {
            "name": self.name,
            "state": self._state.value,
            "state_uptime": uptime,
            "total_calls": self.metrics.total_calls,
            "successful_calls": self.metrics.successful_calls,
            "failed_calls": self.metrics.failed_calls,
            "rejected_calls": self.metrics.rejected_calls,
            "slow_calls": self.metrics.slow_calls,
            "failure_rate": self.metrics.get_failure_rate(),
            "avg_response_time": self.metrics.get_average_response_time(),
            "consecutive_failures": self.metrics.consecutive_failures,
            "consecutive_successes": self.metrics.consecutive_successes,
            "error_counts": dict(self.metrics.error_counts),
            "state_transitions": len(self.metrics.state_transitions),
        }
