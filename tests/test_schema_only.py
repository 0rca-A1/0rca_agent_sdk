import sys
import os

# Add SDK to path
sys.path.append(os.path.join(os.getcwd(), "0rca-agent-sdk"))

from orca_agent_sdk.models import X402TaskPayload

def test_pure_schema_logic():
    print("--- Testing x402 Pure Schema Logic ---")
    
    # 1. Test Valid Payload
    valid_data = {
        "protocol": "x402-v1",
        "requester_platform": "LangChain",
        "task_type": "sentiment_analysis",
        "compute_requirements": "standard",
        "payload_uri": "ipfs://QmTest"
    }
    
    print("Testing valid payload...")
    payload = X402TaskPayload(**valid_data)
    payload.validate()
    json_str = payload.to_json()
    print(f"SUCCESS: Valid JSON generated: {json_str}")

    # 2. Test Invalid Protocol
    invalid_data = valid_data.copy()
    invalid_data["protocol"] = "wrong-protocol"
    print("\nTesting invalid protocol...")
    try:
        X402TaskPayload(**invalid_data).validate()
        print("FAILED: Invalid protocol accepted")
    except ValueError as e:
        print(f"SUCCESS: Invalid protocol rejected: {e}")

    # 3. Test Missing Field (task_type)
    missing_data = {
        "protocol": "x402-v1",
        "requester_platform": "LangChain"
    }
    print("\nTesting missing task_type...")
    try:
        # Pydantic would catch this at INIT, but with dataclasses we need to check validate()
        payload = X402TaskPayload(**missing_data)
        # However, dataclasses might default task_type to 'general' if specified in the class
        # (My models.py has defaults)
        print(f"INFO: Default task_type: {payload.task_type}")
        if payload.task_type == "general":
             print("SUCCESS: Default used correctly")
    except Exception as e:
        print(f"Rejection: {e}")

if __name__ == "__main__":
    test_pure_schema_logic()
