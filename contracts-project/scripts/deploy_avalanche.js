require('dotenv').config();
const hre = require("hardhat");
const fs = require("fs");
const path = require("path");

const FUJI_USDT = "0xAb231A5744C8E6c45481754928cCfFFFD4aa0732";
const FUJI_ROUTER = "0xA9d587a00A31A52Ed70D6026794a8FC5E2F5dCb0";

async function main() {
    const [deployer] = await hre.ethers.getSigners();
    console.log("Deployer:", deployer.address);

    const network = await hre.ethers.provider.getNetwork();
    const chainId = network.chainId;
    console.log("Chain ID:", chainId);

    const subscriptionId = process.env.CHAINLINK_SUBSCRIPTION_ID;
    if (!subscriptionId) {
        throw new Error("CHAINLINK_SUBSCRIPTION_ID not set in .env");
    }
    console.log("Subscription ID:", subscriptionId);

    // 1. Deploy OrcaForwarder first
    console.log("\n1. Deploying OrcaForwarder...");
    const OrcaForwarder = await hre.ethers.getContractFactory("OrcaForwarder");
    const forwarder = await OrcaForwarder.deploy();
    await forwarder.waitForDeployment();
    const forwarderAddress = await forwarder.getAddress();
    console.log("   OrcaForwarder deployed at:", forwarderAddress);

    // 2. Deploy OrcaBountyEscrow
    console.log("\n2. Deploying OrcaBountyEscrow...");
    const OrcaBountyEscrow = await hre.ethers.getContractFactory("OrcaBountyEscrow");
    const escrow = await OrcaBountyEscrow.deploy(
        forwarderAddress,  // trustedForwarder
        FUJI_ROUTER,      // router
        FUJI_USDT,        // usdtToken
        BigInt(subscriptionId) // subscriptionId
    );
    await escrow.waitForDeployment();
    const escrowAddress = await escrow.getAddress();
    console.log("   OrcaBountyEscrow deployed at:", escrowAddress);

    // 3. Verify deployment
    console.log("\n3. Verifying deployment...");
    const bountyNonce = await escrow.bountyNonce();
    console.log("   BountyNonce:", bountyNonce.toString());
    
    const workerReputation = await escrow.workerReputation(deployer.address);
    console.log("   WorkerReputation[deployer]:", workerReputation.toString());

    // 4. Save config
    const config = {
        network: "fuji",
        chainId: parseInt(chainId),
        timestamp: new Date().toISOString(),
        contracts: {
            OrcaForwarder: {
                address: forwarderAddress,
                abi: OrcaForwarder.interface.formatJson()
            },
            OrcaBountyEscrow: {
                address: escrowAddress,
                abi: OrcaBountyEscrow.interface.formatJson()
            }
        },
        addresses: {
            FORWARDER_ADDRESS: forwarderAddress,
            ESCROW_ADDRESS: escrowAddress,
            USDT_ADDRESS: FUJI_USDT,
            CHAINLINK_ROUTER: FUJI_ROUTER
        }
    };

    const configPath = path.join(__dirname, "config.json");
    fs.writeFileSync(configPath, JSON.stringify(config, null, 2));
    console.log("\n4. Config saved to:", configPath);

    // 5. Update .env
    const envPath = path.join(__dirname, "..", "..", ".env");
    let envContent = "";
    if (fs.existsSync(envPath)) {
        envContent = fs.readFileSync(envPath, "utf8");
    }

    const updates = [
        `FORWARDER_ADDRESS=${forwarderAddress}`,
        `ESCROW_ADDRESS=${escrowAddress}`,
        `USDT_ADDRESS=${FUJI_USDT}`,
        `CHAINLINK_ROUTER=${FUJI_ROUTER}`,
        `CHAINLINK_SUBSCRIPTION_ID=${subscriptionId}`,
        `CHAINLINK_DON_ID=fun-avalanche-fuji-1`
    ];

    for (const update of updates) {
        const [key] = update.split("=");
        const regex = new RegExp(`^${key}=.*$`, "m");
        if (regex.test(envContent)) {
            envContent = envContent.replace(regex, update);
        } else {
            envContent += `\n${update}`;
        }
    }

    fs.writeFileSync(envPath, envContent);
    console.log("5. .env updated");

    console.log("\n=== Deployment Complete ===");
    console.log("Forwarder:", forwarderAddress);
    console.log("Escrow:", escrowAddress);
    console.log("\nNext steps:");
    console.log("1. Add ESCROW_ADDRESS as consumer to Chainlink subscription");
    console.log("2. Upload kiteVerificationSource.js to Chainlink Functions (if using custom source)");
    console.log("3. Run verification on Snowtrace:");
    console.log(`   npx hardhat verify --network fuji ${forwarderAddress}`);
    console.log(`   npx hardhat verify --network fuji ${escrowAddress} ${forwarderAddress} ${FUJI_ROUTER} ${FUJI_USDT} ${subscriptionId}`);
}

main()
    .then(() => process.exit(0))
    .catch((error) => {
        console.error(error);
        process.exit(1);
    });
