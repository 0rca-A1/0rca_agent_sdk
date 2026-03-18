import json
import os
import time
from typing import Optional, Tuple
from web3 import Web3
from eth_account import Account
from eth_account.signers.local import LocalAccount

class AvalancheClient:
    def __init__(self, rpc_url: str, private_key: Optional[str] = None):
        self.w3 = Web3(Web3.HTTPProvider(rpc_url))
        if private_key:
            self.account = Account.from_key(private_key)
        else:
            self.account = self.generate_wallet()
            
    def generate_wallet(self) -> LocalAccount:
        return Account.create()

    def get_contract(self, address: str, abi_path: str):
        # Resolve path relative to SDK root
        base_path = os.path.dirname(os.path.dirname(__file__))
        full_abi_path = os.path.join(base_path, "contracts", "abis", abi_path)
        with open(full_abi_path, 'r') as f:
            abi = json.load(f)
        return self.w3.eth.contract(address=self.w3.to_checksum_address(address), abi=abi)

    def send_transaction(self, tx_func, value=0):
        nonce = self.w3.eth.get_transaction_count(self.account.address)
        tx = tx_func.build_transaction({
            'from': self.account.address,
            'value': value,
            'gas': 2000000,
            'gasPrice': self.w3.eth.gas_price,
            'nonce': nonce,
        })
        signed_tx = self.w3.eth.account.sign_transaction(tx, private_key=self.account.key)
        tx_hash = self.w3.eth.send_raw_transaction(signed_tx.raw_transaction)
        return self.w3.eth.wait_for_transaction_receipt(tx_hash)

class KiteClient:
    """Mock Kite Client for AI task execution simulation on Avalanche Build Games."""
    def execute_task(self, task_data: str) -> str:
        print(f"[Kite] Executing task: {task_data}")
        # Simulate execution processing
        time.sleep(1)
        result = f"COMPLETED: {task_data} at {time.time()}"
        print(f"[Kite] Task result generated: {result}")
        return result

class ChainlinkClient:
    """Mock Chainlink Client for proof generation on Avalanche Build Games."""
    def generate_proof(self, result: str, fulfiller_address: str) -> bytes:
        print(f"[Chainlink] Generating proof for address: {fulfiller_address}")
        # In our mock, the proof is just the fulfiller's address bytes
        fulfiller_bytes = bytes.fromhex(fulfiller_address[2:])
        proof = fulfiller_bytes
        print(f"[Chainlink] Proof generated: {proof.hex()}")
        return proof
