"""Circuit breaker metrics tracking."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional
from enum import Enum


class CircuitState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"  # Normal operation - all calls pass through
    OPEN = "open"      # Failing - all calls blocked immediately
    HALF_OPEN = "half_open"  # Testing recovery - limited calls allowed


@dataclass
class CircuitBreakerMetrics:
    """Metrics for circuit breaker monitoring."""
    total_calls: int = 0
    successful_calls: int = 0
    failed_calls: int = 0
    rejected_calls: int = 0
    slow_calls: int = 0
    state_transitions: List[tuple] = field(default_factory=list)
    last_failure_time: Optional[datetime] = None
    last_success_time: Optional[datetime] = None
    consecutive_failures: int = 0
    consecutive_successes: int = 0
    error_counts: Dict[str, int] = field(default_factory=dict)
    response_times: List[float] = field(default_factory=list)
    
    def record_call(
        self,
        success: bool,
        response_time: float,
        error: Optional[Exception] = None,
        slow_call_threshold: Optional[float] = None
    ):
        """Record a call result.
        
        Args:
            success: Whether call succeeded
            response_time: Response time in seconds
            error: Exception if call failed
            slow_call_threshold: Threshold for slow calls in seconds
        """
        self.total_calls += 1
        self.response_times.append(response_time)
        
        # Track slow calls
        if slow_call_threshold and response_time > slow_call_threshold:
            self.slow_calls += 1
        
        if success:
            self.successful_calls += 1
            self.last_success_time = datetime.now(timezone.utc)
            self.consecutive_successes += 1
            self.consecutive_failures = 0
        else:
            self.failed_calls += 1
            self.last_failure_time = datetime.now(timezone.utc)
            self.consecutive_failures += 1
            self.consecutive_successes = 0
            
            if error:
                error_type = type(error).__name__
                self.error_counts[error_type] = self.error_counts.get(error_type, 0) + 1
    
    def record_rejection(self):
        """Record a rejected call."""
        self.rejected_calls += 1
        self.total_calls += 1
    
    def record_state_transition(self, from_state: CircuitState, to_state: CircuitState):
        """Record a state transition.
        
        Args:
            from_state: Previous state
            to_state: New state
        """
        self.state_transitions.append((
            datetime.now(timezone.utc),
            from_state.value,
            to_state.value
        ))
    
    def get_failure_rate(self) -> float:
        """Get current failure rate.
        
        Returns:
            Failure rate as percentage (0-100)
        """
        if self.total_calls == 0:
            return 0.0
        return (self.failed_calls / self.total_calls) * 100
    
    def get_average_response_time(self) -> float:
        """Get average response time.
        
        Returns:
            Average response time in seconds
        """
        if not self.response_times:
            return 0.0
        return sum(self.response_times) / len(self.response_times)