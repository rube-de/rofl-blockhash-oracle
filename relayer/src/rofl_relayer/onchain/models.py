"""
Data models and exceptions for on-chain state reading.

This module contains Pydantic models and custom exceptions used across
the on-chain state reading functionality.
"""

from typing import Optional
from pydantic import BaseModel, Field
from eth_typing import ChecksumAddress, HexStr


class ProcessedPing(BaseModel):
    """Model for a processed ping event."""
    
    sender: ChecksumAddress = Field(..., description="Address of the ping sender")
    block_number: int = Field(..., description="Block number of the ping")
    timestamp: int = Field(..., description="Timestamp when processed")
    tx_hash: HexStr = Field(..., description="Transaction hash of the processing")


class PingReceivedEvent(BaseModel):
    """Model for a PingReceived event from the blockchain."""
    
    sender: ChecksumAddress = Field(..., description="Address of the ping sender")
    block_number: int = Field(..., description="Block number of the event")
    tx_hash: HexStr = Field(..., description="Transaction hash of the event")
    log_index: int = Field(..., description="Log index within the transaction")
    timestamp: Optional[int] = Field(None, description="Block timestamp")
    data: Optional[bytes] = Field(None, description="Additional event data")


class RPCError(Exception):
    """Custom exception for RPC-related errors."""
    pass