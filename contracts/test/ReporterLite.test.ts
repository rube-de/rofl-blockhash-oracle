import { expect } from "chai";
import { ethers } from "hardhat";
import { ReporterLite } from "../typechain-types";
import { SignerWithAddress } from "@nomicfoundation/hardhat-ethers/signers";

describe("ReporterLite", function () {
  let reporterLite: ReporterLite;
  let owner: SignerWithAddress;
  let user: SignerWithAddress;
  let adapter: SignerWithAddress;
  const targetChainId = 137; // Polygon
  const blockNumber1 = 12345;
  const blockNumber2 = 12346;
  const blockNumber3 = 12347;

  beforeEach(async function () {
    [owner, user, adapter] = await ethers.getSigners();
    
    const ReporterLiteFactory = await ethers.getContractFactory("ReporterLite");
    reporterLite = await ReporterLiteFactory.deploy();
    await reporterLite.waitForDeployment();
  });

  describe("Deployment", function () {
    it("Should deploy successfully", async function () {
      expect(await reporterLite.getAddress()).to.be.properAddress;
    });
  });

  describe("dispatchBlocks", function () {
    it("Should emit BlockDispatched event for single block", async function () {
      await expect(
        reporterLite.dispatchBlocks(targetChainId, adapter.address, [blockNumber1])
      )
        .to.emit(reporterLite, "BlockDispatched")
        .withArgs(targetChainId, adapter.address, blockNumber1, ethers.ZeroHash);
    });

    it("Should emit BlockDispatched events for multiple blocks", async function () {
      const blockNumbers = [blockNumber1, blockNumber2, blockNumber3];
      
      const tx = reporterLite.dispatchBlocks(targetChainId, adapter.address, blockNumbers);
      
      await expect(tx)
        .to.emit(reporterLite, "BlockDispatched")
        .withArgs(targetChainId, adapter.address, blockNumber1, ethers.ZeroHash);
      
      await expect(tx)
        .to.emit(reporterLite, "BlockDispatched")
        .withArgs(targetChainId, adapter.address, blockNumber2, ethers.ZeroHash);
      
      await expect(tx)
        .to.emit(reporterLite, "BlockDispatched")
        .withArgs(targetChainId, adapter.address, blockNumber3, ethers.ZeroHash);
    });

    it("Should return bytes32(0)", async function () {
      const result = await reporterLite.dispatchBlocks.staticCall(
        targetChainId, 
        adapter.address, 
        [blockNumber1]
      );
      
      expect(result).to.equal(ethers.ZeroHash);
    });

    it("Should handle empty block numbers array", async function () {
      const tx = await reporterLite.dispatchBlocks(targetChainId, adapter.address, []);
      const receipt = await tx.wait();
      
      // Should not emit any events
      expect(receipt?.logs.length).to.equal(0);
    });

    it("Should handle zero address adapter", async function () {
      await expect(
        reporterLite.dispatchBlocks(targetChainId, ethers.ZeroAddress, [blockNumber1])
      )
        .to.emit(reporterLite, "BlockDispatched")
        .withArgs(targetChainId, ethers.ZeroAddress, blockNumber1, ethers.ZeroHash);
    });

    it("Should handle zero chain ID", async function () {
      await expect(
        reporterLite.dispatchBlocks(0, adapter.address, [blockNumber1])
      )
        .to.emit(reporterLite, "BlockDispatched")
        .withArgs(0, adapter.address, blockNumber1, ethers.ZeroHash);
    });

    it("Should handle zero block number", async function () {
      await expect(
        reporterLite.dispatchBlocks(targetChainId, adapter.address, [0])
      )
        .to.emit(reporterLite, "BlockDispatched")
        .withArgs(targetChainId, adapter.address, 0, ethers.ZeroHash);
    });

    it("Should handle large chain IDs", async function () {
      const largeChainId = 2n ** 64n;
      
      await expect(
        reporterLite.dispatchBlocks(largeChainId, adapter.address, [blockNumber1])
      )
        .to.emit(reporterLite, "BlockDispatched")
        .withArgs(largeChainId, adapter.address, blockNumber1, ethers.ZeroHash);
    });

    it("Should handle very large block numbers", async function () {
      const largeBlockNumber = 2n ** 64n;
      
      await expect(
        reporterLite.dispatchBlocks(targetChainId, adapter.address, [largeBlockNumber])
      )
        .to.emit(reporterLite, "BlockDispatched")
        .withArgs(targetChainId, adapter.address, largeBlockNumber, ethers.ZeroHash);
    });

    it("Should work with payable value", async function () {
      const value = ethers.parseEther("0.1");
      
      await expect(
        reporterLite.dispatchBlocks(targetChainId, adapter.address, [blockNumber1], { value })
      )
        .to.emit(reporterLite, "BlockDispatched")
        .withArgs(targetChainId, adapter.address, blockNumber1, ethers.ZeroHash);
    });
  });

  describe("Gas consumption", function () {
    it("Should have efficient gas cost for single block", async function () {
      const tx = await reporterLite.dispatchBlocks.populateTransaction(
        targetChainId,
        adapter.address,
        [blockNumber1]
      );
      
      const gasEstimate = await ethers.provider.estimateGas(tx);
      console.log(`Gas used for single block dispatch: ${gasEstimate.toString()}`);
      
      // Should be very efficient - expecting around 25,000-30,000 gas including transaction overhead
      expect(Number(gasEstimate)).to.be.lessThan(35000);
    });

    it("Should scale linearly with number of blocks", async function () {
      const singleBlockTx = await reporterLite.dispatchBlocks.populateTransaction(
        targetChainId,
        adapter.address,
        [blockNumber1]
      );
      
      const multipleBlocksTx = await reporterLite.dispatchBlocks.populateTransaction(
        targetChainId,
        adapter.address,
        [blockNumber1, blockNumber2, blockNumber3]
      );
      
      const singleGas = await ethers.provider.estimateGas(singleBlockTx);
      const multipleGas = await ethers.provider.estimateGas(multipleBlocksTx);
      
      console.log(`Single block gas: ${singleGas.toString()}`);
      console.log(`Three blocks gas: ${multipleGas.toString()}`);
      
      // Gas should scale roughly linearly (allowing for some overhead variance)
      const gasPerBlock = (multipleGas - singleGas) / 2n; // Difference per additional block
      expect(Number(gasPerBlock)).to.be.lessThan(10000); // Each additional block should cost less than 10k gas
    });

    it("Should handle large arrays efficiently", async function () {
      // Test with 10 blocks
      const largeBlockNumbers = Array.from({ length: 10 }, (_, i) => blockNumber1 + i);
      
      const tx = await reporterLite.dispatchBlocks.populateTransaction(
        targetChainId,
        adapter.address,
        largeBlockNumbers
      );
      
      const gasEstimate = await ethers.provider.estimateGas(tx);
      console.log(`Gas used for 10 blocks: ${gasEstimate.toString()}`);
      
      // Should still be reasonable for 10 blocks - expecting under 150k gas
      expect(Number(gasEstimate)).to.be.lessThan(150000);
    });
  });

  describe("Edge cases", function () {
    it("Should handle requests from different users", async function () {
      await expect(
        reporterLite.connect(owner).dispatchBlocks(targetChainId, adapter.address, [blockNumber1])
      ).to.emit(reporterLite, "BlockDispatched");
      
      await expect(
        reporterLite.connect(user).dispatchBlocks(targetChainId, adapter.address, [blockNumber2])
      ).to.emit(reporterLite, "BlockDispatched");
    });

    it("Should handle duplicate block numbers", async function () {
      const blockNumbers = [blockNumber1, blockNumber1, blockNumber1];
      
      const tx = reporterLite.dispatchBlocks(targetChainId, adapter.address, blockNumbers);
      
      // Should emit three events, even for duplicate block numbers
      await expect(tx)
        .to.emit(reporterLite, "BlockDispatched")
        .withArgs(targetChainId, adapter.address, blockNumber1, ethers.ZeroHash);
      
      const receipt = await (await tx).wait();
      expect(receipt?.logs.length).to.equal(3);
    });

    it("Should handle mixed block numbers (including zero)", async function () {
      const blockNumbers = [0, blockNumber1, 999999999];
      
      const tx = reporterLite.dispatchBlocks(targetChainId, adapter.address, blockNumbers);
      
      await expect(tx)
        .to.emit(reporterLite, "BlockDispatched")
        .withArgs(targetChainId, adapter.address, 0, ethers.ZeroHash);
      
      await expect(tx)
        .to.emit(reporterLite, "BlockDispatched")
        .withArgs(targetChainId, adapter.address, blockNumber1, ethers.ZeroHash);
      
      await expect(tx)
        .to.emit(reporterLite, "BlockDispatched")
        .withArgs(targetChainId, adapter.address, 999999999, ethers.ZeroHash);
    });

    it("Should handle maximum size arrays", async function () {
      // Test with a reasonable large array (50 blocks)
      const maxBlockNumbers = Array.from({ length: 50 }, (_, i) => blockNumber1 + i);
      
      const tx = reporterLite.dispatchBlocks(targetChainId, adapter.address, maxBlockNumbers);
      const receipt = await (await tx).wait();
      
      // Should emit 50 events
      expect(receipt?.logs.length).to.equal(50);
    });
  });

  describe("Return value", function () {
    it("Should always return bytes32(0) for single block", async function () {
      const result = await reporterLite.dispatchBlocks.staticCall(
        targetChainId,
        adapter.address,
        [blockNumber1]
      );
      
      expect(result).to.equal(ethers.ZeroHash);
    });

    it("Should always return bytes32(0) for multiple blocks", async function () {
      const result = await reporterLite.dispatchBlocks.staticCall(
        targetChainId,
        adapter.address,
        [blockNumber1, blockNumber2, blockNumber3]
      );
      
      expect(result).to.equal(ethers.ZeroHash);
    });

    it("Should always return bytes32(0) for empty array", async function () {
      const result = await reporterLite.dispatchBlocks.staticCall(
        targetChainId,
        adapter.address,
        []
      );
      
      expect(result).to.equal(ethers.ZeroHash);
    });
  });
});