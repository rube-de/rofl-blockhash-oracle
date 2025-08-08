"""Event data models."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class BlockDispatchedEvent:
    """BlockDispatched event from Ethereum."""
    
    block_number: int
    block_hash: str
    transaction_hash: str
    log_index: int
    removed: bool = False
    
    @classmethod
    def from_log(cls, log: dict) -> "BlockDispatchedEvent":
        """Create from Web3 log entry."""
        # TODO: Implement in HO-ETH-002
        return cls(
            block_number=log.get("blockNumber", 0),
            block_hash=log.get("blockHash", ""),
            transaction_hash=log.get("transactionHash", ""),
            log_index=log.get("logIndex", 0),
            removed=log.get("removed", False)
        )