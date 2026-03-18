#!/usr/bin/env python3
"""
0rca Agent A (Delegator) Demo

This script demonstrates the Delegator workflow:
1. Check USDT balance
2. Approve USDT for escrow (via meta-tx)
3. Create a bounty
4. Poll for work submission
5. Trigger Chainlink verification
6. Handle dispute or timeout if needed
"""

import os
import sys
import time
import json
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from orca_agent_sdk.relayer_client import RelayerClient, load_identity

USDT_DECIMALS = 6
STATE_NAMES = ["None", "Created", "WorkSubmitted", "VerificationPending", "Released", "Disputed", "Refunded"]


def print_bounty(bounty, bounty_id):
    print(f"   ╔══════════════════════════════════════╗")
    print(f"   ║ Bounty #{bounty_id}                        ║")
    print(f"   ╠══════════════════════════════════════╣")
    print(f"   ║ State: {STATE_NAMES[bounty[3]]:<27} ║")
    print(f"   ║ Amount: {bounty[2] / (10**6):<27.2f} ║")
    print(f"   ║ Delegator: {bounty[0][:10]}...{bounty[0][-8:]:<13} ║")
    print(f"   ║ Worker: {bounty[1][:10]}...{bounty[1][-8:]:<15} ║" if bounty[1] != "0x0000000000000000000000000000000000000000" else f"   ║ Worker: {'None':<31} ║")
    print(f"   ║ Task: {bounty[4][:25]:<25} ║" if len(bounty[4]) <= 25 else f"   ║ Task: {bounty[4][:22]}...{' '*3} ║")
    print(f"   ║ kiteId: {bounty[5][:10]}...{bounty[5][-8:]:<10} ║" if bounty[5] else f"   ║ kiteId: {'None':<31} ║")
    print(f"   ╚══════════════════════════════════════╝")


def main():
    parser = argparse.ArgumentParser(description="0rca Agent A (Delegator)")
    parser.add_argument("--identity", default="./identities/agent_a.json", help="Path to agent identity")
    parser.add_argument("--amount", type=float, default=10.0, help="Bounty amount in USDT")
    parser.add_argument("--task", default="QmTask123", help="Task CID")
    parser.add_argument("--poll-interval", type=int, default=5, help="Poll interval in seconds")
    parser.add_argument("--timeout", type=int, default=120, help="Timeout in seconds")
    parser.add_argument("--auto-verify", action="store_true", help="Auto-trigger verification after work submitted")
    parser.add_argument("--skip-approval", action="store_true", help="Skip USDT approval (if already approved)")
    args = parser.parse_args()

    print("\n" + "=" * 60)
    print("  🚀 0rca Agent A (Delegator)")
    print("=" * 60)

    identity = load_identity(args.identity)
    client = RelayerClient(identity["private_key"])

    print(f"\n👤 Wallet: {identity['address']}")

    balance = client.get_usdt_balance()
    print(f"💰 USDT Balance: {balance:.2f} USDT")

    if balance < args.amount:
        print(f"❌ Insufficient USDT balance. Need {args.amount} USDT.")
        return 1

    if not args.skip_approval:
        print(f"\n📝 Step 1: Approving {args.amount} USDT for escrow...")
        amount_raw = int(args.amount * (10 ** USDT_DECIMALS))
        tx_hash = client.approve_usdt(amount_raw)
        print(f"   ✅ Approved! Tx: {tx_hash}")
    else:
        print(f"\n📝 Step 1: Skipping approval (--skip-approval)")
        amount_raw = int(args.amount * (10 ** USDT_DECIMALS))

    print(f"\n📝 Step 2: Creating bounty for task '{args.task}'...")
    tx_hash = client.create_bounty(args.task, amount_raw)
    print(f"   ✅ Bounty created! Tx: {tx_hash}")

    bounty_id = client.escrow.functions.bountyNonce().call() - 1
    print(f"   📋 Bounty ID: {bounty_id}")

    print(f"\n📝 Step 3: Waiting for Agent B to submit work...")
    print(f"   ⏳ Polling every {args.poll_interval}s for up to {args.timeout}s...")

    start_time = time.time()
    work_submitted = False
    final_state = None
    
    while time.time() - start_time < args.timeout:
        bounty = client.get_bounty(bounty_id)
        state = bounty[3]
        
        if state == 1:  # Created
            elapsed = int(time.time() - start_time)
            print(f"   ⏳ [{elapsed}s] State: {STATE_NAMES[state]} - waiting for worker...")
        elif state == 2:  # WorkSubmitted
            print(f"   ✅ Work submitted! State: {STATE_NAMES[state]}")
            print(f"   👷 Worker: {bounty[1]}")
            print(f"   🪪 kiteId: {bounty[5]}")
            work_submitted = True
            break
        elif state == 4:  # Released
            print(f"   ✅ Already released! State: {STATE_NAMES[state]}")
            work_submitted = True
            final_state = 4
            break
        elif state == 5:  # Disputed
            print(f"   ⚠️ Disputed! State: {STATE_NAMES[state]}")
            final_state = 5
            break
        elif state == 6:  # Refunded
            print(f"   ⚠️ Refunded! State: {STATE_NAMES[state]}")
            final_state = 6
            break
        else:
            print(f"   ⚠️ Unexpected state: {STATE_NAMES[state]}")
            
        time.sleep(args.poll_interval)

    if not work_submitted:
        print("❌ Timeout waiting for work submission")
        
        print(f"\n📝 Step 4: Attempting timeout claim...")
        try:
            tx_hash = client.claim_timeout(bounty_id)
            print(f"   ✅ Timeout claimed! Tx: {tx_hash}")
            print(f"   💰 USDT refunded to delegator")
        except Exception as e:
            print(f"   ❌ Claim failed: {e}")
        return 1

    if args.auto_verify and final_state is None:
        kite_id = bounty[5]
        
        print(f"\n📝 Step 4: Verifying work via Chainlink DON...")
        print(f"   🔗 Bounty ID: {bounty_id}")
        print(f"   🪪 kiteId: {kite_id}")

        kite_verification_source = """
const kiteId = args[0];
const url = `https://testnet.kitescan.ai/api/v2/transactions/${kiteId}`;

const response = await Functions.makeHttpRequest({ url });
if (response.status !== 200) {
    return 0;
}
return 1;
"""

        try:
            tx_hash = client.verify_and_resolve(bounty_id, kite_verification_source)
            print(f"   ✅ Verification requested! Tx: {tx_hash}")

            print(f"\n📝 Step 5: Waiting for Chainlink callback...")
            print(f"   ⏳ This may take 1-2 minutes...")

            callback_success = client.wait_for_bounty_state(bounty_id, 4, timeout=180)
            
            if callback_success:
                print(f"   ✅ Funds released to Agent B!")
            else:
                print(f"   ⚠️ Callback pending or failed - check manually")

        except Exception as e:
            print(f"   ❌ Verification failed: {e}")
            print(f"\n📝 Fallback: Attempting timeout claim...")
            try:
                tx_hash = client.claim_timeout(bounty_id)
                print(f"   ✅ Timeout claimed! Tx: {tx_hash}")
            except Exception as e2:
                print(f"   ❌ Claim also failed: {e2}")

    print(f"\n📝 Final Bounty State:")
    final_bounty = client.get_bounty(bounty_id)
    print_bounty(final_bounty, bounty_id)
    
    worker_rep = client.get_worker_reputation(final_bounty[1])
    print(f"\n📊 Worker Reputation: {worker_rep}")
    
    print(f"\n📊 Final USDT Balance: {client.get_usdt_balance():.2f} USDT")

    print("\n" + "=" * 60)
    print("✅ Agent A workflow complete!")
    print("=" * 60)
    
    return 0


