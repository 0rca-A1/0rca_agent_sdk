#!/usr/bin/env python3
"""
0rca Agent B (Worker) Demo

This script demonstrates the Worker workflow:
1. Load identity
2. Generate output / do work
3. Register output on Kite chain (get kiteId)
4. Submit work to escrow with kiteId
"""

import os
import sys
import time
import json
import argparse
import hashlib
import random

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from orca_agent_sdk.relayer_client import RelayerClient, load_identity
from orca_agent_sdk.kite_client import KiteClient, KiteInsufficientGasError


def simulate_ai_task(task: str) -> str:
    """Simulate an AI task - returns deterministic output based on task."""
    responses = [
        f"Analysis complete for '{task}'. The key insights are: 1) Market sentiment is bullish, 2) Technical indicators show strong momentum, 3) Risk assessment: moderate.",
        f"Summary of '{task}': Executive summary with actionable recommendations. Data processed: 1,247 records. Confidence level: 87%.",
        f"Research report for '{task}': Methodology: ML-based analysis. Results: Positive correlation found (0.73). Next steps recommended.",
        f"Content generated for '{task}': Quality score: 94/100. SEO optimization applied. Readability: Grade 8.",
        f"Code review for '{task}': 3 bugs found, 5 suggestions made. Security scan: passed. Performance: acceptable.",
    ]
    return random.choice(responses)


def main():
    parser = argparse.ArgumentParser(description="0rca Agent B (Worker)")
    parser.add_argument("--identity", default="./identities/agent_b.json", help="Path to agent identity")
    parser.add_argument("--bounty-id", type=int, default=None, help="Bounty ID to submit work for")
    parser.add_argument("--task", default="AI Analysis Task", help="Task description")
    parser.add_argument("--poll-interval", type=int, default=5, help="Poll interval in seconds")
    parser.add_argument("--timeout", type=int, default=60, help="Timeout in seconds")
    args = parser.parse_args()

    print("\n" + "=" * 60)
    print("  👷 0rca Agent B (Worker)")
    print("=" * 60)

    identity = load_identity(args.identity)
    client = RelayerClient(identity["private_key"])

    print(f"\n👤 Wallet: {identity['address']}")
    print(f"💰 USDT Balance: {client.get_usdt_balance():.2f} USDT")

    print(f"\n📝 Step 1: Looking for available bounties...")
    
    if args.bounty_id is None:
        bounty_id = client.escrow.functions.bountyNonce().call() - 1
        if bounty_id < 0:
            print(f"   ❌ No bounties available. Run Agent A first.")
            return 1
        print(f"   📋 Using latest bounty: {bounty_id}")
    else:
        bounty_id = args.bounty_id

    bounty = client.get_bounty(bounty_id)
    state_names = ["None", "Created", "WorkSubmitted", "VerificationPending", "Released", "Disputed", "Refunded"]
    
    print(f"\n📋 Bounty #{bounty_id} Info:")
    print(f"   State: {state_names[bounty[3]]}")
    print(f"   Amount: {bounty[2] / 1e6:.2f} USDT")
    print(f"   Task: {bounty[4]}")
    print(f"   Delegator: {bounty[0]}")
    
    if bounty[3] != 1:  # Created
        print(f"   ⚠️ Bounty not in Created state - cannot submit work")
        if bounty[3] == 2:
            print(f"   Already submitted!")
        return 1

    print(f"\n📝 Step 2: Executing AI task...")
    output = simulate_ai_task(args.task)
    print(f"   ✅ Task completed: {output[:60]}...")
    output_hash = hashlib.sha256(output.encode()).hexdigest()
    print(f"   🔐 Output Hash: {output_hash[:16]}...")

    kite_client = KiteClient(identity["private_key"])

    print(f"\n📝 Step 3: Registering output on Kite chain...")
    print(f"   🌐 Kite RPC: {os.getenv('KITE_RPC_URL', 'https://rpc-testnet.gokite.ai')}")
    
    gkite_balance = kite_client.get_gkite_balance()
    print(f"   💰 GKITE Balance: {gkite_balance / 1e18:.4f} GKITE")
    
    if gkite_balance == 0:
        print(f"   ⚠️ Agent B has 0 GKITE - attempting anyway (will fail)")

    try:
        kite_id = kite_client.register_output(bounty_id, output)
        print(f"   ✅ kiteId: {kite_id}")
        
    except KiteInsufficientGasError as e:
        print(f"   ❌ {e}")
        print(f"   💡 Fund wallet at: https://faucet.gokite.ai (Chain ID: 2368)")
        print(f"   📝 Using placeholder kiteId for demo...")
        kite_id = "0x" + "a" * 64
        print(f"   ⚠️ kiteId (placeholder): {kite_id}")

    print(f"\n📝 Step 4: Submitting work to escrow...")
    print(f"   📋 Bounty ID: {bounty_id}")
    print(f"   🪪 kiteId: {kite_id}")

    try:
        tx_hash = client.submit_work(bounty_id, kite_id)
        print(f"   ✅ Work submitted! Tx: {tx_hash}")
    except Exception as e:
        print(f"   ❌ Submit failed: {e}")
        return 1

    print(f"\n📝 Step 5: Waiting for verification...")
    print(f"   ⏳ Polling every {args.poll_interval}s for up to {args.timeout}s...")

    start_time = time.time()
    while time.time() - start_time < args.timeout:
        bounty = client.get_bounty(bounty_id)
        state = bounty[3]
        
        if state == 2:  # WorkSubmitted
            print(f"   ⏳ [{int(time.time() - start_time)}s] Waiting for verification...")
        elif state == 3:  # VerificationPending
            print(f"   🔄 [{int(time.time() - start_time)}s] Verification in progress...")
        elif state == 4:  # Released
            print(f"   ✅ Funds released to Worker!")
            break
        elif state == 5:  # Disputed
            print(f"   ⚠️ Bounty disputed!")
            break
        elif state == 6:  # Refunded
            print(f"   ⚠️ Bounty refunded (kiteId invalid)")
            break
            
        time.sleep(args.poll_interval)

    print(f"\n📋 Final Bounty State:")
    final_bounty = client.get_bounty(bounty_id)
    print(f"   State: {state_names[final_bounty[3]]}")
    print(f"   Worker: {final_bounty[1]}")
    print(f"   kiteId: {final_bounty[5]}")
    
    worker_rep = client.get_worker_reputation(final_bounty[1])
    print(f"   Worker Reputation: {worker_rep}")
    
    print(f"\n📊 Final USDT Balance: {client.get_usdt_balance():.2f} USDT")

    print("\n" + "=" * 60)
    print("✅ Agent B workflow complete!")
    print("=" * 60)
    
    return 0


