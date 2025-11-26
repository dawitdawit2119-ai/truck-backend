from unittest.mock import MagicMock
from unittest.mock import patch
from uuid import uuid4

import pytest

from src.jobs.verify_bol_docs import VerifyBolDocs


@pytest.mark.asyncio
async def test_missing_payload_logs_error() -> None:
    job = VerifyBolDocs()

    with patch("src.jobs.verify_bol_docs.logger") as logger_mock:
        await job.run({})
        logger_mock.error.assert_called_once()
        assert "missing required payload" in str(logger_mock.error.call_args)


@pytest.mark.asyncio
async def test_invalid_shipment_id_logs_error() -> None:
    job = VerifyBolDocs()

    with patch("src.jobs.verify_bol_docs.logger") as logger_mock:
        await job.run({"shipment_id": "invalid-uuid", "bol_key": "test.pdf"})
        logger_mock.error.assert_called_once()
        assert "invalid shipment_id" in str(logger_mock.error.call_args)


@pytest.mark.asyncio
async def test_shipment_not_found_logs_error() -> None:
    job = VerifyBolDocs()

    mock_sess = MagicMock()
    mock_sess.__enter__.return_value = mock_sess
    mock_sess.query.return_value.filter.return_value.one_or_none.return_value = None

    with patch("src.jobs.verify_bol_docs.session_scope", return_value=mock_sess), patch(
        "src.jobs.verify_bol_docs.logger"
    ) as logger_mock, patch("src.jobs.verify_bol_docs.s3.client"):
        await job.run({"shipment_id": str(uuid4()), "bol_key": "bol.pdf"})
        logger_mock.error.assert_called()
        assert "Shipment not found" in str(logger_mock.error.call_args)


@pytest.mark.asyncio
async def test_s3_fetch_failure_logs_exception() -> None:
    job = VerifyBolDocs()
    shipment_id = uuid4()

    # Mock shipment exists
    mock_sess = MagicMock()
    mock_sess.__enter__.return_value = mock_sess
    mock_sess.query.return_value.filter.return_value.one_or_none.return_value = MagicMock()

    # Mock S3 raising exception
    mock_s3 = MagicMock()
    mock_s3.get_object_with_metadata.side_effect = Exception("S3 error")

    with patch("src.jobs.verify_bol_docs.session_scope", return_value=mock_sess), patch(
        "src.jobs.verify_bol_docs.s3.client", return_value=mock_s3
    ), patch("src.jobs.verify_bol_docs.logger") as logger_mock:

        await job.run({"shipment_id": str(shipment_id), "bol_key": "bol.pdf"})
        logger_mock.exception.assert_called()
        assert "Unable to fetch BOL" in str(logger_mock.exception.call_args)


@pytest.mark.asyncio
async def test_bol_extraction_failure_logs_warning() -> None:
    job = VerifyBolDocs()
    shipment_id = uuid4()

    # Mock shipment exists
    mock_sess = MagicMock()
    mock_sess.__enter__.return_value = mock_sess
    mock_sess.query.return_value.filter.return_value.one_or_none.return_value = MagicMock()

    # Mock S3 returning file bytes + MIME
    mock_s3 = MagicMock()
    mock_s3.get_object_with_metadata.return_value = (b"pdf-bytes", "application/pdf")

    # Mock extraction failure
    with patch("src.jobs.verify_bol_docs.session_scope", return_value=mock_sess), patch(
        "src.jobs.verify_bol_docs.s3.client", return_value=mock_s3
    ), patch("src.jobs.verify_bol_docs.extract_bol_fields_safe", return_value=({}, False, "OCR failed")), patch(
        "src.jobs.verify_bol_docs.logger"
    ) as logger_mock:

        await job.run({"shipment_id": str(shipment_id), "bol_key": "bol.pdf"})
        logger_mock.warning.assert_called()
        assert "BOL extraction failed" in str(logger_mock.warning.call_args)


@pytest.mark.asyncio
async def test_successful_bol_extraction_logs_info() -> None:
    job = VerifyBolDocs()
    shipment_id = uuid4()

    # Mock shipment exists
    mock_sess = MagicMock()
    mock_sess.__enter__.return_value = mock_sess
    mock_sess.query.return_value.filter.return_value.one_or_none.return_value = MagicMock()

    # Mock S3 returns data
    mock_s3 = MagicMock()
    mock_s3.get_object_with_metadata.return_value = (b"pdf-bytes", "application/pdf")

    # Mock successful extraction
    extracted_fields = {"shipper_name": ["John Doe"]}

    with patch("src.jobs.verify_bol_docs.session_scope", return_value=mock_sess), patch(
        "src.jobs.verify_bol_docs.s3.client", return_value=mock_s3
    ), patch("src.jobs.verify_bol_docs.extract_bol_fields_safe", return_value=(extracted_fields, True, None)), patch(
        "src.jobs.verify_bol_docs.logger"
    ) as logger_mock:

        await job.run({"shipment_id": str(shipment_id), "bol_key": "bol.pdf"})
        logger_mock.info.assert_called()
        assert "BOL fields extracted successfully" in str(logger_mock.info.call_args)
