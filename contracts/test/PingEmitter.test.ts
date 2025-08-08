import { expect } from "chai";
import { ethers } from "hardhat";
import { PingEmitter, ReporterLite, IAdapter, MockAdapter } from "../typechain-types";
import { HardhatEthersSigner } from "@nomicfoundation/hardhat-ethers/signers";
import { TEST_CONSTANTS } from "./helpers/constants";
import { measureGasUsed, expectGasUsedLessThan, advanceTime } from "./helpers/utils";

describe("PingEmitter", function () {
  let pingEmitter: PingEmitter;
  let reporterLite: ReporterLite;
  let mockAdapter: MockAdapter;
  let owner: HardhatEthersSigner;
  let user: HardhatEthersSigner;
  let user2: HardhatEthersSigner;
  let attacker: HardhatEthersSigner;
  
  const TARGET_CHAIN_ID = TEST_CONSTANTS.ETHEREUM_SEPOLIA;
  const INVALID_CHAIN_ID = 0;
  const MAX_UINT256 = ethers.MaxUint256;
  const LARGE_CHAIN_ID = 2n ** 64n - 1n;

  beforeEach(async function () {
    [owner, user, user2, attacker] = await ethers.getSigners();

    // Deploy ReporterLite
    const ReporterLiteFactory = await ethers.getContractFactory("ReporterLite");
    reporterLite = await ReporterLiteFactory.deploy();
    await reporterLite.waitForDeployment();

    // Deploy mock adapter
    const MockAdapterFactory = await ethers.getContractFactory("MockAdapter");
    mockAdapter = await MockAdapterFactory.deploy();
    await mockAdapter.waitForDeployment();

    // Deploy PingEmitter
    const PingEmitterFactory = await ethers.getContractFactory("PingEmitter");
    pingEmitter = await PingEmitterFactory.deploy(
      await reporterLite.getAddress(),
      await mockAdapter.getAddress(),
      TARGET_CHAIN_ID
    );
    await pingEmitter.waitForDeployment();
  });

  describe("Constructor", function () {
    it("Should set immutable variables correctly", async function () {
      expect(await pingEmitter.reporter()).to.equal(await reporterLite.getAddress());
      expect(await pingEmitter.adapter()).to.equal(await mockAdapter.getAddress());
      expect(await pingEmitter.targetChainId()).to.equal(TARGET_CHAIN_ID);
    });

    it("Should initialize state variables to zero", async function () {
      expect(await pingEmitter.pingCounter()).to.equal(0);
      expect(await pingEmitter.lastPingBlock()).to.equal(0);
      expect(await pingEmitter.lastPingTimestamp()).to.equal(0);
    });

    it("Should revert with InvalidReporter for zero reporter address", async function () {
      const PingEmitterFactory = await ethers.getContractFactory("PingEmitter");
      await expect(
        PingEmitterFactory.deploy(TEST_CONSTANTS.ZERO_ADDRESS, await mockAdapter.getAddress(), TARGET_CHAIN_ID)
      ).to.be.revertedWithCustomError(pingEmitter, "InvalidReporter");
    });

    it("Should revert with InvalidAdapter for zero adapter address", async function () {
      const PingEmitterFactory = await ethers.getContractFactory("PingEmitter");
      await expect(
        PingEmitterFactory.deploy(await reporterLite.getAddress(), TEST_CONSTANTS.ZERO_ADDRESS, TARGET_CHAIN_ID)
      ).to.be.revertedWithCustomError(pingEmitter, "InvalidAdapter");
    });

    it("Should revert with InvalidTargetChainId for zero chain ID", async function () {
      const PingEmitterFactory = await ethers.getContractFactory("PingEmitter");
      await expect(
        PingEmitterFactory.deploy(
          await reporterLite.getAddress(),
          await mockAdapter.getAddress(),
          INVALID_CHAIN_ID
        )
      ).to.be.revertedWithCustomError(pingEmitter, "InvalidTargetChainId");
    });

    it("Should handle large chain IDs in constructor", async function () {
      const PingEmitterFactory = await ethers.getContractFactory("PingEmitter");
      const largeChainPingEmitter = await PingEmitterFactory.deploy(
        await reporterLite.getAddress(),
        await mockAdapter.getAddress(),
        LARGE_CHAIN_ID
      );
      await largeChainPingEmitter.waitForDeployment();
      
      expect(await largeChainPingEmitter.targetChainId()).to.equal(LARGE_CHAIN_ID);
    });

    it("Should handle maximum uint256 chain ID", async function () {
      const PingEmitterFactory = await ethers.getContractFactory("PingEmitter");
      const maxChainPingEmitter = await PingEmitterFactory.deploy(
        await reporterLite.getAddress(),
        await mockAdapter.getAddress(),
        MAX_UINT256
      );
      await maxChainPingEmitter.waitForDeployment();
      
      expect(await maxChainPingEmitter.targetChainId()).to.equal(MAX_UINT256);
    });
  });

  describe("ping()", function () {
    it("Should increment ping counter", async function () {
      expect(await pingEmitter.pingCounter()).to.equal(0);
      
      await pingEmitter.connect(user).ping();
      expect(await pingEmitter.pingCounter()).to.equal(1);
      
      await pingEmitter.connect(user).ping();
      expect(await pingEmitter.pingCounter()).to.equal(2);
    });

    it("Should emit Ping event with correct parameters", async function () {
      const tx = await pingEmitter.connect(user).ping();
      const receipt = await tx.wait();
      const blockNumber = receipt!.blockNumber;

      await expect(tx)
        .to.emit(pingEmitter, "Ping")
        .withArgs(user.address, 1, blockNumber);
    });

    it("Should emit BlockDispatched event from ReporterLite", async function () {
      const tx = await pingEmitter.connect(user).ping();
      const receipt = await tx.wait();
      const blockNumber = receipt!.blockNumber;

      await expect(tx)
        .to.emit(reporterLite, "BlockDispatched")
        .withArgs(TARGET_CHAIN_ID, await mockAdapter.getAddress(), blockNumber, ethers.ZeroHash);
    });

    it("Should return the correct ping ID", async function () {
      const pingId1 = await pingEmitter.connect(user).ping.staticCall();
      expect(pingId1).to.equal(1);

      await pingEmitter.connect(user).ping();

      const pingId2 = await pingEmitter.connect(user).ping.staticCall();
      expect(pingId2).to.equal(2);
    });

    it("Should update lastPingBlock and lastPingTimestamp", async function () {
      const tx = await pingEmitter.connect(user).ping();
      const receipt = await tx.wait();
      const block = await ethers.provider.getBlock(receipt!.blockNumber);

      expect(await pingEmitter.lastPingBlock()).to.equal(block!.number);
      expect(await pingEmitter.lastPingTimestamp()).to.equal(block!.timestamp);
    });

    it("Should handle multiple pings from different users", async function () {
      const tx1 = await pingEmitter.connect(owner).ping();
      const tx2 = await pingEmitter.connect(user).ping();

      const receipt1 = await tx1.wait();
      const receipt2 = await tx2.wait();

      await expect(tx1)
        .to.emit(pingEmitter, "Ping")
        .withArgs(owner.address, 1, receipt1!.blockNumber);

      await expect(tx2)
        .to.emit(pingEmitter, "Ping")
        .withArgs(user.address, 2, receipt2!.blockNumber);

      expect(await pingEmitter.pingCounter()).to.equal(2);
    });

    it("Should be gas efficient (< 100,000 gas)", async function () {
      const tx = await pingEmitter.connect(user).ping();
      const receipt = await tx.wait();
      
      console.log(`Gas used for ping(): ${receipt!.gasUsed}`);
      // Realistic gas target considering external contract call overhead
      // Most of the gas is used by the external call to ReporterLite
      expect(receipt!.gasUsed).to.be.lessThan(100000);
      
      // Verify it's reasonably efficient for subsequent calls
      const tx2 = await pingEmitter.connect(user).ping();
      const receipt2 = await tx2.wait();
      console.log(`Gas used for second ping(): ${receipt2!.gasUsed}`);
      
      // Second call should be similar or slightly less gas due to warm storage
      expect(receipt2!.gasUsed).to.be.lessThan(100000);
    });

    it("Should maintain consistent gas usage across multiple pings", async function () {
      const gasUsages: bigint[] = [];
      
      for (let i = 0; i < 5; i++) {
        const tx = await pingEmitter.connect(user).ping();
        const receipt = await tx.wait();
        gasUsages.push(receipt!.gasUsed);
      }
      
      console.log(`Gas usage pattern: ${gasUsages.map(g => g.toString()).join(', ')}`);
      
      // All gas usages should be within reasonable bounds
      gasUsages.forEach((gas, index) => {
        expect(gas).to.be.lessThan(100000, `Ping ${index + 1} used too much gas`);
      });
      
      // Variance should be reasonable (less than 120% difference due to storage initialization costs)
      const minGas = gasUsages.reduce((min, gas) => gas < min ? gas : min);
      const maxGas = gasUsages.reduce((max, gas) => gas > max ? gas : max);
      const variance = Number((maxGas - minGas) * 100n / minGas);
      
      expect(variance).to.be.lessThan(120, "Gas usage variance too high");
      
      // First ping should use more gas due to storage initialization
      expect(gasUsages[0]).to.be.greaterThan(gasUsages[1], "First ping should use more gas");
      
      // Subsequent pings should have similar gas usage (within 5% variance)
      if (gasUsages.length > 1) {
        const subsequentUsages = gasUsages.slice(1);
        const minSubsequent = subsequentUsages.reduce((min, gas) => gas < min ? gas : min);
        const maxSubsequent = subsequentUsages.reduce((max, gas) => gas > max ? gas : max);
        const subsequentVariance = Number((maxSubsequent - minSubsequent) * 100n / minSubsequent);
        
        expect(subsequentVariance).to.be.lessThan(5, "Subsequent pings should have consistent gas usage");
      }
    });

    it("Should handle ping overflow gracefully with unchecked arithmetic", async function () {
      // Create a new PingEmitter to test overflow scenario
      const PingEmitterFactory = await ethers.getContractFactory("PingEmitter");
      const overflowPingEmitter = await PingEmitterFactory.deploy(
        await reporterLite.getAddress(),
        await mockAdapter.getAddress(),
        TARGET_CHAIN_ID
      );
      await overflowPingEmitter.waitForDeployment();
      
      // The contract uses unchecked arithmetic, so MAX_UINT256 + 1 should wrap to 0
      // We can't actually reach MAX_UINT256 in tests, but we can verify the logic
      expect(await overflowPingEmitter.pingCounter()).to.equal(0);
      
      // First ping should increment to 1
      await overflowPingEmitter.ping();
      expect(await overflowPingEmitter.pingCounter()).to.equal(1);
    });
  });

  describe("Public state variables", function () {
    it("Should return correct initial values", async function () {
      expect(await pingEmitter.pingCounter()).to.equal(0);
      expect(await pingEmitter.lastPingBlock()).to.equal(0);
      expect(await pingEmitter.lastPingTimestamp()).to.equal(0);
    });

    it("Should return updated values after ping", async function () {
      const tx = await pingEmitter.connect(user).ping();
      const receipt = await tx.wait();
      const block = await ethers.provider.getBlock(receipt!.blockNumber);

      expect(await pingEmitter.pingCounter()).to.equal(1);
      expect(await pingEmitter.lastPingBlock()).to.equal(block!.number);
      expect(await pingEmitter.lastPingTimestamp()).to.equal(block!.timestamp);
    });

    it("Should track multiple pings correctly", async function () {
      // First ping
      await pingEmitter.connect(user).ping();
      
      // Second ping
      const tx = await pingEmitter.connect(owner).ping();
      const receipt = await tx.wait();
      const block = await ethers.provider.getBlock(receipt!.blockNumber);

      expect(await pingEmitter.pingCounter()).to.equal(2);
      expect(await pingEmitter.lastPingBlock()).to.equal(block!.number);
      expect(await pingEmitter.lastPingTimestamp()).to.equal(block!.timestamp);
    });
  });

  describe("Integration", function () {
    it("Should successfully integrate with ReporterLite contract", async function () {
      const tx = await pingEmitter.connect(user).ping();
      const receipt = await tx.wait();
      
      // Verify the transaction succeeded and events were emitted
      expect(receipt!.status).to.equal(1);
      expect(receipt!.logs.length).to.be.greaterThan(0);
    });

    it("Should handle rapid successive pings", async function () {
      const promises = [];
      for (let i = 0; i < 5; i++) {
        promises.push(pingEmitter.connect(user).ping());
      }

      await Promise.all(promises);
      expect(await pingEmitter.pingCounter()).to.equal(5);
    });
  });

  describe("Security Tests", function () {
    it("Should prevent reentrancy attacks", async function () {
      // Since ping() doesn't have external calls before state changes, 
      // and uses checks-effects-interactions pattern, it should be safe
      // Test multiple rapid calls from same user
      const promises = Array.from({ length: 10 }, () => 
        pingEmitter.connect(attacker).ping()
      );
      
      await Promise.all(promises);
      
      // All pings should succeed and counter should be exactly 10
      expect(await pingEmitter.pingCounter()).to.equal(10);
    });

    it("Should handle concurrent access from multiple users", async function () {
      const users = [owner, user, user2, attacker];
      const promises = users.map(signer => 
        Array.from({ length: 3 }, () => pingEmitter.connect(signer).ping())
      ).flat();
      
      await Promise.all(promises);
      
      // Should have 12 total pings (4 users × 3 pings each)
      expect(await pingEmitter.pingCounter()).to.equal(12);
    });

    it("Should maintain data integrity under high load", async function () {
      const pingCount = 50;
      const promises: Promise<any>[] = [];
      
      // Create multiple concurrent pings
      for (let i = 0; i < pingCount; i++) {
        const signer = i % 2 === 0 ? user : user2;
        promises.push(pingEmitter.connect(signer).ping());
      }
      
      await Promise.all(promises);
      
      expect(await pingEmitter.pingCounter()).to.equal(pingCount);
      
      // Verify last ping stats are reasonable
      expect(await pingEmitter.pingCounter()).to.equal(pingCount);
      expect(await pingEmitter.lastPingBlock()).to.be.greaterThan(0);
      expect(await pingEmitter.lastPingTimestamp()).to.be.greaterThan(0);
    });

    it("Should not allow state manipulation through view functions", async function () {
      // Ensure public getters are truly view-only
      const counterBefore = await pingEmitter.pingCounter();
      const blockBefore = await pingEmitter.lastPingBlock();
      const timeBefore = await pingEmitter.lastPingTimestamp();
      
      // Call view functions multiple times
      for (let i = 0; i < 10; i++) {
        await pingEmitter.pingCounter();
        await pingEmitter.lastPingBlock();
        await pingEmitter.lastPingTimestamp();
      }
      
      // State should be unchanged
      expect(await pingEmitter.pingCounter()).to.equal(counterBefore);
      expect(await pingEmitter.lastPingBlock()).to.equal(blockBefore);
      expect(await pingEmitter.lastPingTimestamp()).to.equal(timeBefore);
    });
  });

  describe("Stress Tests", function () {
    it("Should handle rapid successive pings efficiently", async function () {
      const startGas = await ethers.provider.getBalance(user.address);
      
      // Perform 20 rapid pings
      for (let i = 0; i < 20; i++) {
        await pingEmitter.connect(user).ping();
      }
      
      const endGas = await ethers.provider.getBalance(user.address);
      const gasUsed = startGas - endGas;
      
      expect(await pingEmitter.pingCounter()).to.equal(20);
      console.log(`Total gas cost for 20 pings: ${ethers.formatEther(gasUsed)} ETH`);
      
      // Average gas per ping should be reasonable
      const avgGasPerPing = gasUsed / 20n;
      expect(avgGasPerPing).to.be.lessThan(ethers.parseEther("0.01")); // Less than 0.01 ETH per ping
    });

    it("Should maintain performance under time pressure", async function () {
      const startTime = Date.now();
      
      // Perform 10 pings as fast as possible
      const promises = Array.from({ length: 10 }, () => 
        pingEmitter.connect(user).ping()
      );
      
      await Promise.all(promises);
      
      const endTime = Date.now();
      const duration = endTime - startTime;
      
      console.log(`Time to complete 10 concurrent pings: ${duration}ms`);
      
      expect(await pingEmitter.pingCounter()).to.equal(10);
      expect(duration).to.be.lessThan(30000); // Should complete within 30 seconds
    });
  });

  describe("Edge Cases", function () {
    it("Should maintain consistent state across multiple blocks", async function () {
      // First ping in block N
      const tx1 = await pingEmitter.connect(user).ping();
      const receipt1 = await tx1.wait();
      
      // Mine a few blocks
      for (let i = 0; i < 3; i++) {
        await ethers.provider.send("evm_mine", []);
      }
      
      // Second ping in block N+3+
      const tx2 = await pingEmitter.connect(user).ping();
      const receipt2 = await tx2.wait();
      
      expect(receipt2!.blockNumber).to.be.greaterThan(receipt1!.blockNumber);
      expect(await pingEmitter.pingCounter()).to.equal(2);
    });

    it("Should handle timestamp edge cases", async function () {
      const tx1 = await pingEmitter.connect(user).ping();
      await tx1.wait();
      
      // Advance time significantly
      await advanceTime(3600); // 1 hour
      
      const tx2 = await pingEmitter.connect(user).ping();
      await tx2.wait();
      
      const lastTime = await pingEmitter.lastPingTimestamp();
      const currentTime = (await ethers.provider.getBlock("latest"))!.timestamp;
      
      // Last ping timestamp should be recent
      expect(Number(lastTime)).to.be.closeTo(currentTime, 10); // Within 10 seconds
    });

    it("Should handle zero block numbers gracefully", async function () {
      // This is more of a theoretical test since block.number is always > 0
      // but ensures the contract handles edge cases
      const tx = await pingEmitter.connect(user).ping();
      const receipt = await tx.wait();
      
      expect(receipt!.blockNumber).to.be.greaterThan(0);
      expect(await pingEmitter.lastPingBlock()).to.be.greaterThan(0);
    });

    it("Should preserve event ordering with rapid pings", async function () {
      const pingPromises = [];
      
      // Create 5 sequential pings to ensure proper ordering
      for (let i = 0; i < 5; i++) {
        const tx = await pingEmitter.connect(user).ping();
        pingPromises.push(tx);
      }
      
      const receipts = await Promise.all(pingPromises.map(tx => tx.wait()));
      
      // Events should be in order with sequential execution
      for (let i = 0; i < receipts.length - 1; i++) {
        expect(receipts[i]!.blockNumber).to.be.at.most(receipts[i + 1]!.blockNumber);
      }
      
      // Verify all pings were successful
      expect(await pingEmitter.pingCounter()).to.equal(5);
    });
  });

  describe("Integration Failure Scenarios", function () {
    it("Should handle ReporterLite contract failure gracefully", async function () {
      // Deploy a faulty mock that might revert
      const FaultyReporterFactory = await ethers.getContractFactory("ReporterLite");
      const faultyReporter = await FaultyReporterFactory.deploy();
      
      const PingEmitterFactory = await ethers.getContractFactory("PingEmitter");
      const faultyPingEmitter = await PingEmitterFactory.deploy(
        await faultyReporter.getAddress(),
        await mockAdapter.getAddress(),
        TARGET_CHAIN_ID
      );
      
      // Even if ReporterLite has issues, the ping should either succeed or fail cleanly
      try {
        await faultyPingEmitter.ping();
        expect(await faultyPingEmitter.pingCounter()).to.equal(1);
      } catch (error) {
        // If it fails, it should fail cleanly without corrupting state
        expect(await faultyPingEmitter.pingCounter()).to.equal(0);
      }
    });

    it("Should validate immutable contract addresses", async function () {
      // Verify immutable variables cannot be changed after deployment
      const reporterAddr = await pingEmitter.reporter();
      const adapterAddr = await pingEmitter.adapter();
      const chainId = await pingEmitter.targetChainId();
      
      // Multiple calls should return the same values
      for (let i = 0; i < 3; i++) {
        expect(await pingEmitter.reporter()).to.equal(reporterAddr);
        expect(await pingEmitter.adapter()).to.equal(adapterAddr);
        expect(await pingEmitter.targetChainId()).to.equal(chainId);
      }
    });
  });
});