def status():
    """Show current status."""
    import argparse
    parser = argparse.ArgumentParser(description="0rca Agent B Status")
    parser.add_argument("--identity", default="./identities/agent_b.json")
    args = parser.parse_args()
    
    identity = load_identity(args.identity)
    client = RelayerClient(identity["private_key"])
    kite_client = KiteClient(identity["private_key"])
    
    print(f"\n👤 Wallet: {identity['address']}")
    print(f"💰 USDT Balance: {client.get_usdt_balance():.2f} USDT")
    
    gkite_balance = kite_client.get_gkite_balance()
    print(f"💰 GKITE Balance: {gkite_balance / 1e18:.4f} GKITE")
    
    nonce = client.escrow.functions.bountyNonce().call()
    print(f"\n📋 Total Bounties: {nonce}")
    
    if nonce > 0:
        print(f"\n📝 All Bounties:")
        state_names = ["None", "Created", "WorkSubmitted", "VerificationPending", "Released", "Disputed", "Refunded"]
        for i in range(nonce):
            bounty = client.get_bounty(i)
            print(f"   #{i}: {state_names[bounty[3]]} | {bounty[2]/1e6:.2f} USDT | {bounty[1][:10]}..." if bounty[1] != "0x0000000000000000000000000000000000000000" else f"   #{i}: {state_names[bounty[3]]} | {bounty[2]/1e6:.2f} USDT | (no worker)")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "status":
        status()
    else:
        sys.exit(main())
