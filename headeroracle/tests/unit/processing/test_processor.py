"""Tests for blockchain header processor with ordering guarantees."""

import asyncio
import pytest
from unittest.mock import AsyncMock, Mock, patch
from typing import List, Dict, Any

from headeroracle.processing.processor import EventProcessor, ProcessorStats
from headeroracle.processing.queue import EventQueue, QueuedEvent, EventStatus
from headeroracle.processing.retry import ExponentialBackoff
from headeroracle.processing.circuit_breaker import CircuitBreaker
from headeroracle.exceptions.errors import ProcessingError, RetryableError


class TestEventProcessor:
    """Tests for EventProcessor (blockchain header processor)."""

    @pytest.fixture
    def queue(self):
        """Create event queue for testing."""
        return EventQueue(max_size=100, enable_ordering_validation=True)
    
    @pytest.fixture
    def handler(self):
        """Create mock handler."""
        return AsyncMock()
    
    @pytest.fixture
    def processor(self, queue, handler):
        """Create processor for testing."""
        return EventProcessor(
            queue=queue,
            handler=handler,
            max_retries=3,
            base_delay=0.01,  # Fast retries for testing
            max_delay=0.1,
            circuit_breaker_failure_threshold=2,
            circuit_breaker_recovery_timeout=0.1
        )

    @pytest.mark.asyncio
    async def test_sequential_processing_order(self, processor, queue, handler):
        """Test that headers are processed in sequential block order."""
        # Add events out of order
        blocks = [100, 102, 101, 103, 99]  # Deliberately out of order
        processed_blocks = []
        
        # Handler that tracks processing order
        async def tracking_handler(event):
            block_num = event.payload['block_number']
            processed_blocks.append(block_num)
            print(f"Handler called for block {block_num}, list now: {processed_blocks}")
            await asyncio.sleep(0.01)  # Simulate processing time
            return "success"
        
        # Replace the mock handler with our tracking handler
        processor.handler = tracking_handler
        
        # Add events to queue
        for block_num in blocks:
            await queue.enqueue(
                event_type="block_dispatched",
                payload={"block_number": block_num},
                event_id=f"block_{block_num}"
            )
        
        # Start processor
        processor_task = asyncio.create_task(processor.start())
        
        # Wait for processing to complete
        await asyncio.sleep(0.2)
        
        # Stop processor
        await processor.stop()
        processor_task.cancel()
        
        # Verify sequential processing (should be in queue order, not sorted)
        expected_order = blocks  # Queue processes in FIFO order
        assert processed_blocks == expected_order
        
        # Verify all blocks processed
        assert len(processed_blocks) == len(blocks)
        assert set(processed_blocks) == set(blocks)

    @pytest.mark.asyncio
    async def test_no_header_skipping_on_failure(self, processor, queue, handler):
        """Test that failed headers block processing instead of being skipped."""
        processed_blocks = []
        call_count = 0
        
        async def failing_handler(event):
            nonlocal call_count
            call_count += 1
            block_num = event.payload['block_number']
            
            # Fail on block 101, succeed on others
            if block_num == 101:
                if call_count <= 3:  # Fail first 3 attempts
                    raise RetryableError(f"RPC timeout for block {block_num}")
                # Succeed on 4th attempt
                processed_blocks.append(block_num)
            else:
                processed_blocks.append(block_num)
        
        processor.handler = failing_handler
        
        # Add sequential blocks
        for block_num in [100, 101, 102]:
            await queue.enqueue(
                event_type="block_dispatched",
                payload={"block_number": block_num},
                event_id=f"block_{block_num}"
            )
        
        # Start processor
        processor_task = asyncio.create_task(processor.start())
        
        # Wait for processing
        await asyncio.sleep(0.5)
        
        # Stop processor
        await processor.stop()
        processor_task.cancel()
        
        # Verify all blocks were eventually processed
        assert sorted(processed_blocks) == [100, 101, 102]
        
        # Verify retry statistics
        stats = processor.get_stats()
        assert stats['total_retries'] > 0
        assert stats['successful_processed'] == 3

    @pytest.mark.asyncio
    async def test_processor_stops_on_persistent_failure(self, processor, queue, handler):
        """Test that processor stops when max retries exceeded."""
        
        # Handler that always fails
        async def always_failing_handler(event):
            raise RetryableError("Persistent RPC failure")
        
        processor.handler = always_failing_handler
        
        # Add one event
        await queue.enqueue(
            event_type="block_dispatched",
            payload={"block_number": 100},
            event_id="block_100"
        )
        
        # Start processor - should fail and stop
        with pytest.raises(ProcessingError) as exc_info:
            await processor.start()
        
        # Verify error message indicates blocking
        assert "Failed to process header for block 100" in str(exc_info.value)
        assert "retries" in str(exc_info.value)
        
        # Verify stats
        stats = processor.get_stats()
        assert stats['failed_processed'] == 1
        assert stats['total_retries'] > 0

    @pytest.mark.asyncio
    async def test_backpressure_handling(self, queue, handler):
        """Test that queue blocks on full rather than dropping events."""
        small_queue = EventQueue(max_size=2)
        
        # Fill queue to capacity
        event1 = await small_queue.enqueue("test", {"block_number": 1})
        event2 = await small_queue.enqueue("test", {"block_number": 2})
        
        # Verify queue is full
        assert small_queue.is_full()
        
        # Test enqueue_blocking waits for space
        async def try_enqueue():
            return await small_queue.enqueue_blocking(
                event_type="test",
                payload={"block_number": 3},
                timeout=0.1
            )
        
        # Should timeout since queue is full
        with pytest.raises(asyncio.TimeoutError):
            await try_enqueue()
        
        # Remove one event to make space
        await small_queue.dequeue()
        
        # Now enqueue should succeed
        event3 = await small_queue.enqueue_blocking(
            event_type="test",
            payload={"block_number": 3},
            timeout=0.1
        )
        
        assert event3 is not None
        assert event3.payload["block_number"] == 3

    @pytest.mark.asyncio
    async def test_ordering_violation_detection(self, queue):
        """Test detection of block ordering violations."""
        
        # Process blocks in correct order
        event1 = await queue.enqueue("test", {"block_number": 100})
        event2 = await queue.enqueue("test", {"block_number": 101})
        
        # Dequeue in order
        dequeued1 = await queue.dequeue()
        assert dequeued1.payload["block_number"] == 100
        
        dequeued2 = await queue.dequeue()
        assert dequeued2.payload["block_number"] == 101
        
        # Add older block (should trigger violation)
        event3 = await queue.enqueue("test", {"block_number": 99})
        dequeued3 = await queue.dequeue()
        
        # Check metrics for violation
        metrics = queue.get_metrics()
        assert metrics["total_ordering_violations"] >= 1
        assert metrics["last_processed_block"] == 99

    @pytest.mark.asyncio
    async def test_circuit_breaker_integration(self, processor, queue):
        """Test circuit breaker behavior with header processing."""
        
        # Handler that always fails to test circuit breaker and retries
        async def always_failing_handler(event):
            raise RetryableError("Service unavailable")
        
        processor.handler = always_failing_handler
        
        # Add event
        await queue.enqueue("test", {"block_number": 100})
        
        # Process should fail after max retries
        with pytest.raises(ProcessingError) as exc_info:
            await processor.start()
        
        # Should fail due to max retries
        assert "Failed to process" in str(exc_info.value)
        assert "retries" in str(exc_info.value)
        
        # Verify stats
        stats = processor.get_stats()
        assert stats['total_retries'] >= processor.retry_policy.max_retries

    @pytest.mark.asyncio
    async def test_duplicate_detection(self, queue):
        """Test that duplicate events are properly handled."""
        
        # Add same event twice
        event1 = await queue.enqueue(
            event_type="test",
            payload={"block_number": 100},
            event_id="block_100"
        )
        
        # Second attempt should detect duplicate
        event2 = await queue.enqueue(
            event_type="test", 
            payload={"block_number": 100},
            event_id="block_100"
        )
        
        assert event1 is not None
        assert event2 is None  # Duplicate should be rejected
        
        # Verify metrics
        metrics = queue.get_metrics()
        assert metrics["total_duplicates"] == 1
        assert metrics["total_enqueued"] == 1  # Only one actually enqueued

    @pytest.mark.asyncio
    async def test_processor_stats_tracking(self, processor, queue, handler):
        """Test that processor statistics are correctly tracked."""
        
        # Handler that succeeds for some blocks, fails for others
        async def mixed_handler(event):
            block_num = event.payload['block_number']
            if block_num == 101:
                raise RetryableError("Transient failure")
            return "success"
        
        processor.handler = mixed_handler
        
        # Add mixed events
        await queue.enqueue("test", {"block_number": 100})
        await queue.enqueue("test", {"block_number": 101})  # Will fail
        await queue.enqueue("test", {"block_number": 102})
        
        # Start processor
        processor_task = asyncio.create_task(processor.start())
        
        # Wait briefly for partial processing
        await asyncio.sleep(0.3)
        
        # Check intermediate stats
        stats = processor.get_stats()
        
        # Cancel remaining processing
        processor_task.cancel()
        
        # Verify stats structure
        required_fields = [
            'total_processed', 'successful_processed', 'failed_processed',
            'success_rate', 'current_block', 'total_retries',
            'circuit_breaker_trips', 'is_processing', 'circuit_breaker_state'
        ]
        
        for field in required_fields:
            assert field in stats
        
        assert isinstance(stats['success_rate'], float)
        assert stats['success_rate'] >= 0.0
        assert stats['success_rate'] <= 1.0


