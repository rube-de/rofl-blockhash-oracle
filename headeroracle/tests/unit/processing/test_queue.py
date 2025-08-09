"""Unit tests for event queue."""

import asyncio
import pytest
from datetime import datetime

from headeroracle.processing.queue import (
    EventQueue,
    QueuedEvent,
    EventStatus
)
from headeroracle.exceptions.errors import QueueFullError


@pytest.mark.asyncio
class TestEventQueue:
    """Test event queue functionality."""
    
    async def test_enqueue_dequeue(self):
        """Test basic enqueue and dequeue operations."""
        queue = EventQueue(max_size=100)
        
        # Enqueue event
        event = await queue.enqueue(
            event_type="test_event",
            payload={"data": "test"}
        )
        
        assert event is not None
        assert event.event_type == "test_event"
        assert event.status == EventStatus.PENDING
        
        # Dequeue event
        dequeued = await queue.dequeue(timeout=1.0)
        
        assert dequeued is not None
        assert dequeued.id == event.id
        assert dequeued.status == EventStatus.PROCESSING
    
    async def test_fifo_ordering(self):
        """Test that events are dequeued in FIFO order."""
        queue = EventQueue(max_size=100)
        
        # Enqueue events in order
        first = await queue.enqueue("first", {})
        second = await queue.enqueue("second", {})
        third = await queue.enqueue("third", {})
        fourth = await queue.enqueue("fourth", {})
        
        # Should dequeue in FIFO order
        assert (await queue.dequeue()).event_type == "first"
        assert (await queue.dequeue()).event_type == "second"
        assert (await queue.dequeue()).event_type == "third"
        assert (await queue.dequeue()).event_type == "fourth"
    
    async def test_deduplication(self):
        """Test event deduplication."""
        queue = EventQueue(
            max_size=100,
            enable_deduplication=True,
            deduplication_window=60
        )
        
        # First event should succeed
        event1 = await queue.enqueue(
            event_type="test",
            payload={},
            event_id="duplicate-123"
        )
        assert event1 is not None
        
        # Duplicate should be skipped
        event2 = await queue.enqueue(
            event_type="test",
            payload={},
            event_id="duplicate-123"
        )
        assert event2 is None
        
        # Check metrics
        metrics = queue.get_metrics()
        assert metrics["total_duplicates"] == 1
    
    async def test_queue_full(self):
        """Test queue full behavior."""
        queue = EventQueue(max_size=4)  # Small queue
        
        # Fill the queue
        for i in range(4):
            await queue.enqueue(f"event_{i}", {})
        
        # Next enqueue should raise QueueFullError
        with pytest.raises(QueueFullError):
            await queue.enqueue("overflow", {})
    
    
    async def test_metrics(self):
        """Test queue metrics collection."""
        queue = EventQueue(max_size=100)
        
        # Perform some operations
        await queue.enqueue("test1", {})
        await queue.enqueue("test2", {})
        await queue.dequeue()
        
        metrics = queue.get_metrics()
        
        assert metrics["total_enqueued"] == 2
        assert metrics["total_dequeued"] == 1
        assert metrics["current_size"] == 1
    
    async def test_cleanup_old_events(self):
        """Test cleanup of old deduplication entries."""
        queue = EventQueue(
            max_size=100,
            enable_deduplication=True,
            deduplication_window=1  # 1 second window
        )
        
        # Add event
        await queue.enqueue("test", {}, event_id="test-123")
        
        # Wait for window to expire
        await asyncio.sleep(1.1)
        
        # Cleanup
        cleaned = await queue.cleanup_old_events()
        assert cleaned == 1
        
        # Should be able to add same event ID again
        event = await queue.enqueue("test", {}, event_id="test-123")
        assert event is not None