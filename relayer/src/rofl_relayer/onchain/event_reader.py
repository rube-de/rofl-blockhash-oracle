"""
Event reader functionality for PingReceiver contract.

This module provides methods for reading and processing blockchain events
from the PingReceiver contract.
"""

import asyncio
from typing import List, Optional, Union, Dict, Any
import structlog
from eth_utils import to_checksum_address
from eth_typing import ChecksumAddress

from .models import ProcessedPing, PingReceivedEvent, RPCError
from .decorators import async_retry

# Setup logger
logger = structlog.get_logger(__name__)


@async_retry()
async def get_processed_pings_for_reader(
    reader,
    from_block: int,
    to_block: Optional[int] = None,
    sender_filter: Optional[Union[str, ChecksumAddress]] = None
) -> List[ProcessedPing]:
    """
    Get all processed ping events within a block range.
    
    This is a helper function that can be called by PingReceiverReader
    to avoid circular imports.
    
    Args:
        reader: PingReceiverReader instance
        from_block: Starting block number
        to_block: Ending block number (None for latest)
        sender_filter: Optional sender address to filter by
        
    Returns:
        List of ProcessedPing objects
        
    Raises:
        RPCError: If RPC call fails after retries
    """
    if to_block is None:
        to_block = await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: reader.web3.eth.get_block("latest")["number"]
        )
    
    logger.debug(
        "Fetching processed pings",
        from_block=from_block,
        to_block=to_block,
        sender_filter=sender_filter
    )
    
    try:
        # Build event filter arguments
        filter_args = {
            "fromBlock": from_block,
            "toBlock": to_block,
        }
        
        if sender_filter:
            filter_args["argument_filters"] = {
                "sender": to_checksum_address(sender_filter)
            }
        
        # Query PingProcessed events (assuming this event exists)
        event_filter = reader.contract.events.PingProcessed.create_filter(**filter_args)
        events = await asyncio.get_event_loop().run_in_executor(
            None,
            event_filter.get_all_entries
        )
        
        processed_pings = []
        for event in events:
            # Get block timestamp
            block = await asyncio.get_event_loop().run_in_executor(
                None,
                reader.web3.eth.get_block,
                event["blockNumber"]
            )
            
            processed_ping = ProcessedPing(
                sender=to_checksum_address(event["args"]["sender"]),
                block_number=event["args"]["blockNumber"],
                timestamp=block["timestamp"],
                tx_hash=event["transactionHash"].hex()
            )
            processed_pings.append(processed_ping)
        
        logger.info(
            "Fetched processed pings",
            count=len(processed_pings),
            from_block=from_block,
            to_block=to_block
        )
        
        return processed_pings
        
    except Exception as e:
        logger.error(
            "Error fetching processed pings",
            from_block=from_block,
            to_block=to_block,
            error=str(e)
        )
        raise RPCError(f"Failed to get processed pings: {e}")


class EventReader:
    """
    Event reader extension for PingReceiverReader.
    
    This class provides event-specific methods that can be mixed into
    PingReceiverReader.
    """
    
    @async_retry()
    async def get_processed_pings(
        self,
        from_block: int,
        to_block: Optional[int] = None,
        sender_filter: Optional[Union[str, ChecksumAddress]] = None
    ) -> List[ProcessedPing]:
        """
        Get all processed ping events within a block range.
        
        Args:
            from_block: Starting block number
            to_block: Ending block number (None for latest)
            sender_filter: Optional sender address to filter by
            
        Returns:
            List of ProcessedPing objects
            
        Raises:
            RPCError: If RPC call fails after retries
        """
        return await get_processed_pings_for_reader(
            self,
            from_block,
            to_block,
            sender_filter
        )
    
    @async_retry()
    async def get_ping_received_events(
        self,
        from_block: int,
        to_block: Optional[int] = None,
        sender_filter: Optional[Union[str, ChecksumAddress]] = None,
        batch_size: Optional[int] = None
    ) -> List[PingReceivedEvent]:
        """
        Get PingReceived events within a block range with efficient batching.
        
        Args:
            from_block: Starting block number
            to_block: Ending block number (None for latest)
            sender_filter: Optional sender address to filter by
            batch_size: Batch size for queries (None for default)
            
        Returns:
            List of PingReceivedEvent objects
            
        Raises:
            RPCError: If RPC call fails after retries
        """
        if to_block is None:
            to_block = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.web3.eth.get_block("latest")["number"]
            )
        
        if batch_size is None:
            batch_size = self.max_batch_size
        
        logger.debug(
            "Fetching PingReceived events",
            from_block=from_block,
            to_block=to_block,
            sender_filter=sender_filter,
            batch_size=batch_size
        )
        
        all_events = []
        
        try:
            # Process in batches to avoid timeouts on large ranges
            current_block = from_block
            while current_block <= to_block:
                batch_end = min(current_block + batch_size - 1, to_block)
                
                logger.debug(
                    "Fetching event batch",
                    current_block=current_block,
                    batch_end=batch_end
                )
                
                # Build event filter arguments
                filter_args = {
                    "fromBlock": current_block,
                    "toBlock": batch_end,
                }
                
                if sender_filter:
                    filter_args["argument_filters"] = {
                        "sender": to_checksum_address(sender_filter)
                    }
                
                # Query PingReceived events
                event_filter = self.contract.events.PingReceived.create_filter(**filter_args)
                batch_events = await asyncio.get_event_loop().run_in_executor(
                    None,
                    event_filter.get_all_entries
                )
                
                # Convert to PingReceivedEvent objects
                for event in batch_events:
                    ping_event = PingReceivedEvent(
                        sender=to_checksum_address(event["args"]["sender"]),
                        block_number=event["blockNumber"],
                        tx_hash=event["transactionHash"].hex(),
                        log_index=event["logIndex"],
                        data=event.get("data")
                    )
                    all_events.append(ping_event)
                
                current_block = batch_end + 1
                
                # Small delay between batches to be nice to the RPC
                if current_block <= to_block:
                    await asyncio.sleep(0.1)
            
            logger.info(
                "Fetched PingReceived events",
                count=len(all_events),
                from_block=from_block,
                to_block=to_block
            )
            
            return all_events
            
        except Exception as e:
            logger.error(
                "Error fetching PingReceived events",
                from_block=from_block,
                to_block=to_block,
                error=str(e)
            )
            raise RPCError(f"Failed to get PingReceived events: {e}")