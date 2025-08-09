"""Blockchain header processor with strict sequential ordering guarantees."""

import asyncio
from typing import Dict, Any, Optional, Callable, Union, Awaitable
from dataclasses import dataclass

from .queue import EventQueue, QueuedEvent
from .retry import ExponentialBackoff, retry_with_policy, RetryContext
from .circuit_breaker import CircuitBreaker
from ..core.logging import get_logger
from ..exceptions.errors import ProcessingError, RetryableError

logger = get_logger(__name__)


@dataclass
class ProcessorStats:
    """Statistics for the sequential processor."""
    total_processed: int = 0
    successful_processed: int = 0
    failed_processed: int = 0
    current_block: Optional[int] = None
    total_retries: int = 0
    circuit_breaker_trips: int = 0


class EventProcessor:
    """Event processor specifically designed for blockchain headers.
    
    This processor ensures that headers are processed in strict sequential block order
    and uses immediate retry with exponential backoff for failures. Unlike general
    event processors, this maintains ordering guarantees required for blockchain data.
    """

    def __init__(
        self,
        queue: EventQueue,
        handler: Union[Callable[[QueuedEvent], Any], Callable[[QueuedEvent], Awaitable[Any]]],
        max_retries: int = 5,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        circuit_breaker_failure_threshold: int = 10,
        circuit_breaker_recovery_timeout: float = 30.0
    ):
        """Initialize sequential processor.
        
        Args:
            queue: Event queue to process from
            handler: Function to handle each event
            max_retries: Maximum retries per event
            base_delay: Initial delay for exponential backoff
            max_delay: Maximum delay between retries
            circuit_breaker_failure_threshold: Failures before circuit opens
            circuit_breaker_recovery_timeout: Time before attempting recovery
        """
        self.queue = queue
        self.handler = handler
        self.stats = ProcessorStats()
        
        # Retry policy for immediate retries
        self.retry_policy = ExponentialBackoff(
            base_delay=base_delay,
            max_delay=max_delay,
            max_retries=max_retries,
            retryable_exceptions=[RetryableError, ProcessingError]
        )
        
        # Circuit breaker to prevent cascade failures
        self.circuit_breaker = CircuitBreaker(
            failure_threshold=circuit_breaker_failure_threshold,
            recovery_timeout=circuit_breaker_recovery_timeout
        )
        
        self._processing = False
        self._stop_event = asyncio.Event()
    
    async def start(self) -> None:
        """Start the sequential processor."""
        if self._processing:
            logger.warning("Processor already running")
            return
            
        self._processing = True
        self._stop_event.clear()
        
        logger.info("Starting blockchain header processor")
        
        try:
            await self._process_loop()
        except ProcessingError as e:
            # Critical error - re-raise to caller
            logger.error("Processor stopped due to critical error", error=str(e))
            raise
        except Exception as e:
            logger.error("Processor loop failed", error=str(e))
            raise
        finally:
            self._processing = False
    
    async def stop(self) -> None:
        """Stop the sequential processor."""
        if not self._processing:
            return
            
        logger.info("Stopping blockchain header processor")
        self._stop_event.set()
        
        # Wait for processing to complete
        while self._processing:
            await asyncio.sleep(0.1)
    
    async def _process_loop(self) -> None:
        """Main processing loop - processes events sequentially."""
        while not self._stop_event.is_set():
            try:
                # Get next event (blocks until available)
                event = await self.queue.dequeue(timeout=1.0)
                if event is None:
                    continue  # Timeout, check stop event
                
                # Process event with immediate retries
                await self._process_event_with_retries(event)
                
            except ProcessingError as e:
                # Critical processing error - stop the processor
                logger.error("Critical processing error - stopping processor", error=str(e))
                self._processing = False
                raise  # Re-raise so tests can catch it
            except Exception as e:
                # Other unexpected errors - log but continue
                logger.error("Unexpected error in process loop", error=str(e))
                await asyncio.sleep(1.0)  # Brief pause before continuing
    
    async def _process_event_with_retries(self, event: QueuedEvent) -> None:
        """Process single event with immediate retry logic.
        
        This method ensures that events are processed successfully or
        the processor stops on persistent failures. NO events are skipped.
        
        Args:
            event: Event to process
        """
        block_number = event.payload.get('block_number')
        
        logger.info(
            "Processing header event",
            event_id=str(event.id),
            event_type=event.event_type,
            block_number=block_number
        )
        
        # Track processing attempt
        self.stats.total_processed += 1
        if block_number is not None:
            self.stats.current_block = block_number
        
        try:
            # Process with circuit breaker and retry policy
            async def process_with_retry():
                # Create a wrapper function that can be properly awaited
                async def call_handler():
                    if asyncio.iscoroutinefunction(self.handler):
                        return await self.handler(event)
                    else:
                        return self.handler(event)
                
                return await retry_with_policy(
                    call_handler,
                    self.retry_policy,
                    on_retry=self._on_retry_callback
                )
            
            result = await self.circuit_breaker.call(
                process_with_retry,
                fallback=lambda: self._handle_circuit_open(event)
            )
            
            # Mark success
            event.mark_completed()
            self.stats.successful_processed += 1
            
            logger.info(
                "Header event processed successfully",
                event_id=str(event.id),
                block_number=block_number,
                retry_count=0
            )
            
        except Exception as e:
            # Record failure
            event.mark_failed(str(e))
            self.stats.failed_processed += 1
            
            logger.error(
                "Header event failed after all retries - BLOCKING PROCESSING",
                event_id=str(event.id),
                block_number=block_number,
                error=str(e),
                max_retries=self.retry_policy.max_retries
            )
            
            # For blockchain headers, we CANNOT skip failed events
            # Must stop processing to prevent ordering violations
            raise ProcessingError(
                f"Failed to process header for block {block_number} after "
                f"{self.retry_policy.max_retries} retries: {str(e)}"
            ) from e
    
    async def _handle_circuit_open(self, event: QueuedEvent) -> None:
        """Handle circuit breaker open state.
        
        For blockchain headers, we cannot skip events so we must wait
        for the circuit breaker to recover.
        
        Args:
            event: Event waiting to be processed
        """
        block_number = event.payload.get('block_number')
        
        logger.warning(
            "Circuit breaker open - blocking until recovery",
            event_id=str(event.id),
            block_number=block_number
        )
        
        self.stats.circuit_breaker_trips += 1
        
        # For blockchain headers, we cannot skip - must raise error
        # This will cause the processor to stop and require manual intervention
        raise ProcessingError(
            f"Circuit breaker open for block {block_number} - cannot skip header processing"
        )
    
    def _on_retry_callback(self, context: RetryContext) -> None:
        """Callback for retry attempts.
        
        Args:
            context: Retry context information
        """
        self.stats.total_retries += 1
        
        logger.warning(
            "Retrying header processing",
            attempt=context.attempt,
            total_attempts=context.total_attempts,
            delay=context.delays[-1] if context.delays else 0,
            error=str(context.last_exception) if context.last_exception else None
        )
    
    def get_stats(self) -> Dict[str, Any]:
        """Get processor statistics.
        
        Returns:
            Dictionary of processor statistics
        """
        success_rate = (
            self.stats.successful_processed / self.stats.total_processed
            if self.stats.total_processed > 0 else 0.0
        )
        
        return {
            "total_processed": self.stats.total_processed,
            "successful_processed": self.stats.successful_processed,
            "failed_processed": self.stats.failed_processed,
            "success_rate": success_rate,
            "current_block": self.stats.current_block,
            "total_retries": self.stats.total_retries,
            "circuit_breaker_trips": self.stats.circuit_breaker_trips,
            "is_processing": self._processing,
            "circuit_breaker_state": self.circuit_breaker.state.value
        }
    
    def is_processing(self) -> bool:
        """Check if processor is currently running.
        
        Returns:
            True if processing events
        """
        return self._processing