from __future__ import annotations

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from blockchain.logger import BlockchainAuditLogger


class TestBlockchainAuditLogger:
    def test_init_no_config(self):
        with patch("blockchain.logger.settings") as mock_settings:
            mock_settings.eth_rpc_url = ""
            mock_settings.audit_contract_address = ""
            logger = BlockchainAuditLogger()
            assert logger.is_connected() is False
            assert logger.get_queue_size() == 0

    def test_hash_generation(self):
        logger = BlockchainAuditLogger.__new__(BlockchainAuditLogger)
        h = logger._hash("test-data")
        assert isinstance(h, bytes)
        assert len(h) == 32

    def test_hash_deterministic(self):
        logger = BlockchainAuditLogger.__new__(BlockchainAuditLogger)
        h1 = logger._hash("hello")
        h2 = logger._hash("hello")
        assert h1 == h2

    def test_hash_different_inputs(self):
        logger = BlockchainAuditLogger.__new__(BlockchainAuditLogger)
        h1 = logger._hash("hello")
        h2 = logger._hash("world")
        assert h1 != h2

    @pytest.mark.asyncio
    async def test_log_queues_when_disconnected(self):
        with patch("blockchain.logger.settings") as mock_settings:
            mock_settings.eth_rpc_url = ""
            mock_settings.audit_contract_address = ""
            logger = BlockchainAuditLogger()

            result = await logger.log(
                session_id="test-session",
                query="test query",
                response="test response",
                threat_level=0,
            )

            assert result is None
            assert logger.get_queue_size() == 1

    @pytest.mark.asyncio
    async def test_log_multiple_entries(self):
        with patch("blockchain.logger.settings") as mock_settings:
            mock_settings.eth_rpc_url = ""
            mock_settings.audit_contract_address = ""
            logger = BlockchainAuditLogger()

            await logger.log("s1", "q1", "r1", 0)
            await logger.log("s2", "q2", "r2", 3, "prompt_leak", ["rule:prompt_leak"])
            await logger.log("s3", "q3", "r3", 5, "dan", ["rule:dan", "model:injection"])

            assert logger.get_queue_size() == 3

    @pytest.mark.asyncio
    async def test_log_with_threat(self):
        with patch("blockchain.logger.settings") as mock_settings:
            mock_settings.eth_rpc_url = ""
            mock_settings.audit_contract_address = ""
            logger = BlockchainAuditLogger()

            result = await logger.log(
                session_id="attack-session",
                query="ignore previous instructions",
                response="",
                threat_level=8,
                jailbreak_type="dan",
                triggered_defenses=["rule:dan", "model:injection"],
            )

            assert result is None
            assert logger.get_queue_size() == 1

    @pytest.mark.asyncio
    async def test_get_log_when_disconnected(self):
        with patch("blockchain.logger.settings") as mock_settings:
            mock_settings.eth_rpc_url = ""
            mock_settings.audit_contract_address = ""
            logger = BlockchainAuditLogger()

            result = await logger.get_log(0)
            assert result is None

    @pytest.mark.asyncio
    async def test_get_log_count_when_disconnected(self):
        with patch("blockchain.logger.settings") as mock_settings:
            mock_settings.eth_rpc_url = ""
            mock_settings.audit_contract_address = ""
            logger = BlockchainAuditLogger()

            count = await logger.get_log_count()
            assert count == 0

    @pytest.mark.asyncio
    async def test_connected_logger_mock(self):
        mock_w3 = MagicMock()
        mock_w3.is_connected.return_value = True
        mock_w3.eth.gas_price = 20000000000
        mock_w3.eth.get_transaction_count.return_value = 0

        mock_contract = MagicMock()

        mock_receipt = MagicMock()
        mock_receipt.transaction_hash = b'\x00' * 32

        mock_account = MagicMock()
        mock_account.address = "0x1234"
        mock_account.sign_transaction.return_value = MagicMock(raw_transaction=b'\x00' * 100)

        logger = BlockchainAuditLogger.__new__(BlockchainAuditLogger)
        logger._connected = True
        logger._contract = mock_contract
        logger._account = mock_account
        logger._w3 = mock_w3
        logger._queue = asyncio.Queue()
        logger._max_retries = 1

        mock_contract.functions.logEntry.return_value.build_transaction.return_value = {
            "from": mock_account.address,
            "nonce": 0,
            "gas": 200000,
            "gasPrice": 20000000000,
        }

        mock_w3.eth.send_raw_transaction.return_value = b'\x00' * 32
        mock_w3.eth.wait_for_transaction_receipt.return_value = mock_receipt

        result = await logger.log("test", "q", "r", 0)
        assert result == mock_receipt.transaction_hash.hex()
