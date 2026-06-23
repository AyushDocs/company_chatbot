#!/usr/bin/env bash
set -euo pipefail

echo "Deploying AuditLog contract via Foundry..."
cd "$(dirname "$0")/../foundry_project"

if [ ! -f "$HOME/.foundry/bin/forge" ]; then
    echo "Error: Foundry (forge) not found. Install at https://book.getfoundry.sh/"
    exit 1
fi

# Install forge-std if missing
if [ ! -d "lib/forge-std" ]; then
    forge install foundry-rs/forge-std --no-git
fi

# Build
forge build

# Deploy (requires PRIVATE_KEY and ETH_RPC_URL in env)
forge script script/Deploy.s.sol \
    --rpc-url "${ETH_RPC_URL:-http://localhost:8545}" \
    --private-key "${PRIVATE_KEY:-}" \
    --broadcast

echo "Deployment complete. Update AUDIT_CONTRACT_ADDRESS in .env"
