// kiteVerification.js
// Chainlink DON verification script for Kite AI attribution
// 
// kiteId is a transaction hash on Kite AI testnet chain (Chain ID: 2368).
// This script verifies the tx exists and was confirmed on Kite testnet.
// No API key required — kitescan is a public Blockscout explorer API.
//
// Verification flow:
// 1. GET https://testnet.kitescan.ai/api/v2/transactions/{kiteId}
// 2. If response.status == 200 AND data.status == "ok": return 1 (valid)
// 3. All other cases (404, error, network fail): return 0 (invalid)

const kiteId = args[0];
if (!kiteId) {
    throw new Error("Kite ID (args[0]) is required");
}

const kitescanUrl = "https://testnet.kitescan.ai/api/v2/transactions/" + kiteId;

const verificationRequest = Functions.makeHttpRequest({
    url: kitescanUrl,
    method: "GET"
});

const response = await verificationRequest;

if (response.error) {
    console.error("[0rca-DON] Request failed:", response.error);
    return Functions.encodeUint256(0);
}

if (response.status === 200 && response.data && response.data.status === "ok") {
    console.log("[0rca-DON] kiteId verified on Kite chain - VALID");
    return Functions.encodeUint256(1);
}

console.log("[0rca-DON] kiteId not found or invalid on Kite chain");
return Functions.encodeUint256(0);
