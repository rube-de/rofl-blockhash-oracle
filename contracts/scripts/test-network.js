const { ethers, network } = require("hardhat");

async function main() {
  console.log("Testing network connection...");
  console.log("Network name:", network.name);
  console.log("Chain ID:", network.config.chainId);
  
  try {
    const provider = ethers.provider;
    const blockNumber = await provider.getBlockNumber();
    console.log("✅ Connection successful!");
    console.log("Latest block number:", blockNumber);
    
    // Test getting block info
    const block = await provider.getBlock(blockNumber);
    console.log("Block timestamp:", new Date(block.timestamp * 1000).toISOString());
    
  } catch (error) {
    console.error("❌ Connection failed:", error.message);
    
    if (error.message.includes("Must be authenticated")) {
      console.log("\n💡 This network requires an API key in your .env file:");
      console.log("   ALCHEMY_API_KEY=your_api_key_here");
      console.log("   Get your key from: https://www.alchemy.com/");
    }
  }
}

main()
  .then(() => process.exit(0))
  .catch((error) => {
    console.error(error);
    process.exit(1);
  });