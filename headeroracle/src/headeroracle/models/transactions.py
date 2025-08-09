"""Transaction data models."""

from dataclasses import dataclass


@dataclass
class Transaction:
    """Transaction data for submission."""

    to: str
    data: str
    value: int = 0
    gas: int | None = None
    gas_price: int | None = None
    nonce: int | None = None
    chain_id: int | None = None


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
