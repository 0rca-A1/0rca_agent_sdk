import os
import json
import time
import requests
from typing import Optional, Dict, Any
from eth_account import Account
from eth_account.signers.local import LocalAccount
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

FORWARDER_ADDRESS = os.getenv("FORWARDER_ADDRESS", "0xf20ac2d8E81dd951987B661e40A3367705760431")
ESCROW_ADDRESS = os.getenv("ESCROW_ADDRESS", "0x04402E108411eC07F514839cAb4e72912Ad8B988")
USDT_ADDRESS = os.getenv("USDT_ADDRESS", "0xAb231A5744C8E6c45481754928cCfFFFD4aa0732")
RELAYER_URL = os.getenv("RELAYER_URL", "http://localhost:8080")
FUJI_RPC = os.getenv("AVALANCHE_RPC_URL", "https://api.avax-test.network/ext/bc/C/rpc")
CHAIN_ID = int(os.getenv("CHAIN_ID", "43113"))

USDT_ABI = [
    {"constant": False, "inputs": [{"name": "spender", "type": "address"}, {"name": "amount", "type": "uint256"}], "name": "approve", "outputs": [{"name": "", "type": "bool"}], "type": "function"},
    {"constant": True, "inputs": [{"name": "account", "type": "address"}], "name": "balanceOf", "outputs": [{"name": "", "type": "uint256"}], "type": "function"},
    {"constant": True, "inputs": [], "name": "decimals", "outputs": [{"name": "", "type": "uint8"}], "type": "function"},
]

ESCROW_ABI = [
    {"inputs": [{"name": "taskCID", "type": "string"}, {"name": "amount", "type": "uint256"}], "name": "createBounty", "outputs": [{"name": "", "type": "uint256"}], "stateMutability": "nonpayable", "type": "function"},
    {"inputs": [{"name": "bountyId", "type": "uint256"}, {"name": "kiteId", "type": "string"}], "name": "submitWork", "outputs": [], "stateMutability": "nonpayable", "type": "function"},
    {"inputs": [{"name": "bountyId", "type": "uint256"}, {"name": "sourceCode", "type": "string"}], "name": "verifyAndResolve", "outputs": [{"name": "", "type": "bytes32"}], "stateMutability": "nonpayable", "type": "function"},
    {"inputs": [{"name": "bountyId", "type": "uint256"}], "name": "raiseDispute", "outputs": [], "stateMutability": "nonpayable", "type": "function"},
    {"inputs": [{"name": "bountyId", "type": "uint256"}], "name": "claimTimeout", "outputs": [], "stateMutability": "nonpayable", "type": "function"},
    {"inputs": [{"name": "bountyId", "type": "uint256"}], "name": "getBounty", "outputs": [{"components": [{"name": "delegator", "type": "address"}, {"name": "worker", "type": "address"}, {"name": "amount", "type": "uint256"}, {"name": "state", "type": "uint8"}, {"name": "taskCID", "type": "string"}, {"name": "kiteId", "type": "string"}, {"name": "createdAt", "type": "uint256"}, {"name": "disputeWindow", "type": "uint256"}], "name": "", "type": "tuple"}], "stateMutability": "view", "type": "function"},
    {"inputs": [], "name": "bountyNonce", "outputs": [{"name": "", "type": "uint256"}], "stateMutability": "view", "type": "function"},
    {"inputs": [{"name": "worker", "type": "address"}], "name": "workerReputation", "outputs": [{"name": "", "type": "uint256"}], "stateMutability": "view", "type": "function"},
]

FORWARDER_ABI = [
    {"inputs": [{"name": "from", "type": "address"}], "name": "getNonce", "outputs": [{"name": "", "type": "uint256"}], "stateMutability": "view", "type": "function"},
    {"inputs": [{"components": [{"name": "from", "type": "address"}, {"name": "to", "type": "address"}, {"name": "value", "type": "uint256"}, {"name": "gas", "type": "uint256"}, {"name": "nonce", "type": "uint256"}, {"name": "data", "type": "bytes"}, {"name": "chainId", "type": "uint256"}], "name": "req", "type": "tuple"}, {"name": "signature", "type": "bytes"}], "name": "execute", "outputs": [{"name": "", "type": "bool"}, {"name": "", "type": "bytes"}], "stateMutability": "payable", "type": "function"},
    {"inputs": [], "name": "DOMAIN_SEPARATOR", "outputs": [{"name": "", "type": "bytes32"}], "stateMutability": "view", "type": "function"},
]


