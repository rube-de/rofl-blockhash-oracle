"""
Data models for Web3 connection management.

This module contains Pydantic models and enums used for RPC endpoint
configuration and health monitoring.
"""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, validator


class HealthStatus(str, Enum):
    """Health status for RPC endpoints."""
    
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class RPCEndpoint(BaseModel):
    """RPC endpoint configuration with health metrics."""
    
    url: str  # Changed from HttpUrl to str for easier usage
    priority: int = Field(default=100, ge=0, le=1000)
    timeout: float = Field(default=30.0, gt=0, le=300)
    max_retries: int = Field(default=3, ge=0, le=10)
    health_status: HealthStatus = Field(default=HealthStatus.UNKNOWN)
    last_health_check: Optional[float] = Field(default=None)
    response_time_ms: Optional[float] = Field(default=None)
    consecutive_failures: int = Field(default=0, ge=0)
    total_requests: int = Field(default=0, ge=0)
    failed_requests: int = Field(default=0, ge=0)
    
    @validator("url")
    def validate_url_scheme(cls, v: str) -> str:
        """Validate that URL uses HTTP or HTTPS scheme."""
        if not v.startswith(('http://', 'https://')):
            raise ValueError(f"Invalid URL: {v}. Must start with http:// or https://")
        return v
    
    @property
    def success_rate(self) -> float:
        """Calculate success rate as percentage."""
        if self.total_requests == 0:
            return 100.0
        return (1 - self.failed_requests / self.total_requests) * 100.0
    
    def record_success(self, response_time_ms: float) -> None:
        """Record a successful request."""
        self.total_requests += 1
        self.response_time_ms = response_time_ms
        self.consecutive_failures = 0
        
        # Update health status based on response time
        if response_time_ms < 1000:
            self.health_status = HealthStatus.HEALTHY
        elif response_time_ms < 5000:
            self.health_status = HealthStatus.DEGRADED
        else:
            self.health_status = HealthStatus.UNHEALTHY
    
    def record_failure(self) -> None:
        """Record a failed request."""
        self.total_requests += 1
        self.failed_requests += 1
        self.consecutive_failures += 1
        
        # Update health status based on consecutive failures
        if self.consecutive_failures >= 5:
            self.health_status = HealthStatus.UNHEALTHY
        elif self.consecutive_failures >= 2:
            self.health_status = HealthStatus.DEGRADED
        else:
            self.health_status = HealthStatus.HEALTHY


class ChainConfig(BaseModel):
    """Chain-specific configuration."""
    
    chain_id: int
    name: str
    network_type: str = Field(..., pattern="^(mainnet|testnet|devnet)$")
    block_time: float = Field(default=12.0, gt=0)
    confirmation_blocks: int = Field(default=12, ge=1)
    gas_price_strategy: str = Field(default="medium")
    max_gas_price: int = Field(default=100_000_000_000, gt=0)  # 100 gwei
    is_layer2: bool = Field(default=False)
    native_token: str = Field(default="ETH")
    
    # Oasis Sapphire specific fields
    runtime_id: Optional[str] = Field(default=None)
    confidential: bool = Field(default=False)
    
    @validator("gas_price_strategy")
    def validate_gas_strategy(cls, v: str) -> str:
        """Validate gas price strategy."""
        valid_strategies = {"slow", "medium", "fast", "fastest"}
        if v not in valid_strategies:
            raise ValueError(f"Invalid gas strategy: {v}. Must be one of {valid_strategies}")
        return v