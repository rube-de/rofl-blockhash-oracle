import { ethers } from "hardhat";

async function main() {
  console.log("Deploying PingEmitter contract...");

  // Get deployment parameters
  const [deployer] = await ethers.getSigners();
  console.log("Deploying with account:", deployer.address);
  console.log("Account balance:", (await ethers.provider.getBalance(deployer.address)).toString());

  // Deploy ReporterLite first (if not already deployed)
  const ReporterLite = await ethers.getContractFactory("ReporterLite");
  const reporterLite = await ReporterLite.deploy();
  await reporterLite.waitForDeployment();
  const reporterAddress = await reporterLite.getAddress();
  console.log("ReporterLite deployed to:", reporterAddress);

  // Deploy a mock adapter for demonstration (in production, use real adapter)
  const MockAdapter = await ethers.getContractFactory("MockAdapter");
  const mockAdapter = await MockAdapter.deploy();
  await mockAdapter.waitForDeployment();
  const adapterAddress = await mockAdapter.getAddress();
  console.log("MockAdapter deployed to:", adapterAddress);

  // Deploy PingEmitter
  const TARGET_CHAIN_ID = 11155111; // Ethereum Sepolia testnet
  
  const PingEmitter = await ethers.getContractFactory("PingEmitter");
  const pingEmitter = await PingEmitter.deploy(
    reporterAddress,
    adapterAddress,
    TARGET_CHAIN_ID
  );
  
  await pingEmitter.waitForDeployment();
  const pingEmitterAddress = await pingEmitter.getAddress();

  console.log("PingEmitter deployed to:", pingEmitterAddress);
  console.log("Constructor parameters:");
  console.log("  - Reporter:", reporterAddress);
  console.log("  - Adapter:", adapterAddress);
  console.log("  - Target Chain ID:", TARGET_CHAIN_ID);

  // Verify deployment
  console.log("\nVerifying deployment...");
  const reporter = await pingEmitter.reporter();
  const adapter = await pingEmitter.adapter();
  const targetChainId = await pingEmitter.targetChainId();
  const pingCounter = await pingEmitter.pingCounter();

  console.log("Deployed contract state:");
  console.log("  - Reporter:", reporter);
  console.log("  - Adapter:", adapter);
  console.log("  - Target Chain ID:", targetChainId.toString());
  console.log("  - Ping Counter:", pingCounter.toString());

  // Test a ping transaction
  console.log("\nTesting ping functionality...");
  const tx = await pingEmitter.ping();
  const receipt = await tx.wait();
  
  console.log("Ping transaction:");
  console.log("  - Transaction hash:", receipt?.hash);
  console.log("  - Gas used:", receipt?.gasUsed.toString());
  console.log("  - Block number:", receipt?.blockNumber);

  const updatedPingCounter = await pingEmitter.pingCounter();
  console.log("  - Updated ping counter:", updatedPingCounter.toString());

  console.log("\n✅ PingEmitter deployment completed successfully!");
  
  // Output addresses for external use
  console.log("\n📋 Contract Addresses Summary:");
  console.log(`ReporterLite: ${reporterAddress}`);
  console.log(`MockAdapter: ${adapterAddress}`);
  console.log(`PingEmitter: ${pingEmitterAddress}`);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});