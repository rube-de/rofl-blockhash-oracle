"""Block data models."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class BlockHeader:
    """Ethereum block header data."""
    
    number: int
    hash: str
    parent_hash: str
    timestamp: int
    receipts_root: str
    transactions_root: str
    state_root: str
    
    @classmethod
    def from_web3(cls, block: dict) -> "BlockHeader":
        """Create from Web3 block data."""
        return cls(
            number=block["number"],
            hash=block["hash"].hex() if block["hash"] else "",
            parent_hash=block["parentHash"].hex(),
            timestamp=block["timestamp"],
            receipts_root=block["receiptsRoot"].hex(),
            transactions_root=block["transactionsRoot"].hex(),
            state_root=block["stateRoot"].hex()
        )


@dataclass
class BlockInfo:
    """Extended block information."""
    
    header: BlockHeader
    confirmations: int
    finalized: bool
    
    def is_ready_for_submission(self) -> bool:
        """Check if block is ready to submit to oracle."""
        return self.finalized and self.confirmations >= 12