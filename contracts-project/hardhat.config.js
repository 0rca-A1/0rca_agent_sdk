require('dotenv').config({ path: require('path').resolve(__dirname, '..', '.env') });
require("@nomicfoundation/hardhat-toolbox");

const PRIVATE_KEY = process.env.RELAYER_PRIVATE_KEY || process.env.PRIVATE_KEY || "0x0000000000000000000000000000000000000000000000000000000000000000";

function getAccount() {
    if (PRIVATE_KEY.startsWith("0x") || PRIVATE_KEY.length === 64) {
        return PRIVATE_KEY.startsWith("0x") ? PRIVATE_KEY : "0x" + PRIVATE_KEY;
    }
    return PRIVATE_KEY;
}

/** @type import('hardhat/config').HardhatUserConfig */
module.exports = {
    solidity: {
        version: "0.8.19",
        settings: {
            optimizer: {
                enabled: true,
                runs: 200,
            },
        },
    },
    networks: {
        localhost: {
            url: "http://127.0.0.1:8545",
            chainId: 31337
        },
        fuji: {
            url: process.env.AVALANCHE_RPC_URL || "https://api.avax-test.network/ext/bc/C/rpc",
            chainId: 43113,
            accounts: [getAccount()],
        },
        mainnet: {
            url: "https://api.avax-test.network/ext/bc/C/rpc",
            chainId: 43114,
            accounts: [getAccount()],
        }
    }
};
