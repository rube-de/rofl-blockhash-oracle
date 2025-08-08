# Technical Design Document

**Project Name:** Ping ↦ PingReceived Demo  
**Revision Date:** 06 Aug 2025  
**Document Type:** Technical Design Document (TDD)

---

## 1. Executive Summary

This document outlines the technical design for a minimal cross-chain event verification system demonstrating ROFL-based header oracle functionality. The system enables verification of Ethereum events on Oasis Sapphire using TEE-powered oracles and Merkle-Patricia-Trie (MPT) proofs, leveraging the Hashi framework for standardized cross-chain verification.

### Key Design Decisions
- Integrate with Hashi framework for standardized oracle interfaces
- Use ROFL (Runtime Off-chain Logic) for TEE-based header submission
- Implement IAdapter interface for ecosystem compatibility
- Leverage HashiProver for battle-tested receipt verification

---

## 2. System Architecture

### 2.1 High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                           ETHEREUM L1                               │
├─────────────────────────────────────────────────────────────────────┤
│  ┌─────────────┐           ┌──────────────┐                        │
│  │ PingEmitter │◄──────────│ ReporterLite │                        │
│  └─────┬───────┘           └──────┬───────┘                        │
│        │                           │                                │
│  Ping Event                 BlockDispatched Event                   │
└────────┼───────────────────────────┼────────────────────────────────┘
         │                           │
         │                           ▼
         │              ┌────────────────────────┐
         │              │   Header Oracle (TEE)  │
         │              │     Python/Docker      │
         │              └────────────┬───────────┘
         │                           │ ROFL API
         │                           ▼
┌────────┼───────────────────────────────────────────────────────────┐
│        │                    SAPPHIRE L2                             │
├────────┼───────────────────────────────────────────────────────────┤
│        │         ┌──────────────────────┐     ┌──────────────┐     │
│        │         │ RoflAdapter          │     │    Hashi     │     │
│        │         │ (implements IAdapter)│◄────│  (Optional)  │     │
│        │         └──────────┬───────────┘     └──────────────┘     │
│        │                    │                                       │
│        │         ┌──────────▼──────────────────┐                   │
│        └────────►│    PingReceiver             │                   │
│                  │  (uses HashiProver)         │                   │
│                  └──────────┬──────────────────┘                   │
│                             │                                       │
│                    PingReceived Event                               │
└─────────────────────────────┼───────────────────────────────────────┘
                              ▲
                              │
                  ┌───────────┴──────────┐
                  │   Relayer (TEE)      │
                  │   Python/Docker      │
                  └──────────────────────┘
