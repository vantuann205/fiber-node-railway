#!/usr/bin/env bash
set -euo pipefail

DATA_DIR="${FIBER_DATA_DIR:-/data}"
mkdir -p "$DATA_DIR/ckb" "$DATA_DIR/store"

if [ ! -f "$DATA_DIR/ckb/key" ]; then
  if [ -n "${FIBER_SECRET_KEY_HEX:-}" ]; then
    printf '%s' "$FIBER_SECRET_KEY_HEX" > "$DATA_DIR/ckb/key"
  else
    openssl rand -hex 32 > "$DATA_DIR/ckb/key"
  fi
  chmod 600 "$DATA_DIR/ckb/key"
fi

export FIBER_SECRET_KEY_PASSWORD="${FIBER_SECRET_KEY_PASSWORD:-}"

cp /app/config.testnet.yml "$DATA_DIR/config.yml"

RPC_PORT="${PORT:-8227}"
sed -i "s|listening_addr: \"127.0.0.1:8227\"|listening_addr: \"0.0.0.0:${RPC_PORT}\"|" "$DATA_DIR/config.yml"

if [ -n "${CKB_RPC_URL:-}" ]; then
  sed -i "s|rpc_url: \"https://testnet.ckbapp.dev/\"|rpc_url: \"${CKB_RPC_URL}\"|" "$DATA_DIR/config.yml"
fi

if [ -n "${FIBER_ANNOUNCED_NODE_NAME:-}" ]; then
  sed -i "s|# announced_node_name: \"my-fiber-node\"|announced_node_name: \"${FIBER_ANNOUNCED_NODE_NAME}\"|" "$DATA_DIR/config.yml"
fi

exec fnn -c "$DATA_DIR/config.yml" -d "$DATA_DIR"
