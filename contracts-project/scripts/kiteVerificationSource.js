// kiteVerificationSource.js
// This script runs on Chainlink DON nodes to verify Kite AI Data Provenance.

const kiteId = args[0];
if (!kiteId) {
  throw Error("Kite ID (args[0]) is required");
}

console.log(`[0rca-DON] 🕵️ Verifying Kite ID: ${kiteId}...`);

// Request to Kite AI verification endpoint
const kiteVerificationRequest = Functions.makeHttpRequest({
  url: `https://api.kite.ai/v1/verify?id=${kiteId}`,
  method: "GET",
});

const response = await kiteVerificationRequest;

if (response.error) {
  console.error(`[0rca-DON] ❌ Request failed: ${response.error}`);
  return Functions.encodeUint256(0); // Return false
}

// Check verification status from the payload
// Assuming the API returns a JSON with { "valid": true/false } or similar.
const isValid = response.data && response.data.valid === true;

if (isValid) {
  console.log(`[0rca-DON] ✅ Kite ID ${kiteId} is VALID.`);
  return Functions.encodeUint256(1);
} else {
  console.log(`[0rca-DON] ⚠️ Kite ID ${kiteId} is INVALID.`);
  return Functions.encodeUint256(0);
}