```

### 2.2 Data Flow

1. **Event Generation**: User calls `ping()` on Ethereum PingEmitter
2. **Header Request**: ReporterLite emits BlockDispatched event with target adapter
3. **Header Submission**: Header Oracle fetches block data and submits via ROFL API
4. **Storage**: RoflAdapter stores receiptsRoot internally (IAdapter pattern)
5. **Proof Generation**: Relayer builds receipt proof for Ping event
6. **Verification**: PingReceiver verifies proof using HashiProver
7. **Confirmation**: PingReceived event emitted on Sapphire

### 2.3 Component Responsibilities

| Component | Chain | Responsibility |
|-----------|-------|----------------|
| PingEmitter | Ethereum | Emit Ping events, trigger header requests |
| ReporterLite | Ethereum | Log header upload requests |
| RoflAdapter | Sapphire | Store block headers with ROFL authentication |
| PingReceiver | Sapphire | Verify proofs and emit confirmations |
| Header Oracle | Off-chain | Monitor requests, submit headers via ROFL |
| Relayer | Off-chain | Build proofs, submit to PingReceiver |

---

## 3. Smart Contract Interfaces

### 3.1 Ethereum Contracts

#### PingEmitter
- **Purpose**: Generate verifiable events on L1
- **Key Functions**:
  - `ping()`: Emits Ping event and requests header upload
- **Integration**: Direct call to ReporterLite with target adapter address
- **Events**: `Ping(uint256 indexed blockNumber, address indexed sender)`

#### ReporterLite
- **Purpose**: Coordinate header upload requests
- **Key Functions**:
  - `requestHeader(uint256 chainId, address adapter, uint256 blockNumber)`
- **Events**: `BlockDispatched(chainId, adapter, blockNumber, bytes32(0))`
- **Design Notes**: 
  - Simplified version, always emits empty header
  - Production version could implement Hashi's `IReporter` interface for full ecosystem compatibility
  - Current POC design prioritizes simplicity over Yaho integration

### 3.2 Sapphire Contracts

#### RoflAdapter (implements IAdapter)
- **Purpose**: TEE-authenticated header storage
- **Interfaces**: Implements Hashi's `IAdapter` interface
- **Key Functions**:
  - `storeBlockHeader(uint256 domain, uint256 blockNumber, bytes32 receiptsRoot)`
  - `getHash(uint256 domain, uint256 id)` - IAdapter compliance
- **Authentication**: Uses `Subcall.roflEnsureAuthorizedOrigin(roflAppId)`
- **Storage Pattern**: `mapping(domain => mapping(blockNumber => receiptsRoot))`
- **Note**: Simple implementation, no OpenZeppelin needed

#### PingReceiver
- **Purpose**: Verify and process cross-chain events
- **Dependencies**: HashiProver from Hashi framework
- **Key Functions**:
  - `verifyAndProcessPing(blockNumber, txIndex, logIndex, receipt, proof)`
- **Verification**: Uses HashiProver's `verifyForeignEvent()`
- **Security**: Basic replay protection via processed event tracking
- **Note**: POC version - no pausable/ownable needed

### 3.3 Hashi Framework Integration

#### IAdapter Interface
```solidity
interface IAdapter {
    event HashStored(uint256 indexed id, bytes32 indexed hash);
    function getHash(uint256 domain, uint256 id) external view returns (bytes32 hash);
}
```

#### Key Hashi Components Used
- **HashiProver**: Receipt and storage proof verification
- **SecureMerkleTrie**: MPT proof validation
- **RLPReader**: Receipt parsing
- **Hashi Aggregator** (optional): Multi-oracle consensus

---

## 4. Off-Chain Services Design

### 4.1 Header Oracle Service

**Technology Stack**: Python (latest), Docker, ROFL SDK

**Core Responsibilities**:
- Monitor Ethereum for BlockDispatched events
- Filter events for target adapter address
- Wait for block finality (12 confirmations)
- Fetch receiptsRoot from Ethereum RPC
- Submit to RoflAdapter via ROFL API

**Key Design Decisions**:
- Stateless operation with event-driven architecture
- Idempotent header submission (contract prevents duplicates)
- Future: Replace RPC with Helios light client

### 4.2 Relayer Service

**Technology Stack**: Python (latest), Docker, Web3.py (latest)

**Core Responsibilities**:
- Monitor Ethereum for Ping events
- Wait for header availability on Sapphire
- Build MPT proof for receipt inclusion
- Submit proof to PingReceiver

**Key Design Decisions**:
- Persistent state for processed events
- Crash-safe with idempotent operations
- Support for user self-relay in future

---

## 5. Security Architecture

### 5.1 Trust Model

```
┌─────────────────────────────────────────┐
│         Trust Assumptions               │
├─────────────────────────────────────────┤
│ 1. ROFL TEE integrity                  │
│ 2. Ethereum RPC reliability            │
│ 3. Hashi framework correctness         │
│ 4. Admin key security                  │
└─────────────────────────────────────────┘
```

### 5.2 Security Mechanisms

| Layer | Mechanism | Purpose |
|-------|-----------|---------|
| Contract | ROFL Authentication | Only authorized TEE can submit headers |
| Contract | Replay Protection | Prevent proof reuse |
| TEE | Remote Attestation | Verify enclave integrity |
| Network | TLS | Secure communication |

### 5.3 Access Control

- **RoflAdapter**: Only ROFL-authenticated app can write
- **PingReceiver**: Public verification (no admin functions for POC)
- **Header Oracle**: TEE-protected signing key
- **Relayer**: Basic gas management

---

## 6. Deployment Architecture

### 6.1 Infrastructure Components

```yaml
Services:
  header-oracle:
    runtime: Docker container
    environment: TEE-enabled
    scaling: Single instance
    persistence: None (stateless)
    
  relayer:
    runtime: Docker container
    environment: Standard
    scaling: Multiple instances allowed
    persistence: Processed events tracking
