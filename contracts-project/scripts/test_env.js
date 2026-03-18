const hre = require("hardhat");

async function main() {
    console.log("Hardhat version:", hre.version);
    console.log("Ethers available:", !!hre.ethers);
    if (hre.ethers) {
        try {
            const signers = await hre.ethers.getSigners();
            console.log("Signers found:", signers.length);
            if (signers.length > 0) {
                console.log("First signer:", signers[0].address);
            }
        } catch (e) {
            console.error("Error getting signers:", e.message);
        }
    }
}

main().catch(console.error);
