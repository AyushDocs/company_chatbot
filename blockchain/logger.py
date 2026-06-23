from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from typing import Any

from core.config import settings

logger = logging.getLogger(__name__)


class BlockchainAuditLogger:
    def __init__(self) -> None:
        self._connected = False
        self._contract = None
        self._account = None
        self._w3 = None
        self._queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._retry_delay = 1.0
        self._max_retries = 3
        self._setup_connection()

    def _setup_connection(self) -> None:
        if not settings.eth_rpc_url or not settings.audit_contract_address:
            logger.warning("Blockchain audit logging disabled: missing config")
            return

        try:
            from web3 import Web3

            self._w3 = Web3(Web3.HTTPProvider(settings.eth_rpc_url))
            if not self._w3.is_connected():
                logger.warning("Blockchain not connected, logging will be queued")
                return

            if settings.ethereum_private_key:
                self._account = self._w3.eth.account.from_key(settings.ethereum_private_key)

            if settings.audit_contract_address:
                self._contract = self._w3.eth.contract(
                    address=Web3.to_checksum_address(settings.audit_contract_address),
                    abi=self._get_abi(),
                )

            self._connected = True
            logger.info("Blockchain audit logger connected")
        except Exception as e:
            logger.warning(f"Blockchain setup failed: {e}")

    def _get_abi(self) -> list[dict]:
        return [
            {
                "inputs": [
                    {"internalType": "bytes32", "name": "_sessionId", "type": "bytes32"},
                    {"internalType": "bytes32", "name": "_queryHash", "type": "bytes32"},
                    {"internalType": "bytes32", "name": "_responseHash", "type": "bytes32"},
                    {"internalType": "uint8", "name": "_threatLevel", "type": "uint8"},
                    {"internalType": "string", "name": "_jailbreakType", "type": "string"},
                    {"internalType": "string", "name": "_triggeredDefenses", "type": "string"},
                ],
                "name": "logEntry",
                "outputs": [{"internalType": "uint256", "name": "", "type": "uint256"}],
                "stateMutability": "nonpayable",
                "type": "function",
            },
            {
                "inputs": [{"internalType": "uint256", "name": "index", "type": "uint256"}],
                "name": "getLog",
                "outputs": [{"internalType": "tuple", "components": [
                    {"internalType": "bytes32", "name": "sessionId", "type": "bytes32"},
                    {"internalType": "address", "name": "user", "type": "address"},
                    {"internalType": "bytes32", "name": "queryHash", "type": "bytes32"},
                    {"internalType": "bytes32", "name": "responseHash", "type": "bytes32"},
                    {"internalType": "uint8", "name": "threatLevel", "type": "uint8"},
                    {"internalType": "string", "name": "jailbreakType", "type": "string"},
                    {"internalType": "string", "name": "triggeredDefenses", "type": "string"},
                    {"internalType": "uint256", "name": "timestamp", "type": "uint256"},
                ], "type": "tuple"}],
                "stateMutability": "view",
                "type": "function",
            },
            {
                "inputs": [],
                "name": "getLogCount",
                "outputs": [{"internalType": "uint256", "name": "", "type": "uint256"}],
                "stateMutability": "view",
                "type": "function",
            },
        ]

    @staticmethod
    def _hash(value: str) -> bytes:
        return bytes.fromhex(hashlib.sha256(value.encode()).hexdigest()[:64])

    async def log(
        self,
        session_id: str,
        query: str,
        response: str,
        threat_level: int = 0,
        jailbreak_type: str = "",
        triggered_defenses: list[str] | None = None,
    ) -> str | None:
        entry = {
            "session_id": session_id,
            "query": query,
            "response": response,
            "threat_level": threat_level,
            "jailbreak_type": jailbreak_type,
            "triggered_defenses": triggered_defenses or [],
            "timestamp": time.time(),
        }

        await self._queue.put(entry)

        if self._connected and self._contract and self._account:
            return await self._send_to_blockchain(entry)

        logger.info(f"Audit entry queued (blockchain unavailable): {session_id[:8]}...")
        return None

    async def _send_to_blockchain(self, entry: dict[str, Any]) -> str | None:
        for attempt in range(self._max_retries):
            try:
                tx = self._contract.functions.logEntry(
                    self._hash(entry["session_id"]),
                    self._hash(entry["query"]),
                    self._hash(entry["response"]),
                    entry["threat_level"],
                    entry["jailbreak_type"],
                    json.dumps(entry["triggered_defenses"]),
                ).build_transaction({
                    "from": self._account.address,
                    "nonce": self._w3.eth.get_transaction_count(self._account.address),
                    "gas": 200000,
                    "gasPrice": self._w3.eth.gas_price,
                })

                signed = self._account.sign_transaction(tx)
                tx_hash = self._w3.eth.send_raw_transaction(signed.raw_transaction)
                receipt = self._w3.eth.wait_for_transaction_receipt(tx_hash)

                logger.info(f"Audit logged to blockchain: {receipt.transaction_hash.hex()}")
                return receipt.transaction_hash.hex()

            except Exception as e:
                logger.warning(f"Blockchain log attempt {attempt + 1} failed: {e}")
                if attempt < self._max_retries - 1:
                    await asyncio.sleep(self._retry_delay * (attempt + 1))

        logger.error("Failed to log to blockchain after max retries")
        return None

    async def get_log(self, index: int) -> dict[str, Any] | None:
        if not self._connected or not self._contract:
            return None

        try:
            entry = self._contract.functions.getLog(index).call()
            return {
                "session_id": entry[0].hex(),
                "user": entry[1],
                "query_hash": entry[2].hex(),
                "response_hash": entry[3].hex(),
                "threat_level": entry[4],
                "jailbreak_type": entry[5],
                "triggered_defenses": entry[6],
                "timestamp": entry[7],
            }
        except Exception as e:
            logger.error(f"Failed to get log {index}: {e}")
            return None

    async def get_log_count(self) -> int:
        if not self._connected or not self._contract:
            return 0

        try:
            return self._contract.functions.getLogCount().call()
        except Exception as e:
            logger.error(f"Failed to get log count: {e}")
            return 0

    def is_connected(self) -> bool:
        return self._connected

    def get_queue_size(self) -> int:
        return self._queue.qsize()


blockchain_logger = BlockchainAuditLogger()
