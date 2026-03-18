import time
from typing import Any, Dict, Optional, Tuple

class CrewAIOrcaTask:
    """
    CrewAI Adapter for specialized on-chain collaboration.
    Wraps the flow of:
    - Initiating a decentralized task (bounty)
    - Pausing the CrewAI workflow
    - Polling for a verified settlement on Avalanche
    """

    def __init__(self, orca_agent: Any):
        self.orca_agent = orca_agent

    def collaborate(self, task_type: str, amount: float, timeout_seconds: int = 120) -> str:
        """
        Pauses current CrewAI workflow and initiates a specialized on-chain task.
        Returns the verified result or an error message.
        """
        print(f"[CrewAI Adapter] Pausing Agent workflow. Initiating specialized task on Avalanche Subnet: {task_type}")
        
        # 1. Post Bounty
        payload = {
            "protocol": "x402-v1",
            "requester_platform": "CrewAI",
            "task_type": task_type,
            "compute_requirements": "standard",
            "payload_uri": ""
        }
        try:
            receipt = self.orca_agent.fund_bounty(payload, amount)
            print(f"[CrewAI Adapter] Bounty posted. Tx: {receipt.transactionHash.hex()}")
        except Exception as e:
             return f"Error: Could not post task to Avalanche L1: {e}"

        # 2. Poll for Settlement (Wait for Worker to claim)
        print(f"[CrewAI Adapter] Waiting for decentralized settlement of task: {task_type}...")
        start_time = time.time()
        
        while time.time() - start_time < timeout_seconds:
             # In our simplified demo, we look for when the most recent bounty was settled.
             # In a production app, we would use event logs for the specific bountyId.
             # For the demo, we assume the next bounty created is the one we want.
             
             # We can check if the bounty is still active or not.
             # For the demo, we poll the contract.
             count = self.orca_agent.escrow_contract.functions.nextBountyId().call()
             if count > 0:
                 latest_id = count - 1
                 bounty = self.orca_agent.escrow_contract.functions.bounties(latest_id).call()
                 is_active = bounty[3]
                 
                 if not is_active:
                     print(f"[CrewAI Adapter] Settlement detected on-chain for task: {task_type}!")
                     return "Verified Task Execution: [SUCCESS]. Result settled on Avalanche L1."
                     
             time.sleep(5)
        
        return "Error: Timeout waiting for decentralized worker settlement."