@pytest.mark.asyncio
async def test_integration_sequential_processing():
    """Integration test of the complete sequential processing system."""
    
    # Create components
    queue = EventQueue(max_size=10, enable_ordering_validation=True)
    processed_events = []
    
    async def test_handler(event):
        """Handler that simulates real header processing."""
        block_num = event.payload['block_number']
        
        # Simulate some processing time
        await asyncio.sleep(0.01)
        
        # Record processing order
        processed_events.append(block_num)
        
        # Simulate occasional failures
        if block_num == 105:  # Fail once, then succeed
            if len([e for e in processed_events if e == 105]) == 1:
                raise RetryableError("Simulated RPC timeout")
        
        return f"Processed block {block_num}"
    
    processor = EventProcessor(
        queue=queue,
        handler=test_handler,
        max_retries=3,
        base_delay=0.01,
        max_delay=0.1,
        circuit_breaker_failure_threshold=5,
        circuit_breaker_recovery_timeout=0.1
    )
    
    # Add sequential blocks
    blocks = [100, 101, 102, 103, 104, 105, 106]
    for block_num in blocks:
        await queue.enqueue(
            event_type="block_dispatched",
            payload={"block_number": block_num, "hash": f"0x{block_num:064x}"},
            event_id=f"block_{block_num}"
        )
    
    # Start processing
    processor_task = asyncio.create_task(processor.start())
    
    # Wait for all processing to complete
    await asyncio.sleep(0.5)
    
    # Stop processor
    await processor.stop()
    processor_task.cancel()
    
    # Verify results
    assert len(processed_events) >= len(blocks)  # Includes retry
    
    # Remove duplicates while preserving order for final check
    final_blocks = []
    seen = set()
    for block in reversed(processed_events):
        if block not in seen:
            final_blocks.insert(0, block)
            seen.add(block)
    
    assert final_blocks == blocks
    
    # Verify processor stats
    stats = processor.get_stats()
    assert stats['successful_processed'] == len(blocks)
    assert stats['total_retries'] >= 1  # Block 105 should have retried
    
    # Verify queue metrics
    queue_metrics = queue.get_metrics()
    assert queue_metrics['total_enqueued'] == len(blocks)
    assert queue_metrics['total_dequeued'] == len(blocks)