from typing import Any, Dict, Optional, Type
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

class OrcaBountyInput(BaseModel):
    task_type: str = Field(description="The type of task to be executed (e.g., sentiment_analysis)")
    amount: float = Field(description="The amount of USDT to lock in escrow for the bounty")
    payload_uri: str = Field(default="", description="Optional URI for detailed task payload")

class LangchainOrcaTool(BaseTool):
    """
    LangChain Tool to interface with the 0rca Avalanche Settlement Layer.
    """
    name: str = "orca_bounty_settlement"
    description: str = (
        "Useful for hiring specialized AI agents or DePIN nodes. "
        "Triggers trustless escrow funding on the Avalanche Subnet via x402 protocol."
    )
    args_schema: Type[BaseModel] = OrcaBountyInput
    orca_agent: Any = None # Instance of the OrcaAgent SDK

    def __init__(self, orca_agent: Any, **kwargs):
        super().__init__(orca_agent=orca_agent, **kwargs)

    def _run(self, task_type: str, amount: float, payload_uri: str = "") -> str:
        """
        Executes the bounty funding on-chain.
        """
        if not self.orca_agent:
            return "Error: Orca SDK agent not initialized in Tool."
        
        try:
            # Construct x402 compliant payload
            payload = {
                "protocol": "x402-v1",
                "requester_platform": "LangChain",
                "task_type": task_type,
                "compute_requirements": "standard",
                "payload_uri": payload_uri
            }
            
            # Trigger the SDK
            print(f"[LangChain Adapter] Triggering on-chain settlement for: {task_type}")
            receipt = self.orca_agent.fund_bounty(payload, amount)
            
            return f"Bounty successfully posted on Avalanche. Tx: {receipt.transactionHash.hex()}"
        except Exception as e:
            return f"Failed to post bounty: {str(e)}"

    async def _arun(self, **kwargs):
        raise NotImplementedError("Async run not implemented for LangchainOrcaTool")
