"""
On-chain state reader for PingReceiver contract.

This module provides backward compatibility for the refactored state reading functionality.
It re-exports all the necessary classes and functions from the new modular structure.
"""

from typing import Any, List, Dict, Union
from web3 import Web3
from eth_typing import ChecksumAddress

# Re-export models
from .models import ProcessedPing, PingReceivedEvent, RPCError

# Re-export decorators
from .decorators import async_retry

# Import the base reader and event reader
from .contract_reader import PingReceiverReader as _BasePingReceiverReader
from .event_reader import EventReader


# Create a combined PingReceiverReader class that includes both contract and event methods
class PingReceiverReader(_BasePingReceiverReader, EventReader):
    """
    Reader for PingReceiver contract state and events.
    
    This class combines the core contract reader functionality with event-specific
    methods to provide the complete PingReceiver reading interface.
    """
    pass


# Utility functions for working with the state reader

async def create_ping_receiver_reader(
    web3: Web3,
    contract_address: Union[str, ChecksumAddress],
    contract_abi: List[Dict[str, Any]],
    **kwargs
) -> PingReceiverReader:
    """
    Factory function to create and validate a PingReceiverReader instance.
    
    Args:
        web3: Web3 instance
        contract_address: Contract address
        contract_abi: Contract ABI
        **kwargs: Additional arguments for PingReceiverReader
        
    Returns:
        Initialized and validated PingReceiverReader instance
        
    Raises:
        RPCError: If initialization or validation fails
    """
    import structlog
    logger = structlog.get_logger(__name__)
    
    try:
        reader = PingReceiverReader(
            web3=web3,
            contract_address=contract_address,
            contract_abi=contract_abi,
            **kwargs
        )
        
        # Validate the reader by getting contract info
        info = await reader.get_contract_info()
        if "error" in info:
            raise RPCError(f"Reader validation failed: {info['error']}")
        
        logger.info("PingReceiverReader created and validated", **info)
        return reader
        
    except Exception as e:
        logger.error("Failed to create PingReceiverReader", error=str(e))
        raise RPCError(f"Failed to create reader: {e}")


def get_ping_receiver_abi() -> List[Dict[str, Any]]:
    """
    Get the minimal ABI for PingReceiver contract interactions.
    
    This should be replaced with the actual contract ABI loading logic.
    
    Returns:
        List containing the contract ABI
    """
    # Minimal ABI for the functions we need
    # This should be loaded from the actual contract artifacts
    return [
        {
            "inputs": [
                {"name": "sender", "type": "address"},
                {"name": "blockNumber", "type": "uint256"}
            ],
            "name": "processedPings",
            "outputs": [{"name": "", "type": "bool"}],
            "stateMutability": "view",
            "type": "function"
        },
        {
            "inputs": [],
            "name": "lastProcessedBlock",
            "outputs": [{"name": "", "type": "uint256"}],
            "stateMutability": "view",
            "type": "function"
        },
        {
            "anonymous": False,
            "inputs": [
                {"indexed": True, "name": "sender", "type": "address"},
                {"indexed": True, "name": "blockNumber", "type": "uint256"},
                {"indexed": False, "name": "data", "type": "bytes"}
            ],
            "name": "PingReceived",
            "type": "event"
        },
        {
            "anonymous": False,
            "inputs": [
                {"indexed": True, "name": "sender", "type": "address"},
                {"indexed": True, "name": "blockNumber", "type": "uint256"},
                {"indexed": False, "name": "timestamp", "type": "uint256"}
            ],
            "name": "PingProcessed",
            "type": "event"
        }
    ]


# Utility functions for working with the state reader

async def create_ping_receiver_reader(
    web3: Web3,
    contract_address: Union[str, ChecksumAddress],
    contract_abi: List[Dict[str, Any]],
    **kwargs
) -> PingReceiverReader:
    """
    Factory function to create and validate a PingReceiverReader instance.
    
    Args:
        web3: Web3 instance
        contract_address: Contract address
        contract_abi: Contract ABI
        **kwargs: Additional arguments for PingReceiverReader
        
    Returns:
        Initialized and validated PingReceiverReader instance
        
    Raises:
        RPCError: If initialization or validation fails
    """
    try:
        reader = PingReceiverReader(
            web3=web3,
            contract_address=contract_address,
            contract_abi=contract_abi,
            **kwargs
        )
        
        # Validate the reader by getting contract info
        info = await reader.get_contract_info()
        if "error" in info:
            raise RPCError(f"Reader validation failed: {info['error']}")
        
        logger.info("PingReceiverReader created and validated", **info)
        return reader
        
    except Exception as e:
        logger.error("Failed to create PingReceiverReader", error=str(e))
        raise RPCError(f"Failed to create reader: {e}")


def get_ping_receiver_abi() -> List[Dict[str, Any]]:
    """
    Get the minimal ABI for PingReceiver contract interactions.
    
    This should be replaced with the actual contract ABI loading logic.
    
    Returns:
        List containing the contract ABI
    """
    # Minimal ABI for the functions we need
    # This should be loaded from the actual contract artifacts
    return [
        {
            "inputs": [
                {"name": "sender", "type": "address"},
                {"name": "blockNumber", "type": "uint256"}
            ],
            "name": "processedPings",
            "outputs": [{"name": "", "type": "bool"}],
            "stateMutability": "view",
            "type": "function"
        },
        {
            "inputs": [],
            "name": "lastProcessedBlock",
            "outputs": [{"name": "", "type": "uint256"}],
            "stateMutability": "view",
            "type": "function"
        },
        {
            "anonymous": False,
            "inputs": [
                {"indexed": True, "name": "sender", "type": "address"},
                {"indexed": True, "name": "blockNumber", "type": "uint256"},
                {"indexed": False, "name": "data", "type": "bytes"}
            ],
            "name": "PingReceived",
            "type": "event"
        },
        {
            "anonymous": False,
            "inputs": [
                {"indexed": True, "name": "sender", "type": "address"},
                {"indexed": True, "name": "blockNumber", "type": "uint256"},
                {"indexed": False, "name": "timestamp", "type": "uint256"}
            ],
            "name": "PingProcessed",
            "type": "event"
        }
    ]