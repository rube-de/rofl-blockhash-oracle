

## Product Requirements Document (PRD)  
**Project Name:** Ping ↦ PingReceived Demo  
**Revision Date:** 06 Aug 2025  

---

### 1 Purpose & Vision  
Build the smallest possible end‑to‑end showcase of the ROFL‑style header oracle:  
* a **Ping** event on Ethereum (L1) proves it existed,  
* the proof is verified on Oasis Sapphire (L2),  
* an on‑chain **PingReceived** event confirms success.  

No tokens move; the demo’s only objective is to validate the light‑client‑in‑TEE workflow and Merkle‑Patricia‑Trie (MPT) verification.

---

### 2 Scope  

| Chain | On‑chain components | Off‑chain TEE services |
|-------|---------------------|------------------------|
| **Ethereum** | **1. `PingEmitter`** — single `ping()` emits `Ping(blockNumber,sender)`<br>**2. `ReporterLite`** — logs `BlockDispatched` requests | – |
| **Sapphire** | **3. `HeaderStorage`** — map `blockNumber → receiptsRoot`<br>**4. `RoflAdapter`** — gated writer for HeaderStorage<br>**5. `PingReceiver`** — verifies receipt proof, emits `PingReceived(sender,blockNumber)` | **6. Header‑Oracle (TEE)** — watches requests & deposits, posts roots<br>**7. Relayer (TEE)** — builds receipt proof and calls `PingReceiver` |

---

### 3 Stakeholders  
Product Lead · Smart‑Contract Eng. · TEE Eng. · DevOps · Security Auditor · Developer Advocates · Community DAO

---

### 4 Actors & Personas  

| Actor | Description |
|-------|-------------|
| **User** | Anyone calling `ping()` on Ethereum to see it echoed on Sapphire. |
| **dApp Dev** | Wants to reuse HeaderStorage for other proofs. |
| **Oracle Op** | Runs the TEE Header‑Oracle, maintains keys. |
| **Relayer Op** | Runs the TEE Relayer; optional—users can self‑relay. |
| **Governor** | 3‑of‑5 multisig able to pause or rotate keys. |

---

### 5 User Stories & Acceptance Criteria  

#### 5.1 Ethereum — `PingEmitter`

| ID | Story | Acceptance Criteria |
|----|-------|---------------------|
| PE‑01 | *As a User,* I call `ping()`. | Tx succeeds; event `Ping(blockNumber,msg.sender)` logged; gas ≤ 35 000. |

#### 5.2 Ethereum — `ReporterLite`

| ID | Story | Acceptance Criteria |
|----|-------|---------------------|
| RE‑01 | *As anyone,* I request a header upload. | `requestHeader(chainId,adapter,blockNumber)` emits `BlockDispatched` with `blockHeader == 0x0`; gas ≤ 1 200. |

#### 5.3 Sapphire — `HeaderStorage`

| ID | Story | Acceptance Criteria |
|----|-------|---------------------|
| HS‑01 | *As RoflAdapter,* I store a root once. | First write ≤ 45 000 gas; duplicate root reverts. |
| HS‑02 | *As dApp Dev,* I read a root fast. | `getRoot()` returns bytes32 or 0; view gas <O(1). |

#### 5.4 Sapphire — `RoflAdapter`

| ID | Story | Acceptance Criteria |
|----|-------|---------------------|
| RA‑01 | *As Header‑Oracle,* I write a root. | `storeBlockHeader(blockNumber,root)` callable only by `enclaveKey`. |
| RA‑02 | *As Governor,* I rotate the key. | `updateKey(newKey)` via multisig; old key rejected. |

#### 5.5 Sapphire — `PingReceiver`

| ID | Story | Acceptance Criteria |
|----|-------|---------------------|
| PR‑01 | *As Relayer/User,* I submit `{blockNumber, proof}` and get confirmation. | Contract pulls root; `verifyMPT()` passes; emits `PingReceived(sender,blockNumber)`. |
| PR‑02 | *As any caller,* duplicate proof is rejected. | Re‑use of same proof or same `(sender,blockNumber)` reverts. |

#### 5.6 TEE Header‑Oracle

| ID | Story | Acceptance Criteria |
|----|-------|---------------------|
| HO‑01 | Monitor Ethereum `BlockDispatched` and queue blockNumbers. | Queue latency < 5 s. |
| HO‑02 | Post `receiptsRoot` after finality inside enclave. | Sapphire tx ≤ 60 s after L1 finality. |

#### 5.7 TEE Relayer

| ID | Story | Acceptance Criteria |
|----|-------|---------------------|
| RL‑01 | Build receipt proof and call `PingReceiver`. | End‑to‑end < 30 s; gas ≤ 350 k. |
| RL‑02 | Crash‑safe idempotency. | Processed tuples saved; restart causes no double‑submits. |

---

### 6 Non‑Functional Requirements  

| Category | Requirement |
|----------|-------------|
| **Security** | Audited contracts; remote‑attestation evidence public. |
| **Gas Targets** | Reporter call ≤ 1 200 gas; root write ≤ 45 000 gas. |
| **Latency** | Mean time L1 finality → `PingReceived` < 2 min. |
| **Reliability** | Oracle 99.9 % uptime; Relayer 99.5 %. |
| **Observability** | Grafana dashboard: block lag, queue length, proof failures. |

---

### 7 Out of Scope (Demo)  
* Token transfers  
* Reverse bridge  
* Multi‑oracle threshold > 1  
* UI / Web front‑end  

---

### 8 Risks & Mitigations  

| Risk | Mitigation |
|------|------------|
| TEE compromise | Emergency pause switch in PingReceiver; plan zk‑oracle follow‑up. |
| Gas spikes | Batch header requests; allow self‑relay. |
| MPT verifier bug | Use battle‑tested library + fuzz tests. |

---

### 9 Success Metrics  

* < 2 min average finality→PingReceived  
* 100 consecutive demo pings with 0 failures on testnet  
* < $0.01 total gas per ping at 5 gwei  
* 2+ external demo dApps reuse `HeaderStorage` within 3 months  

---

### 10 Milestones  

| Date (T = kick‑off) | Deliverable |
|---------------------|-------------|
| T + 1 w | Solidity skeletons deployed on testnets |
| T + 2 w | TEE Oracle & Relayer live; 20 demo pings |
| T + 4 w | Internal audit + public demo video |
| T + 6 w | Open‑sourced code, community tutorial |

---

**End of Mini‑PRD**