const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

const CHAINLINK_ROUTER = "0xA9d587a00A31A52Ed70D6026794a8FC5E2F5dCb0";
const USDT_ADDRESS = "0xAb231A5744C8E6c45481754928cCfFFFD4aa0732";
const LINK_ADDRESS = "0x0b9d5D9136856f57D5dF1df8C2fA7C5d5b8A1D1";
const CHAINLINK_SUBSCRIPTION_ID = process.env.CHAINLINK_SUBSCRIPTION_ID || "0";
const DON_ID = "0x66756e2d6176616c616e6368652d66756a692d31000000000000000000000000";

async function main() {
    console.log("=== 0rca Deployment to Avalanche Fuji ===");
    console.log("");

    let deployer, signers;
    try {
        console.log("Fetching signers...");
        signers = await ethers.getSigners();
        if (!signers || signers.length === 0) throw new Error("No signers found");
        deployer = signers[0];
        console.log("Deployer:", deployer.address);
    } catch (e) {
        console.error("FAILED during signers initialization:", e.message);
        return;
    }

    let escrowAddress;

    console.log("");
    console.log("--- Contract Configuration ---");
    console.log("Chainlink Router:", CHAINLINK_ROUTER);
    console.log("USDT (Tether):", USDT_ADDRESS);
    console.log("LINK Token:", LINK_ADDRESS);
    console.log("Subscription ID:", CHAINLINK_SUBSCRIPTION_ID);
    console.log("DON ID:", DON_ID);

    try {
        console.log("");
        console.log("--- Deploying OrcaBountyEscrow ---");
        console.log("Args:");
        console.log("  Router:", CHAINLINK_ROUTER);
        console.log("  USDT:", USDT_ADDRESS);
        console.log("  SubscriptionID:", CHAINLINK_SUBSCRIPTION_ID, `(${typeof CHAINLINK_SUBSCRIPTION_ID})`);
        console.log("  DON ID:", DON_ID);

        const OrcaBountyEscrow = await ethers.getContractFactory("OrcaBountyEscrow");
        escrow = await OrcaBountyEscrow.deploy(
            CHAINLINK_ROUTER,
            USDT_ADDRESS,
            BigInt(CHAINLINK_SUBSCRIPTION_ID),
            DON_ID
        );
        await escrow.waitForDeployment();
        escrowAddress = await escrow.getAddress();
        console.log("OrcaBountyEscrow:", escrowAddress);
    } catch (e) {
        console.error("FAILED during Escrow deployment:", e.message);
        return;
    }

    // Read and set verification source code
    try {
        console.log("");
        console.log("--- Setting Verification Source Code ---");
        const sourcePath = path.join(__dirname, "kiteVerificationSource.js");

        if (fs.existsSync(sourcePath)) {
            // Read the JavaScript source file
            let sourceCode = fs.readFileSync(sourcePath, 'utf8');

            // Remove the export statement if present (some editors add it)
            sourceCode = sourceCode.replace(/export\s+default\s+.*;?/g, '');

            console.log("Read verification source from:", sourcePath);

            // Set the source code on the contract
            const tx = await escrow.setVerificationSource(sourceCode);
            await tx.wait();
            console.log("✓ Verification source code set on contract");
        } else {
            console.log("⚠ Verification source file not found, using default");
        }
    } catch (e) {
        console.error("WARNING: Could not set verification source:", e.message);
    }

    try {
        console.log("");
        console.log("--- Writing Configuration ---");

        const envContent = `
# Avalanche Fuji Deployment - ${new Date().toISOString()}

# Avalanche Network
AVALANCHE_RPC=https://api.avax-test.network/ext/bc/C/rpc
AVALANCHE_CHAIN_ID=43113

# Contract Addresses
ESCROW_ADDRESS=${escrowAddress}
USDT_ADDRESS=${USDT_ADDRESS}
CHAINLINK_ROUTER=${CHAINLINK_ROUTER}
CHAINLINK_SUBSCRIPTION_ID=${CHAINLINK_SUBSCRIPTION_ID}
CHAINLINK_DON_ID=fun-avalanche-fuji-1

# Agent Addresses
AGENT_A_ADDRESS=${deployer.address}
AGENT_B_ADDRESS=${signers.length > 1 ? signers[1].address : "0x70997970C51812dc3A010C7d01b50e0d17dc79C8"}
`;
        const envPath = path.join(__dirname, "..", "..", "..", "Agent-Template", ".env");
        console.log("Saving to:", envPath);
        fs.writeFileSync(envPath, envContent);
        console.log("Configuration saved!");

        console.log("");
        console.log("=== Deployment Complete ===");
        console.log("");
        console.log("Next steps:");
        console.log("1. Add OrcaBountyEscrow as consumer to your Chainlink Functions subscription");
        console.log("2. Fund the subscription with LINK tokens");
        console.log("3. Run Agent A: cd Agent-Template && python agent_a_delegator.py");
        console.log("4. Run Agent B: cd Agent-Template && python agent_b_worker.py");

    } catch (e) {
        console.error("FAILED during file write:", e.message);
    }
}

main()
    .then(() => process.exit(0))
    .catch((error) => {
        console.error(error);
        process.exit(1);
    });