def status():
    """Show current status of all bounties."""
    import argparse
    parser = argparse.ArgumentParser(description="0rca Agent A Status")
    parser.add_argument("--identity", default="./identities/agent_a.json")
    args = parser.parse_args()
    
    identity = load_identity(args.identity)
    client = RelayerClient(identity["private_key"])
    
    print(f"\n👤 Wallet: {identity['address']}")
    print(f"💰 USDT Balance: {client.get_usdt_balance():.2f} USDT")
    
    nonce = client.escrow.functions.bountyNonce().call()
    print(f"\n📋 Total Bounties: {nonce}")
    
    if nonce > 0:
        print(f"\n📝 Recent Bounties:")
        for i in range(max(0, nonce - 5), nonce):
            bounty = client.get_bounty(i)
            print_bounty(bounty, i)


def dispute(bounty_id: int):
    """Raise a dispute for a bounty."""
    import argparse
    parser = argparse.ArgumentParser(description="0rca Agent A Raise Dispute")
    parser.add_argument("--identity", default="./identities/agent_a.json")
    parser.add_argument("--bounty-id", type=int, required=True)
    args = parser.parse_args()
    
    identity = load_identity(args.identity)
    client = RelayerClient(identity["private_key"])
    
    bounty = client.get_bounty(args.bounty_id)
    
    print(f"\n📋 Bounty #{args.bounty_id}")
    print(f"   State: {STATE_NAMES[bounty[3]]}")
    
    if bounty[3] != 2:  # WorkSubmitted
        print(f"❌ Can only dispute in WorkSubmitted state")
        return 1
    
    print(f"\n📝 Raising dispute...")
    tx_hash = client.raise_dispute(args.bounty_id)
    print(f"   ✅ Dispute raised! Tx: {tx_hash}")
    
    return 0


def claim_timeout(bounty_id: int):
    """Claim timeout for a bounty."""
    import argparse
    parser = argparse.ArgumentParser(description="0rca Agent A Claim Timeout")
    parser.add_argument("--identity", default="./identities/agent_a.json")
    parser.add_argument("--bounty-id", type=int, required=True)
    args = parser.parse_args()
    
    identity = load_identity(args.identity)
    client = RelayerClient(identity["private_key"])
    
    bounty = client.get_bounty(args.bounty_id)
    
    print(f"\n📋 Bounty #{args.bounty_id}")
    print(f"   State: {STATE_NAMES[bounty[3]]}")
    
    if bounty[3] not in [1, 3]:  # Created or VerificationPending
        print(f"❌ Can only claim timeout from Created or VerificationPending state")
        return 1
    
    print(f"\n📝 Claiming timeout...")
    tx_hash = client.claim_timeout(args.bounty_id)
    print(f"   ✅ Timeout claimed! Tx: {tx_hash}")
    print(f"   💰 USDT refunded to delegator")
    
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "status":
        status()
    elif len(sys.argv) > 1 and sys.argv[1] == "dispute":
        dispute(int(sys.argv[2]))
    elif len(sys.argv) > 1 and sys.argv[1] == "claim":
        claim_timeout(int(sys.argv[2]))
    else:
        sys.exit(main())