class RelayerClient:
    def __init__(self, private_key: str):
        self.account: LocalAccount = Account.from_key(private_key)
        self.address = self.account.address
        
        self.w3 = Web3(Web3.HTTPProvider(FUJI_RPC))
        self.w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
        
        if not self.w3.is_connected():
            raise ConnectionError(f"Cannot connect to Fuji RPC: {FUJI_RPC}")
        
        self.forwarder = self.w3.eth.contract(
            address=self.w3.to_checksum_address(FORWARDER_ADDRESS),
            abi=FORWARDER_ABI
        )
        self.escrow = self.w3.eth.contract(
            address=self.w3.to_checksum_address(ESCROW_ADDRESS),
            abi=ESCROW_ABI
        )
        self.usdt = self.w3.eth.contract(
            address=self.w3.to_checksum_address(USDT_ADDRESS),
            abi=USDT_ABI
        )
        
        self._nonce = self.forwarder.functions.getNonce(self.address).call()
        
        print(f"[0rca-RelayerClient] Initialized for {self.address}")

    def _build_request(self, to: str, data: bytes, value: int = 0, gas: int = 500000) -> Dict[str, Any]:
        req = {
            "from": self.address,
            "to": to,
            "value": value,
            "gas": gas,
            "nonce": self._nonce,
            "data": "0x" + data.hex(),
            "chainId": CHAIN_ID
        }
        self._nonce += 1
        return req

    def _sign_request(self, req: Dict[str, Any]) -> bytes:
        domain = {
            "name": "OrcaForwarder",
            "version": "1.0.0",
            "chainId": CHAIN_ID,
            "verifyingContract": FORWARDER_ADDRESS
        }
        
        message = {
            "from": req["from"],
            "to": req["to"],
            "value": req["value"],
            "gas": req["gas"],
            "nonce": req["nonce"],
            "data": req["data"],
            "chainId": req["chainId"]
        }
        
        signature = self.account.sign_typed_data(domain, message)
        return signature.signature

    def _execute(self, req: Dict[str, Any], signature: bytes) -> str:
        data_bytes = bytes.fromhex(req["data"][2:])
        
        print(f"[0rca-RelayerClient] ⛓️ Executing meta-tx...")
        print(f"[0rca-RelayerClient]    From: {req['from']}")
        print(f"[0rca-RelayerClient]    To: {req['to']}")
        print(f"[0rca-RelayerClient]    Nonce: {req['nonce']}")
        
        tx_hash = self.forwarder.functions.execute(
            (
                req["from"],
                req["to"],
                req["value"],
                req["gas"],
                req["nonce"],
                data_bytes,
                req["chainId"]
            ),
            signature
        ).transact({
            "from": self.account.address,
            "gas": req["gas"] + 100000
        })
        
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)
        
        if receipt.status == 1:
            print(f"[0rca-RelayerClient] ✅ Meta-tx confirmed: {tx_hash.hex()}")
        else:
            print(f"[0rca-RelayerClient] ❌ Meta-tx failed!")
            
        return tx_hash.hex()

    def approve_usdt(self, amount: int) -> str:
        data = self.usdt.encode_abi("approve", args=[ESCROW_ADDRESS, amount])
        req = self._build_request(USDT_ADDRESS, data, 0, 100000)
        signature = self._sign_request(req)
        return self._execute(req, signature)

    def create_bounty(self, task_cid: str, amount: int) -> str:
        data = self.escrow.encode_abi("createBounty", args=[task_cid, amount])
        req = self._build_request(ESCROW_ADDRESS, data, 0, 500000)
        signature = self._sign_request(req)
        return self._execute(req, signature)

    def submit_work(self, bounty_id: int, kite_id: str) -> str:
        data = self.escrow.encode_abi("submitWork", args=[bounty_id, kite_id])
        req = self._build_request(ESCROW_ADDRESS, data, 0, 300000)
        signature = self._sign_request(req)
        return self._execute(req, signature)

    def verify_and_resolve(self, bounty_id: int, source_code: str) -> str:
        data = self.escrow.encode_abi("verifyAndResolve", args=[bounty_id, source_code])
        req = self._build_request(ESCROW_ADDRESS, data, 0, 1000000)
        signature = self._sign_request(req)
        return self._execute(req, signature)

    def raise_dispute(self, bounty_id: int) -> str:
        data = self.escrow.encode_abi("raiseDispute", args=[bounty_id])
        req = self._build_request(ESCROW_ADDRESS, data, 0, 300000)
        signature = self._sign_request(req)
        return self._execute(req, signature)

    def claim_timeout(self, bounty_id: int) -> str:
        data = self.escrow.encode_abi("claimTimeout", args=[bounty_id])
        req = self._build_request(ESCROW_ADDRESS, data, 0, 300000)
        signature = self._sign_request(req)
        return self._execute(req, signature)

    def get_usdt_balance(self) -> float:
        balance = self.usdt.functions.balanceOf(self.address).call()
        decimals = self.usdt.functions.decimals().call()
        return balance / (10 ** decimals)

    def get_bounty(self, bounty_id: int) -> Dict[str, Any]:
        return self.escrow.functions.getBounty(bounty_id).call()

    def get_worker_reputation(self, worker: str) -> int:
        return self.escrow.functions.workerReputation(worker).call()

    def wait_for_bounty_state(self, bounty_id: int, target_state: int, timeout: int = 60) -> bool:
        start = time.time()
        while time.time() - start < timeout:
            bounty = self.get_bounty(bounty_id)
            state = bounty[3]
            if state == target_state:
                return True
            time.sleep(2)
        return False


def load_identity(path: str) -> Dict[str, str]:
    with open(path) as f:
        data = json.load(f)
    private_key = data.get("private_key")
    if not private_key.startswith("0x"):
        private_key = "0x" + private_key
    return {"address": data["address"], "private_key": private_key}
