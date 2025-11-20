from datetime import datetime
from unittest.mock import MagicMock
from unittest.mock import patch
from uuid import uuid4

import pytest

from src.jobs.generate_receipt import GenerateReceipt


@pytest.mark.asyncio
async def test_missing_shipment_id_logs_error() -> None:
    job = GenerateReceipt()

    with patch("src.jobs.generate_receipt.logger") as logger_mock:
        await job.run({})
        logger_mock.error.assert_called_once_with("GenerateReceipt job missing shipment_id")


@pytest.mark.asyncio
async def test_shipment_not_found_logs_warning() -> None:
    job = GenerateReceipt()
    mock_sess = MagicMock()
    mock_sess.__enter__.return_value = mock_sess
    mock_sess.query.return_value.filter.return_value.one_or_none.return_value = None

    with patch("src.jobs.generate_receipt.session_scope", return_value=mock_sess), patch(
        "src.jobs.generate_receipt.logger"
    ) as logger_mock:

        await job.run({"shipment_id": str(uuid4())})
        logger_mock.warning.assert_called()
        assert "Shipment not found" in str(logger_mock.warning.call_args)


@pytest.mark.asyncio
async def test_shipment_not_paid_skips() -> None:
    job = GenerateReceipt()

    shipment_mock = MagicMock()
    shipment_mock.id = uuid4()
    shipment_mock.reference_number = "REF-001"
    shipment_mock.is_paid = False

    mock_sess = MagicMock()
    mock_sess.__enter__.return_value = mock_sess
    mock_sess.query.return_value.filter.return_value.one_or_none.return_value = shipment_mock

    with patch("src.jobs.generate_receipt.session_scope", return_value=mock_sess), patch(
        "src.jobs.generate_receipt.logger"
    ) as logger_mock:

        await job.run({"shipment_id": str(shipment_mock.id)})
        logger_mock.warning.assert_called()
        assert "is not payed yet" in str(logger_mock.warning.call_args)


@pytest.mark.asyncio
async def test_shipper_not_found() -> None:
    job = GenerateReceipt()

    shipment_mock = MagicMock()
    shipment_mock.id = uuid4()
    shipment_mock.reference_number = "REF-002"
    shipment_mock.is_paid = True

    mock_sess = MagicMock()
    mock_sess.__enter__.return_value = mock_sess

    mock_sess.query.return_value.filter.return_value.one_or_none.side_effect = [
        shipment_mock,
        None,
    ]

    with patch("src.jobs.generate_receipt.session_scope", return_value=mock_sess), patch(
        "src.jobs.generate_receipt.logger"
    ) as logger_mock:

        await job.run({"shipment_id": str(shipment_mock.id)})
        logger_mock.warning.assert_called()
        assert "Shipper not found" in str(logger_mock.warning.call_args)


@pytest.mark.asyncio
async def test_payment_not_found() -> None:
    job = GenerateReceipt()

    shipment_mock = MagicMock()
    shipment_mock.id = uuid4()
    shipment_mock.reference_number = "REF-003"
    shipment_mock.is_paid = True
    shipment_mock.shipper_id = uuid4()

    shipper_mock = MagicMock()

    mock_sess = MagicMock()
    mock_sess.__enter__.return_value = mock_sess

    mock_payment_query = MagicMock()
    mock_payment_query.order_by.return_value.one_or_none.return_value = None

    mock_sess.query.return_value.filter.side_effect = [
        shipment_mock,
        shipper_mock,
        mock_payment_query,
    ]

    with patch("src.jobs.generate_receipt.session_scope", return_value=mock_sess), patch(
        "src.jobs.generate_receipt.logger"
    ) as logger_mock:

        await job.run({"shipment_id": str(shipment_mock.id)})
        logger_mock.warning.assert_called()
        assert "Telebirr payment not found" in str(logger_mock.warning.call_args)


@pytest.mark.asyncio
async def test_success_receipt_generation() -> None:
    job = GenerateReceipt()

    shipment_mock = MagicMock()
    shipment_mock.id = uuid4()
    shipment_mock.reference_number = "REF-004"
    shipment_mock.is_paid = True
    shipment_mock.shipper_id = uuid4()
    shipment_mock.pickup_facility.address = "Addis Ababa"
    shipment_mock.delivery_facility.address = "Adama"

    shipper_mock = MagicMock()
    shipper_mock.first_name = "John"
    shipper_mock.last_name = "Doe"
    shipper_mock.company_name = "Acme Inc"
    shipper_mock.company_address = "Addis"
    shipper_mock.email = "john@example.com"
    shipper_mock.phone_number = "0911222333"

    payment_mock = MagicMock()
    payment_mock.total_amount = 1000
    payment_mock.trade_status = "Completed"
    payment_mock.created_at = datetime.now()

    mock_sess = MagicMock()
    mock_sess.__enter__.return_value = mock_sess

    mock_sess.query.return_value.filter.return_value.one_or_none.side_effect = [
        shipment_mock,
        shipper_mock,
        payment_mock,
    ]

    with patch("src.jobs.generate_receipt.session_scope", return_value=mock_sess), patch(
        "src.jobs.generate_receipt.PDFGenerator"
    ) as PDFMock, patch("src.jobs.generate_receipt.send_email") as email_mock, patch(
        "src.jobs.generate_receipt.logger"
    ) as logger_mock:

        pdf_instance = PDFMock.return_value
        pdf_instance.generate_pdf.return_value = b"pdf-bytes"

        await job.run({"shipment_id": str(shipment_mock.id)})

        PDFMock.assert_called_once_with(doc_type="receipt")
        pdf_instance.generate_pdf.assert_called_once()
        email_mock.assert_called_once()
        logger_mock.info.assert_called_with("Receipt sent successfully for shipment %s", "REF-004")


@pytest.mark.asyncio
async def test_job_exception_logged_and_raised() -> None:
    job = GenerateReceipt()

    mock_sess = MagicMock()
    mock_sess.__enter__.return_value = mock_sess

    mock_sess.query.return_value.filter.return_value.one_or_none.side_effect = Exception("DB Error")

    with patch("src.jobs.generate_receipt.session_scope", return_value=mock_sess), patch(
        "src.jobs.generate_receipt.logger"
    ) as logger_mock:

        with pytest.raises(Exception):
            await job.run({"shipment_id": str(uuid4())})

        logger_mock.exception.assert_called()
