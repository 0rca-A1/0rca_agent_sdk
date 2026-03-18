import os
import json
import hashlib
import time
from typing import Optional

import requests
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware
from eth_account import Account

KITE_RPC_URL = os.getenv("KITE_RPC_URL", "https://rpc-testnet.gokite.ai")
KITE_CHAIN_ID = int(os.getenv("KITE_CHAIN_ID", "2368"))
KITESCAN_API = "https://testnet.kitescan.ai/api/v2"


class KiteInsufficientGasError(Exception):
    pass


class KiteAttributionError(Exception):
    pass


class KiteAPIError(Exception):
    pass


class KiteClient:
    def __init__(self, private_key: str):
        self.private_key = private_key
        self.account = Account.from_key(private_key)
        self.address = self.account.address

        self.w3 = Web3(Web3.HTTPProvider(KITE_RPC_URL))
        self.w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)

        if not self.w3.is_connected():
            raise ConnectionError(f"Cannot connect to Kite testnet RPC: {KITE_RPC_URL}")

    def get_gkite_balance(self) -> int:
        return self.w3.eth.get_balance(self.address)

    def register_output(self, bounty_id: int, output: str) -> str:
        balance = self.get_gkite_balance()
        if balance == 0:
            raise KiteInsufficientGasError(
                f"Agent B has zero GKITE balance. Please fund {self.address} from https://faucet.gokite.ai"
            )

        output_hash = hashlib.sha256(output.encode()).hexdigest()
        timestamp = int(time.time())

        data_payload = {
            "bounty_id": bounty_id,
            "output_hash": output_hash,
            "timestamp": timestamp
        }
        data_hex = "0x" + json.dumps(data_payload).encode().hex()

        nonce = self.w3.eth.get_transaction_count(self.address)
        gas_price = self.w3.eth.gas_price

        tx = {
            "from": self.address,
            "to": self.address,
            "value": 0,
            "gas": 50000,
            "gasPrice": gas_price,
            "nonce": nonce,
            "chainId": KITE_CHAIN_ID,
            "data": data_hex
        }

        try:
            estimated_gas = self.w3.eth.estimate_gas(tx)
            tx["gas"] = estimated_gas
        except:
            pass

        print(f"[0rca-Kite] \uD83D\uDD17 Writing attribution to Kite chain...")
        print(f"[0rca-Kite]    From: {self.address}")
        print(f"[0rca-Kite]    Bounty ID: {bounty_id}")
        print(f"[0rca-Kite]    Output Hash: {output_hash[:16]}...")

        signed_tx = self.w3.eth.account.sign_transaction(tx, self.private_key)
        tx_hash = self.w3.eth.send_raw_transaction(signed_tx.raw_transaction)

        print(f"[0rca-Kite]    Tx sent: {self.w3.to_hex(tx_hash)}")

        try:
            receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=30)
        except Exception as e:
            raise KiteAttributionError(f"Timeout waiting for Kite tx receipt: {e}")

        if receipt.status != 1:
            raise KiteAttributionError(f"Kite tx failed: {receipt.transactionHash.hex()}")

        kite_id = self.w3.to_hex(tx_hash)
        print(f"[0rca-Kite] \u2705 kiteId: {kite_id}")

        return kite_id

    def verify_output(self, kite_id: str) -> bool:
        url = f"{KITESCAN_API}/transactions/{kite_id}"

        for attempt in range(3):
            try:
                response = requests.get(url, timeout=10)

                if response.status_code == 404:
                    return False

                if response.status_code != 200:
                    if attempt < 2:
                        wait_time = 2 ** attempt
                        time.sleep(wait_time)
                        continue
                    raise KiteAPIError(f"Kitescan API returned status {response.status_code}")

                data = response.json()
                return data.get("status") == "ok"

            except requests.exceptions.RequestException as e:
                if attempt < 2:
                    wait_time = 2 ** attempt
                    time.sleep(wait_time)
                    continue
                raise KiteAPIError(f"Kitescan API request failed: {e}")

        return False


def register_output(bounty_id: int, output: str, private_key: str) -> str:
    client = KiteClient(private_key)
    return client.register_output(bounty_id, output)


def verify_output(kite_id: str, private_key: str) -> bool:
    client = KiteClient(private_key)
    return client.verify_output(kite_id)
