"""
Core contract reader functionality for PingReceiver.

This module provides the main PingReceiverReader class with basic
contract interaction methods.
"""

import asyncio
from typing import Any, List, Optional, Dict, Union, Tuple
import structlog
from web3 import Web3
from web3.contract import Contract
from web3.exceptions import ContractLogicError
from eth_utils import to_checksum_address
from eth_typing import ChecksumAddress

from .models import RPCError
from .decorators import async_retry

# Setup logger
logger = structlog.get_logger(__name__)


class PingReceiverReader:
    """
    Reader for PingReceiver contract state and events.
    
    This class provides methods to query the PingReceiver contract for processed
    ping information, event logs, and other state data with built-in retry logic
    and efficient batch operations.
    """
    
    def __init__(
        self,
        web3: Web3,
        contract_address: Union[str, ChecksumAddress],
        contract_abi: List[Dict[str, Any]],
        max_batch_size: int = 100,
        default_from_block: int = 0
    ):
        """
        Initialize the PingReceiver reader.
        
        Args:
            web3: Web3 instance for blockchain interaction
            contract_address: Address of the PingReceiver contract
            contract_abi: ABI of the PingReceiver contract
            max_batch_size: Maximum batch size for event queries
            default_from_block: Default starting block for queries
        """
        self.web3 = web3
        self.contract_address = to_checksum_address(contract_address)
        self.max_batch_size = max_batch_size
        self.default_from_block = default_from_block
        
        try:
            self.contract: Contract = self.web3.eth.contract(
                address=self.contract_address,
                abi=contract_abi
            )
            logger.info(
                "PingReceiver contract initialized",
                address=self.contract_address,
                max_batch_size=max_batch_size
            )
        except Exception as e:
            logger.error(
                "Failed to initialize PingReceiver contract",
                address=contract_address,
                error=str(e)
            )
            raise RPCError(f"Failed to initialize contract: {e}")
    
    @async_retry()
    async def is_ping_processed(
        self,
        sender: Union[str, ChecksumAddress],
        block_number: int
    ) -> bool:
        """
        Check if a ping from a specific sender at a specific block has been processed.
        
        Args:
            sender: Address of the ping sender
            block_number: Block number of the ping
            
        Returns:
            True if the ping has been processed, False otherwise
            
        Raises:
            RPCError: If RPC call fails after retries
        """
        sender_address = to_checksum_address(sender)
        
        try:
            logger.debug(
                "Checking if ping is processed",
                sender=sender_address,
                block_number=block_number
            )
            
            # Call the processedPings mapping: processedPings[sender][blockNumber] -> bool
            result = await asyncio.get_event_loop().run_in_executor(
                None,
                self.contract.functions.processedPings(sender_address, block_number).call
            )
            
            logger.debug(
                "Ping processed check result",
                sender=sender_address,
                block_number=block_number,
                is_processed=result
            )
            
            return bool(result)
            
        except ContractLogicError as e:
            logger.error(
                "Contract logic error checking processed ping",
                sender=sender_address,
                block_number=block_number,
                error=str(e)
            )
            raise RPCError(f"Contract logic error: {e}")
        except Exception as e:
            logger.error(
                "Error checking if ping is processed",
                sender=sender_address,
                block_number=block_number,
                error=str(e)
            )
            raise RPCError(f"Failed to check processed ping: {e}")
    
    @async_retry()
    async def get_latest_processed_block(self) -> int:
        """
        Get the latest block number that has been processed.
        
        This is useful for startup recovery to determine where to resume
        event monitoring.
        
        Returns:
            Latest processed block number, or 0 if none processed
            
        Raises:
            RPCError: If RPC call fails after retries
        """
        try:
            logger.debug("Fetching latest processed block")
            
            # If contract has a lastProcessedBlock state variable
            try:
                result = await asyncio.get_event_loop().run_in_executor(
                    None,
                    self.contract.functions.lastProcessedBlock().call
                )
                logger.debug("Latest processed block from contract", block=result)
                return int(result)
            except Exception:
                # Fallback: query recent PingProcessed events
                latest_block = await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: self.web3.eth.get_block("latest")["number"]
                )
                
                # Look back 1000 blocks for the latest processed event
                from_block = max(0, latest_block - 1000)
                
                # Import from event_reader to avoid circular dependency
                from .event_reader import get_processed_pings_for_reader
                processed_pings = await get_processed_pings_for_reader(
                    self,
                    from_block=from_block,
                    to_block=latest_block
                )
                
                if processed_pings:
                    latest = max(ping.block_number for ping in processed_pings)
                    logger.debug("Latest processed block from events", block=latest)
                    return latest
                
                logger.debug("No processed blocks found, returning 0")
                return 0
                
        except Exception as e:
            logger.error(
                "Error getting latest processed block",
                error=str(e)
            )
            raise RPCError(f"Failed to get latest processed block: {e}")
    
    @async_retry()
    async def batch_check_processed(
        self,
        ping_checks: List[Tuple[Union[str, ChecksumAddress], int]]
    ) -> Dict[Tuple[ChecksumAddress, int], bool]:
        """
        Batch check multiple (sender, block_number) tuples for processing status.
        
        Args:
            ping_checks: List of (sender, block_number) tuples to check
            
        Returns:
            Dictionary mapping (sender, block_number) to processing status
            
        Raises:
            RPCError: If RPC call fails after retries
        """
        logger.debug("Batch checking processed pings", count=len(ping_checks))
        
        results = {}
        
        try:
            # Create tasks for concurrent execution
            tasks = []
            for sender, block_number in ping_checks:
                task = self.is_ping_processed(sender, block_number)
                tasks.append((sender, block_number, task))
            
            # Execute all tasks concurrently
            for sender, block_number, task in tasks:
                try:
                    is_processed = await task
                    sender_checksum = to_checksum_address(sender)
                    results[(sender_checksum, block_number)] = is_processed
                except Exception as e:
                    logger.error(
                        "Error in batch check for ping",
                        sender=sender,
                        block_number=block_number,
                        error=str(e)
                    )
                    # Continue with other checks even if one fails
                    sender_checksum = to_checksum_address(sender)
                    results[(sender_checksum, block_number)] = False
            
            logger.info(
                "Batch processed check completed",
                total_checks=len(ping_checks),
                processed_count=sum(results.values())
            )
            
            return results
            
        except Exception as e:
            logger.error(
                "Error in batch check processed",
                error=str(e)
            )
            raise RPCError(f"Failed to batch check processed pings: {e}")
    
    async def get_contract_info(self) -> Dict[str, Any]:
        """
        Get basic contract information for diagnostics.
        
        Returns:
            Dictionary with contract information
        """
        try:
            latest_block = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.web3.eth.get_block("latest")["number"]
            )
            
            # Try to get contract-specific info
            contract_info = {
                "address": self.contract_address,
                "latest_block": latest_block,
                "web3_connected": self.web3.is_connected(),
            }
            
            # Try to get additional contract state if available
            try:
                latest_processed = await self.get_latest_processed_block()
                contract_info["latest_processed_block"] = latest_processed
            except Exception:
                contract_info["latest_processed_block"] = None
            
            logger.info("Contract info retrieved", **contract_info)
            return contract_info
            
        except Exception as e:
            logger.error("Error getting contract info", error=str(e))
            return {"error": str(e)}