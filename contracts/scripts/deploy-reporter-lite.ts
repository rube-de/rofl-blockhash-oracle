import { ethers } from "hardhat";

/**
 * Deployment script for ReporterLite contract
 * This script deploys the ReporterLite contract to the configured network
 */
async function main() {
  console.log("Deploying ReporterLite contract...");
  
  const [deployer] = await ethers.getSigners();
  console.log("Deploying with account:", deployer.address);
  console.log("Account balance:", ethers.formatEther(await ethers.provider.getBalance(deployer.address)), "ETH");

  // Deploy ReporterLite contract
  const ReporterLite = await ethers.getContractFactory("ReporterLite");
  const reporterLite = await ReporterLite.deploy();
  await reporterLite.waitForDeployment();

  const address = await reporterLite.getAddress();
  console.log("ReporterLite deployed to:", address);

  // Verify deployment by calling a view function
  const currentBlock = await reporterLite.getCurrentBlock();
  console.log("Current block number from contract:", currentBlock.toString());
  
  // Test gas estimation for requestHeader
  const testAddress = "0x1234567890123456789012345678901234567890";
  const testChainId = 137;
  const testBlockNumber = Number(currentBlock) - 1;
  const testNonce = ethers.keccak256(ethers.toUtf8Bytes("test-deployment"));
  
  try {
    const gasEstimate = await reporterLite.requestHeader.estimateGas(
      testAddress,
      testChainId,
      testBlockNumber,
      testNonce
    );
    console.log("Estimated gas for requestHeader:", gasEstimate.toString());
  } catch (error) {
    console.log("Gas estimation (dry run):", error);
  }

  console.log("\nDeployment completed successfully!");
  console.log("Contract address:", address);
  console.log("\nTo interact with the contract:");
  console.log(`await reporterLite.requestHeader("${testAddress}", ${testChainId}, ${testBlockNumber}, "${testNonce}");`);
}

// Execute deployment
main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});