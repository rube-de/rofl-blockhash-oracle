"""Transaction data models."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class Transaction:
    """Transaction data for submission."""
    
    to: str
    data: str
    value: int = 0
    gas: Optional[int] = None
    gas_price: Optional[int] = None
    nonce: Optional[int] = None
    chain_id: Optional[int] = None


@dataclass
class TransactionReceipt:
    """Transaction receipt after submission."""
    
    transaction_hash: str
    block_number: int
    block_hash: str
    status: bool
    gas_used: int
    
    @property
    def successful(self) -> bool:
        """Check if transaction was successful."""
        return self.status