```

### 6.2 Configuration Management

**Environment Variables**:
- Network endpoints (Ethereum, Sapphire RPC)
- Contract addresses
- ROFL app ID
- Service credentials

**Deployment Sequence**:
1. Deploy Sapphire contracts (RoflAdapter, PingReceiver)
2. Deploy Ethereum contracts (ReporterLite, PingEmitter)
3. Configure and start Header Oracle
4. Configure and start Relayer

---

## 7. Performance Considerations

### 7.1 Gas Optimization Strategies

| Component | Strategy | Expected Saving |
|-----------|----------|-----------------|
| Storage | Single mapping slot per header | ~20% |
| Verification | Reuse HashiProver logic | ~15% |
| Events | Indexed parameters | ~10% |

### 7.2 Latency Targets

| Operation | Target | Maximum |
|-----------|--------|---------|
| L1 Event → Header Stored | 60s | 120s |
| Header Stored → Proof Verified | 30s | 60s |
| End-to-end | 90s | 180s |

### 7.3 Scalability Considerations

- **Batch Processing**: Future support for multiple events per proof
- **Parallel Verification**: Independent proof processing
- **Multi-Oracle**: Hashi aggregator for consensus

---

## 8. Testing Strategy

### 8.1 Test Categories

| Category | Scope | Tools |
|----------|-------|-------|
| Unit | Individual functions | Hardhat/Foundry |
| Integration | Contract interactions | Testnet deployment |
| E2E | Full flow | Docker compose |
| Security | Vulnerabilities | Slither, Mythril |

### 8.2 Key Test Scenarios

1. **Happy Path**: Ping → Header → Proof → Verification
2. **Replay Attack**: Duplicate proof rejection
3. **Invalid Proof**: Incorrect MPT proof handling
4. **Missing Header**: Graceful timeout
5. **TEE Failure**: Recovery and retry

---

## 9. Monitoring & Observability

### 9.1 Key Metrics

| Metric | Description | Alert Threshold |
|--------|-------------|-----------------|
| Block Lag | Ethereum block - Last processed | > 10 blocks |
| Proof Success Rate | Successful/Total verifications | < 95% |
| Gas Usage | Per operation consumption | > 120% of target |
| Service Uptime | Oracle/Relayer availability | < 99.9% |

### 9.2 Logging Strategy

- **Structured Logs**: JSON format for parsing
- **Log Levels**: INFO (normal), WARN (degraded), ERROR (failure)
- **Correlation IDs**: Track events across services

---

## 10. Migration & Upgrade Path

### 10.1 Immediate Next Steps

1. **Multi-Domain Support**: Already built into IAdapter interface
2. **Hashi Integration**: Ready for aggregator deployment
3. **Production Hardening**: Rate limiting, monitoring

### 10.2 Future Enhancements

| Phase | Enhancement | Complexity |
|-------|------------|------------|
| 1 | Helios light client integration | Medium |
| 2 | IReporter implementation for Yaho compatibility | Low |
| 3 | Multi-oracle consensus via Hashi | Medium |
| 4 | Batch proof processing | High |
| 5 | ZK proof alternative | Very High |

### 10.3 Backward Compatibility

- IAdapter interface ensures compatibility
- Versioned ROFL app IDs for upgrades
- Proxy patterns for contract upgrades (if needed)

---

## 11. Dependencies

### 11.1 External Dependencies

| Component | Version | Purpose |
|-----------|---------|---------|
| Solidity | 0.8.24 | Smart contracts |
| Hashi | Latest | Cross-chain verification |
| Oasis Sapphire | Latest | ROFL support |
| Python | Latest | Off-chain services |
| Web3.py | Latest | Blockchain interaction |

### 11.2 Infrastructure Requirements

- Docker environment for services
- TEE-enabled hardware for Header Oracle
- Ethereum and Sapphire RPC endpoints
- Persistent storage for Relayer state

---

## 12. Risk Analysis

### 12.1 Technical Risks

| Risk | Impact | Mitigation |
|------|--------|------------|
| TEE Compromise | High | Multi-oracle path (future) |
| RPC Unavailability | Medium | Multiple endpoints |
| Gas Spikes | Low | Self-relay option |

### 12.2 Operational Risks

| Risk | Impact | Mitigation |
|------|--------|------------|
| Key Loss | High | Multi-sig, key rotation |
| Service Downtime | Medium | Redundancy, monitoring |
| State Corruption | Low | Idempotent operations |

---

## Appendix A: Domain Identifiers

| Network | Domain ID | Status |
|---------|-----------|--------|
| Ethereum Mainnet | 1 | Production |
| Ethereum Sepolia | 11155111 | Testnet |
| Other chains | TBD | Future |

---

## Appendix B: Gas Estimates

| Operation | Estimated Gas | Target | Notes |
|-----------|---------------|--------|-------|
| ping() | 30,000 | 35,000 | Includes event + request |
| requestHeader() | 1,000 | 1,200 | Minimal storage |
| storeBlockHeader() | 43,000 | 45,000 | First-time storage |
| verifyAndProcessPing() | 280,000 | 350,000 | MPT verification |

---

## Appendix C: Configuration Template

```env
# Network Configuration
ETH_RPC_URL=https://eth-mainnet.g.alchemy.com/v2/YOUR_KEY
SAPPHIRE_RPC_URL=https://sapphire.oasis.io

# Contract Addresses
REPORTER_CONTRACT=0x...
PING_EMITTER_ADDRESS=0x...
ROFL_ADAPTER_ADDRESS=0x...
PING_RECEIVER_ADDRESS=0x...
HASHI_ADDRESS=0x... # Optional

# ROFL Configuration
ROFL_APP_ID=0x...

# Service Configuration
RELAYER_PRIVATE_KEY=0x...
FINALITY_CONFIRMATIONS=12
```

---

**End of Technical Design Document**