"""Event queue abstraction for processing blockchain events."""

import asyncio
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional
from uuid import UUID, uuid4

from ..exceptions.errors import QueueFullError
from ..core.logging import get_logger

logger = get_logger(__name__)


class EventStatus(Enum):
    """Event processing status."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class QueuedEvent:
    """Represents an event in the queue."""
    id: UUID = field(default_factory=uuid4)
    event_type: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)
    status: EventStatus = EventStatus.PENDING
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    processing_started_at: Optional[datetime] = None
    processing_completed_at: Optional[datetime] = None
    retry_count: int = 0
    max_retries: int = 3
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def mark_processing(self) -> None:
        """Mark event as being processed."""
        self.status = EventStatus.PROCESSING
        self.processing_started_at = datetime.now(timezone.utc)
    
    def mark_completed(self) -> None:
        """Mark event as completed."""
        self.status = EventStatus.COMPLETED
        self.processing_completed_at = datetime.now(timezone.utc)
    
    def mark_failed(self, error_message: str) -> None:
        """Mark event as failed."""
        self.status = EventStatus.FAILED
        self.error_message = error_message
        self.processing_completed_at = datetime.now(timezone.utc)


class EventQueue:
    """Simple FIFO async event queue with deduplication."""
    
    def __init__(
        self,
        max_size: int = 10000,
        enable_deduplication: bool = True,
        deduplication_window: int = 300,  # 5 minutes
        enable_ordering_validation: bool = True
    ):
        """Initialize event queue.
        
        Args:
            max_size: Maximum queue size
            enable_deduplication: Enable event deduplication
            deduplication_window: Time window for deduplication in seconds
            enable_ordering_validation: Enable block number ordering validation
        """
        self.max_size = max_size
        self.enable_deduplication = enable_deduplication
        self.deduplication_window = deduplication_window
        self._enable_ordering_validation = enable_ordering_validation
        
        # Single FIFO queue
        self._queue = asyncio.Queue(maxsize=max_size)
        
        # Track event IDs for deduplication
        self._seen_events: Dict[str, float] = {}
        
        # Queue metrics
        self._total_enqueued = 0
        self._total_dequeued = 0
        self._total_duplicates = 0
        self._total_ordering_violations = 0
        
        # Block ordering validation
        self._last_processed_block: Optional[int] = None
        
        # Lock for thread-safe operations
        self._lock = asyncio.Lock()
    
    async def enqueue(
        self,
        event_type: str,
        payload: Dict[str, Any],
        event_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Optional[QueuedEvent]:
        """Add event to queue.
        
        Args:
            event_type: Type of event
            payload: Event payload
            event_id: Optional event ID for deduplication
            metadata: Optional event metadata
            
        Returns:
            Queued event or None if duplicate
            
        Raises:
            QueueFullError: If queue is full
        """
        async with self._lock:
            # Check deduplication
            if self.enable_deduplication and event_id:
                if await self._is_duplicate(event_id):
                    self._total_duplicates += 1
                    logger.debug(
                        "Duplicate event skipped",
                        event_id=event_id,
                        event_type=event_type
                    )
                    return None
                
                # Track event for deduplication
                self._seen_events[event_id] = time.time()
            
            # Create queued event
            event = QueuedEvent(
                event_type=event_type,
                payload=payload,
                metadata=metadata or {}
            )
            
            # Add to queue
            try:
                self._queue.put_nowait(event)
            except asyncio.QueueFull:
                raise QueueFullError("Queue is full")
            
            self._total_enqueued += 1
            
            logger.debug(
                "Event enqueued",
                event_id=str(event.id),
                event_type=event_type,
                queue_size=self._queue.qsize()
            )
            
            return event
    
    async def dequeue(self, timeout: Optional[float] = None) -> Optional[QueuedEvent]:
        """Get next event from queue (FIFO order).
        
        Args:
            timeout: Optional timeout in seconds
            
        Returns:
            Next event or None if timeout
        """
        try:
            if timeout is not None:
                event = await asyncio.wait_for(
                    self._queue.get(),
                    timeout=timeout
                )
            else:
                event = await self._queue.get()
            
            self._total_dequeued += 1
            event.mark_processing()
            
            # Validate block ordering for blockchain events
            if self._enable_ordering_validation and 'block_number' in event.payload:
                block_number = event.payload.get('block_number')
                if block_number is not None:
                    if (self._last_processed_block is not None and 
                        block_number <= self._last_processed_block):
                        self._total_ordering_violations += 1
                        logger.error(
                            "Block ordering violation detected",
                            event_id=str(event.id),
                            block_number=block_number,
                            last_processed=self._last_processed_block
                        )
                    self._last_processed_block = block_number
            
            logger.debug(
                "Event dequeued",
                event_id=str(event.id),
                event_type=event.event_type,
                block_number=event.payload.get('block_number')
            )
            
            return event
            
        except asyncio.TimeoutError:
            return None
    
    async def enqueue_blocking(
        self,
        event_type: str,
        payload: Dict[str, Any],
        event_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None
    ) -> QueuedEvent:
        """Add event to queue with backpressure handling.
        
        This method blocks if queue is full rather than dropping events,
        ensuring no data loss for critical blockchain events.
        
        Args:
            event_type: Type of event
            payload: Event payload
            event_id: Optional event ID for deduplication
            metadata: Optional event metadata
            timeout: Optional timeout for backpressure
            
        Returns:
            Queued event
            
        Raises:
            asyncio.TimeoutError: If timeout exceeded while waiting for space
        """
        async with self._lock:
            # Check deduplication
            if self.enable_deduplication and event_id:
                if await self._is_duplicate(event_id):
                    self._total_duplicates += 1
                    logger.debug(
                        "Duplicate event skipped",
                        event_id=event_id,
                        event_type=event_type
                    )
                    # Return existing event if duplicate
                    return QueuedEvent(
                        event_type=event_type,
                        payload=payload,
                        metadata=metadata or {},
                        status=EventStatus.COMPLETED
                    )
                
                # Track event for deduplication
                self._seen_events[event_id] = time.time()
            
            # Create queued event
            event = QueuedEvent(
                event_type=event_type,
                payload=payload,
                metadata=metadata or {}
            )
            
            # Add to queue with backpressure handling
            if timeout is not None:
                await asyncio.wait_for(
                    self._queue.put(event),
                    timeout=timeout
                )
            else:
                await self._queue.put(event)  # Block until space available
            
            self._total_enqueued += 1
            
            logger.debug(
                "Event enqueued (blocking)",
                event_id=str(event.id),
                event_type=event_type,
                queue_size=self._queue.qsize()
            )
            
            return event
    
    async def _is_duplicate(self, event_id: str) -> bool:
        """Check if event is a duplicate.
        
        Args:
            event_id: Event ID to check
            
        Returns:
            True if duplicate
        """
        if event_id not in self._seen_events:
            return False
        
        # Check if event is within deduplication window
        timestamp = self._seen_events.get(event_id)
        if timestamp:
            age = time.time() - timestamp
            if age > self.deduplication_window:
                # Remove old event from tracking
                del self._seen_events[event_id]
                return False
        
        return True
    
    async def cleanup_old_events(self) -> int:
        """Clean up old events from deduplication tracking.
        
        Returns:
            Number of events cleaned up
        """
        async with self._lock:
            current_time = time.time()
            old_events = [
                event_id
                for event_id, timestamp in self._seen_events.items()
                if current_time - timestamp > self.deduplication_window
            ]
            
            for event_id in old_events:
                del self._seen_events[event_id]
            
            logger.debug(
                "Cleaned up old events",
                count=len(old_events)
            )
            
            return len(old_events)
    
    def size(self) -> int:
        """Get queue size.
        
        Returns:
            Number of events in queue
        """
        return self._queue.qsize()
    
    def is_empty(self) -> bool:
        """Check if queue is empty.
        
        Returns:
            True if queue is empty
        """
        return self._queue.empty()
    
    def is_full(self) -> bool:
        """Check if queue is full.
        
        Returns:
            True if queue is full
        """
        return self._queue.full()
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get queue metrics.
        
        Returns:
            Queue metrics
        """
        return {
            "total_enqueued": self._total_enqueued,
            "total_dequeued": self._total_dequeued,
            "total_duplicates": self._total_duplicates,
            "total_ordering_violations": self._total_ordering_violations,
            "current_size": self.size(),
            "max_size": self.max_size,
            "last_processed_block": self._last_processed_block,
            "deduplication_cache_size": len(self._seen_events)
        }
    
    async def clear(self) -> None:
        """Clear all queues."""
        async with self._lock:
            while not self._queue.empty():
                try:
                    self._queue.get_nowait()
                except asyncio.QueueEmpty:
                    break
            
            self._seen_events.clear()
            
            logger.info("Queue cleared")