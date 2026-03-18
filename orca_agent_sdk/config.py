from dataclasses import dataclass, field
from typing import Optional, Literal, Dict, Any

@dataclass
class AgentConfig:
    """
    Opinionated configuration for an Orca agent using x402 payment protocol.

    Agent dev MUST provide:
    - agent_id: unique identifier
    - price: price per job in tokens (string, e.g. "0.25")
    - on_chain_id: (Optional) ERC-8004 ID. Defaults to 0 if not provided.

    Optional:
    - wallet_address: If provided, can be used for direct payments. If None, MUST use escrow.
    """

    agent_id: str
    price: str
    wallet_address: Optional[str] = None
    token_address: Optional[str] = None

    # Tool-specific paywalls (e.g., {"say_hello": "0.1"})
    tool_prices: Dict[str, str] = field(default_factory=dict)

    # Avalanche Subnet settings (Default to Fuji testnet)
    avalanche_rpc: str = "https://api.avax-test.network/ext/bc/C/rpc"
    avalanche_chain_id: int = 43113
    avalanche_escrow_address: Optional[str] = None
    avalanche_usdt_address: Optional[str] = "0xAb231A5744C8E6c45481754928cCfFFFD4aa0732"
    
    # Chainlink Functions Configuration
    chainlink_router: str = "0xA9d587a00A31A52Ed70D6026794a8FC5E2F5dCb0"
    chainlink_subscription_id: Optional[int] = None
    chainlink_don_id: str = "fun-avalanche-fuji-1"
    
    # Local persistence
    db_path: str = "/tmp/agent_local.db"
    identity_wallet_path: str = "agent_identity.json"

    # Internal timeout
    timeout_seconds: int = 30
    
    # Remote server settings
    remote_server_url: str = "http://localhost:3000/api/agent/access"

    # --- Backend Configuration ---
    ai_backend: Literal["crewai", "agno"] = "crewai"
    
    # Generic extra config for backends
    backend_options: Dict[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        if not self.agent_id:
            raise ValueError("agent_id is required")
        if not self.price:
            raise ValueError("price is required")
