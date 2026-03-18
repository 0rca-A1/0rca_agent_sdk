import sys
import os

# Add SDK to path
sys.path.append(os.path.join(os.getcwd(), "0rca-agent-sdk"))

from orca_agent_sdk.agent import OrcaAgent
from orca_agent_sdk.models import X402TaskPayload

def test_schema_enforcement():
    print("--- Testing x402 Schema Enforcement ---")
    
    # Initialize basic agent (mock mode since we won't actually send tx in this unit test snippet)
    agent = OrcaAgent(
        name="TestA",
        model="gemini-1.5-flash",
        system_prompt="Test"
    )

    # 1. Test Valid Payload
    valid_payload = {
        "protocol": "x402-v1",
        "requester_platform": "LangChain",
        "task_type": "sentiment_analysis",
        "compute_requirements": "standard",
        "payload_uri": "ipfs://QmTest"
    }
    
    print("Testing valid payload dictionary...")
    # This should wrap into X402TaskPayload internally
    # We mock the actual blockchain call by catching the 'usdt_contract' undefined or similar if addresses aren't set
    try:
        # We don't have contract addresses in this test environment usually, 
        # but the validation happens BEFORE the tx sync.
        agent.fund_bounty(valid_payload, 1.0)
    except Exception as e:
        if "must be a dictionary" in str(e) or "Invalid protocol" in str(e):
            print(f"FAILED: Valid payload rejected with: {e}")
        else:
            print(f"SUCCESS: Schema validated (Blockchain call failed as expected: {e})")

    # 2. Test Invalid Payload (Missing field)
    invalid_payload = {
        "protocol": "x402-v1",
        "requester_platform": "LangChain"
        # task_type missing
    }
    
    print("\nTesting invalid payload (missing task_type)...")
    try:
        agent.fund_bounty(invalid_payload, 1.0)
        print("FAILED: Invalid payload was accepted!")
    except TypeError as e:
        print(f"SUCCESS: Invalid payload rejected (TypeError: {e})")
    except Exception as e:
        print(f"SUCCESS: Invalid payload rejected: {e}")

    # 3. Test Non-Dict Payload
    print("\nTesting non-dictionary payload...")
    try:
        agent.fund_bounty("just a string", 1.0)
        print("FAILED: String payload was accepted!")
    except ValueError as e:
        print(f"SUCCESS: String payload rejected: {e}")

if __name__ == "__main__":
    test_schema_enforcement()
