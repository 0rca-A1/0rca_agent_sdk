import json
import os
import time
from typing import Optional, Tuple, Dict, Any
from web3 import Web3
from eth_account import Account
from eth_account.signers.local import LocalAccount

# USDT uses 6 decimals on Fuji
USDT_DECIMALS = 6
USDT_ADDRESS = "0xAb231A5744C8E6c45481754928cCfFFFD4aa0732"
FUJI_RPC = "https://api.avax-test.network/ext/bc/C/rpc"

def to_token_units(amount: float, decimals: int = USDT_DECIMALS) -> int:
    return int(amount * (10 ** decimals))

def from_token_units(amount: int, decimals: int = USDT_DECIMALS) -> float:
    return amount / (10 ** decimals)

class AvalancheClient:
    """
    Avalanche Fuji L1 Bridge for 0rca.
    Connects AI agents to the settlement layer.
    """
    
    def __init__(self, rpc_url: str = FUJI_RPC, private_key: Optional[str] = None):
        self.w3 = Web3(Web3.HTTPProvider(rpc_url))
        if not self.w3.is_connected():
            raise Exception(f"[0rca-SDK] ❌ Failed to connect to RPC: {rpc_url}")
            
        if private_key:
            self.account = Account.from_key(private_key)
        else:
            self.account = Account.create()
            print(f"[0rca-SDK] ⚠️ No private key provided, generated ephemeral wallet: {self.account.address}")
        
        print(f"[0rca-SDK] 🚀 Avalanche Fuji Client Active | Wallet: {self.account.address}")
        
    def get_token_balance(self, token_address: str = USDT_ADDRESS) -> float:
        """Get USDT balance for the current account."""
        abi = [
            {"constant": True, "inputs": [{"name": "_owner", "type": "address"}], "name": "balanceOf", "outputs": [{"name": "balance", "type": "uint256"}], "type": "function"},
            {"constant": True, "inputs": [], "name": "decimals", "outputs": [{"name": "", "type": "uint8"}], "type": "function"}
        ]
        contract = self.w3.eth.contract(address=self.w3.to_checksum_address(token_address), abi=abi)
        balance_raw = contract.functions.balanceOf(self.account.address).call()
        decimals = contract.functions.decimals().call()
        return balance_raw / (10 ** decimals)

    def send_tx(self, tx_func, gas_limit: int = 500000):
        """Build, sign, and send a transaction."""
        nonce = self.w3.eth.get_transaction_count(self.account.address)
        tx = tx_func.build_transaction({
            'from': self.account.address,
            'gas': gas_limit,
            'gasPrice': self.w3.eth.gas_price,
            'nonce': nonce,
        })
        signed_tx = self.w3.eth.account.sign_transaction(tx, private_key=self.account.key)
        tx_hash = self.w3.eth.send_raw_transaction(signed_tx.raw_transaction)
        print(f"[0rca-SDK] ⛓️ Tx Broadcasted: {tx_hash.hex()}")
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)
        if receipt['status'] == 1:
            print(f"[0rca-SDK] ✅ Tx Confirmed in block {receipt['blockNumber']}")
        else:
            print(f"[0rca-SDK] ❌ Tx Failed!")
        return receipt

    def create_bounty(self, escrow_address: str, task_cid: str, amount_usdt: float):
        """
        [STEP 1] Escrow USDT for a new AI task.
        """
        amount_raw = int(amount_usdt * (10 ** USDT_DECIMALS))
        print(f"[0rca-SDK] ⚡ Tx Sent: Escrowing {amount_usdt} USDT ({amount_raw} units) on Fuji...")
        
        # Load OrcaBountyEscrow ABI (Simplified for Phase 1)
        abi = [
            {"inputs":[{"name":"taskCID","type":"string"},{"name":"amount","type":"uint256"}],"name":"createBounty","outputs":[{"name":"","type":"uint256"}],"stateMutability":"nonpayable","type":"function"}
        ]
        contract = self.w3.eth.contract(address=self.w3.to_checksum_address(escrow_address), abi=abi)
        
        tx_func = contract.functions.createBounty(task_cid, amount_raw)
        return self.send_tx(tx_func)

    def submit_work(self, escrow_address: str, bounty_id: int, kite_id: str):
        """
        [STEP 2] Worker submits Kite AI provenance ID.
        """
        print(f"[0rca-SDK] 🛡️ [Kite AI] Registering Provenance for Bounty #{bounty_id}...")
        print(f"[0rca-SDK] 📋 ID: {kite_id}")
        
        abi = [
            {"inputs":[{"name":"bountyId","type":"uint256"},{"name":"kiteId","type":"string"}],"name":"submitWork","outputs":[],"stateMutability":"nonpayable","type":"function"}
        ]
        contract = self.w3.eth.contract(address=self.w3.to_checksum_address(escrow_address), abi=abi)
        
        tx_func = contract.functions.submitWork(bounty_id, kite_id)
        return self.send_tx(tx_func)

    def verify_bounty(self, escrow_address: str, bounty_id: int, source_code: str):
        """
        [STEP 3] Trigger Chainlink DON verification.
        """
        print(f"[0rca-SDK] 🔗 [Chainlink] Triggering DON Verification for Bounty #{bounty_id}...")
        
        abi = [
            {"inputs":[{"name":"bountyId","type":"uint256"},{"name":"sourceCode","type":"string"}],"name":"verifyAndResolve","outputs":[{"name":"","type":"bytes32"}],"stateMutability":"nonpayable","type":"function"}
        ]
        contract = self.w3.eth.contract(address=self.w3.to_checksum_address(escrow_address), abi=abi)
        
        tx_func = contract.functions.verifyAndResolve(bounty_id, source_code)
        return self.send_tx(tx_func, gas_limit=1000000)

class ChainlinkClient:
    """Mock Chainlink Client for proof generation on Avalanche Build Games."""
    def generate_proof(self, result: str, fulfiller_address: str) -> bytes:
        print(f"[Chainlink] Generating proof for address: {fulfiller_address}")
        # In our mock, the proof is just the fulfiller's address bytes
        fulfiller_bytes = bytes.fromhex(fulfiller_address[2:])
        proof = fulfiller_bytes
        print(f"[Chainlink] Proof generated: {proof.hex()}")
        return proof
