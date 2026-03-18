import json
from dataclasses import dataclass, asdict
from typing import Dict, Any, Optional

@dataclass
class X402TaskPayload:
    """
    Standardized x402 Protocol Schema for Interoperable AI-to-Agent Settlement.
    """
    protocol: str = "x402-v1"
    requester_platform: str = "LangChain" # e.g., LangChain, CrewAI, AutoGPT
    task_type: str = "general" # e.g., sentiment_analysis, data_collection
    compute_requirements: str = "standard" # e.g., high_gpu, low_cpu
    payload_uri: str = "" # IPFS CID or centralized URI for task details
    metadata: Optional[Dict[str, Any]] = None

    def validate(self):
        """Strictly enforce schema fields."""
        if not self.protocol.startswith("x402"):
            raise ValueError("Invalid protocol. Must be x402 compatible.")
        if not self.requester_platform:
            raise ValueError("requester_platform is required.")
        if not self.task_type:
            raise ValueError("task_type is required.")
        
    def to_json(self) -> str:
        self.validate()
        return json.dumps(asdict(self))

    @classmethod
    def from_dict(cls, data: Dict[str, Any]):
        return cls(**data)
