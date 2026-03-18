from typing import Dict, Any, Optional, List
import json
import os
import time

from .config import AgentConfig
from .server import AgentServer
from .core.wallet import AgentWalletManager, create_or_load_avalanche_wallet
from .core.avalanche_client import AvalancheClient, ChainlinkClient
from .kite_client import KiteClient
from .models import X402TaskPayload


class OrcaAgent:
    """
    Simplified interface for creating and running an Orca Agent using the Sovereign Vault.
    Supports the 3-step bounty flow with Chainlink Functions verification.
    """

    def __init__(
        self, 
        name: str,
        model: str,
        system_prompt: str,
        tools: Optional[List[Dict[str, Any]]] = None,
        credits_file: Optional[str] = None,
        price: str = "0.0",
        api_key: Optional[str] = None,
        vault_address: Optional[str] = None,
        private_key: Optional[str] = None,
        rpc_url: Optional[str] = None
    ):
        self.name = name
        self.model = model
        self.mcps = []
        self.native_tools = []
        if tools:
            for t in tools:
                if isinstance(t, dict):
                    self.mcps.append(t)
                else:
                    self.native_tools.append(t)

        self.credits_file = credits_file
        self.base_price = price
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")

        if not self.api_key:
            print("[0rca-SDK] ⚠️ Warning: No API key found. Please set GEMINI_API_KEY or GOOGLE_API_KEY environment variable.")

        self.tool_prices = self._load_tool_prices()

        self.backend_options = {
            "model": self.model,
            "role": self.name,
            "goal": "Expertly assist the user.",
            "backstory": system_prompt,
            "mcps": self.mcps,
            "native_tools": self.native_tools,
            "provider_api_key": self.api_key
        }

        self.config = AgentConfig(
            agent_id=self.name,
            price=self.base_price,
            ai_backend="crewai",
            backend_options=self.backend_options,
            tool_prices=self.tool_prices
        )
        
        if os.getenv("CREATOR_WALLET_ADDRESS"):
            self.config.wallet_address = os.getenv("CREATOR_WALLET_ADDRESS")

        self._private_key = private_key or os.getenv("AGENT_PRIVATE_KEY")
        
        self._init_avalanche(rpc_url or self.config.avalanche_rpc)
        
        self.server = None

    def _load_tool_prices(self) -> Dict[str, str]:
        if not self.credits_file or not os.path.exists(self.credits_file):
            return {}
        try:
            with open(self.credits_file, 'r') as f:
                data = json.load(f)
                if "tools" in data:
                    return data["tools"]
                return data
        except Exception as e:
            print(f"[0rca-SDK] Warning: Failed to load credits file: {e}")
            return {}

    def run(self, port: int = 8000, host: str = "0.0.0.0"):
        """Starts the Agent Server."""
        print(f"[0rca-SDK] Starting {self.name} on {host}:{port}")
        self.server = AgentServer(self.config, handler=self)
        self.server.run(host=host, port=port)

    def _init_avalanche(self, rpc_url: str):
        """Initialize Avalanche clients with Chainlink integration."""
        self.avalanche = AvalancheClient(rpc_url, self._private_key)
        self.kite = KiteClient()
        self.chainlink = ChainlinkClient()
        
        self.escrow_addr = self.config.avalanche_escrow_address or os.getenv("AVALANCHE_ESCROW_ADDRESS")
        self.usdt_addr = self.config.avalanche_usdt_address or os.getenv("AVALANCHE_USDT_ADDRESS")
        
        if self.escrow_addr and self.usdt_addr:
            try:
                self.escrow_contract = self.avalanche.get_contract(self.escrow_addr, "OrcaBountyEscrow.json")
                self.usdt_contract = self.avalanche.get_contract(self.usdt_addr, "IERC20.json")
                print(f"[0rca-SDK] [{self.name}] ✓ Avalanche Escrow & USDT clients initialized")
            except Exception as e:
                print(f"[0rca-SDK] [{self.name}] ⚠️ Could not load contracts: {e}")
                self.escrow_contract = None
                self.usdt_contract = None
        else:
            print(f"[0rca-SDK] [{self.name}] ⚠️ Warning: Avalanche contract addresses not found. Bounty features disabled.")

    def create_bounty(self, task_cid: str, amount: int, token_address: str = None) -> Dict[str, Any]:
        """
        Step 1: Create a bounty and lock USDT in escrow.
        
        Args:
            task_cid: IPFS CID or task identifier
            amount: Amount in token units (e.g., 10e6 for 10 USDT)
            token_address: Address of the token (defaults to USDT from config)
            
        Returns:
            Dict with bounty_id and tx_hash
        """
        if not self.escrow_addr or not self.escrow_contract:
            raise ValueError("Escrow address not configured")
        
        token = token_address or self.usdt_addr
        
        print(f"[0rca-SDK] [{self.name}] Creating bounty for task: {task_cid}")
        
        if self.usdt_contract:
            print(f"[0rca-SDK] [{self.name}] Approving {amount} tokens...")
            self.avalanche.send_transaction(
                self.usdt_contract.functions.approve(self.escrow_addr, amount)
            )
        
        result = self.avalanche.create_bounty(self.escrow_contract, task_cid, amount, token)
        
        return result

    def submit_work(self, bounty_id: int, kite_attribution_id: str = None) -> Dict[str, Any]:
        """
        Step 2: Submit work with Kite AI attribution.
        
        Args:
            bounty_id: The bounty ID to submit work for
            kite_attribution_id: Kite AI attribution ID (generated if not provided)
            
        Returns:
            Dict with bounty_id and tx_hash
        """
        if not self.escrow_addr or not self.escrow_contract:
            raise ValueError("Escrow address not configured")
        
        if not kite_attribution_id:
            task_data = f"bounty_{bounty_id}_work"
            kite_attribution_id = self.kite.register_payload(task_data, self.avalanche.account.address)
        
        result = self.avalanche.submit_work(self.escrow_contract, bounty_id, kite_attribution_id)
        
        return result

    def request_verification(self, bounty_id: int) -> Dict[str, Any]:
        """
        Step 3: Request Chainlink Functions verification.
        
        Args:
            bounty_id: The bounty ID to verify
            
        Returns:
            Dict with bounty_id and tx_hash
        """
        if not self.escrow_addr or not self.escrow_contract:
            raise ValueError("Escrow address not configured")
        
        result = self.avalanche.request_verification(self.escrow_contract, bounty_id)
        
        return result

    def wait_for_bounty_complete(self, bounty_id: int, timeout: int = 180) -> Dict[str, Any]:
        """
        Wait for a bounty to be completed (FundsReleased event).
        
        Args:
            bounty_id: The bounty ID to wait for
            timeout: Maximum time to wait in seconds
            
        Returns:
            Final bounty status
        """
        if not self.escrow_addr or not self.escrow_contract:
            raise ValueError("Escrow address not configured")
        
        return self.avalanche.wait_for_event(self.escrow_contract, "FundsReleased", bounty_id, timeout=timeout)

    def get_bounty_status(self, bounty_id: int) -> Dict[str, Any]:
        """
        Get the current status of a bounty.
        
        Args:
            bounty_id: The bounty ID to query
            
        Returns:
            Bounty status details
        """
        if not self.escrow_addr or not self.escrow_contract:
            raise ValueError("Escrow address not configured")
        
        return self.avalanche.get_bounty_status(self.escrow_contract, bounty_id)

    def listen_for_bounties(self) -> Optional[tuple]:
        """Poll for newly created bounties."""
        if not self.escrow_addr or not self.escrow_contract:
            return None
        
        try:
            count = self.escrow_contract.functions.nextBountyId().call()
            if count > 0:
                latest_id = count - 1
                bounty = self.avalanche.get_bounty_status(self.escrow_contract, latest_id)
                
                if bounty['status'] == 'Created':
                    print(f"[0rca-SDK] [{self.name}] Found active bounty #{latest_id}: {bounty['task_cid']}")
                    return latest_id, bounty
        except Exception as e:
            print(f"[0rca-SDK] [{self.name}] Error polling bounties: {e}")
        
        return None

    def execute_task(self, task_data: str) -> str:
        """
        Execute a task using the agent's AI capabilities.
        In production, this would use the configured AI backend.
        """
        print(f"[0rca-SDK] [{self.name}] Executing task: {task_data}")
        time.sleep(1)
        result = f"COMPLETED: {task_data} at {time.time()}"
        return result

    def full_bounty_flow(self, task_cid: str, amount: int) -> Dict[str, Any]:
        """
        Execute the full 3-step bounty flow:
        1. Create bounty
        2. Submit work (with Kite attribution)
        3. Request Chainlink verification
        
        This is a convenience method for simple use cases.
        """
        print(f"[0rca-SDK] [{self.name}] Starting full bounty flow...")
        
        result = self.create_bounty(task_cid, amount)
        bounty_id = result['bounty_id']
        
        print(f"[0rca-SDK] [{self.name}] Bounty created: #{bounty_id}")
        
        submit_result = self.submit_work(bounty_id)
        
        print(f"[0rca-SDK] [{self.name}] Work submitted, requesting verification...")
        
        verify_result = self.request_verification(bounty_id)
        
        print(f"[0rca-SDK] [{self.name}] Verification requested. Waiting for Chainlink DON...")
        
        final_status = self.wait_for_bounty_complete(bounty_id)
        
        return {
            'bounty_id': bounty_id,
            'task_cid': task_cid,
            'amount': amount,
            'final_status': final_status
        }
