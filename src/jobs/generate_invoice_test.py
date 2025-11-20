from unittest.mock import MagicMock
from unittest.mock import patch
from uuid import uuid4

import pytest

from src.jobs.generate_invoice import GenerateInvoice


@pytest.mark.asyncio
async def test_missing_shipment_id_logs_error() -> None:
    job = GenerateInvoice()
    with patch("src.jobs.generate_invoice.logger") as logger_mock:
        await job.run({})
        logger_mock.error.assert_called_once_with("GenerateInvoice job missing shipment_id")


@pytest.mark.asyncio
async def test_shipment_not_found_logs_warning() -> None:
    job = GenerateInvoice()
    mock_session = MagicMock()
    mock_session.__enter__.return_value = mock_session
    mock_session.query.return_value.filter.return_value.one_or_none.return_value = None

    with patch("src.jobs.generate_invoice.session_scope", return_value=mock_session), patch(
        "src.jobs.generate_invoice.logger"
    ) as logger_mock:
        payload = {"shipment_id": str(uuid4())}
        await job.run(payload)

        logger_mock.warning.assert_called()
        assert "Shipment not found" in str(logger_mock.warning.call_args)


@pytest.mark.asyncio
async def test_shipment_not_finalized_skips_invoice() -> None:
    job = GenerateInvoice()
    shipment_mock = MagicMock()
    shipment_mock.id = uuid4()
    shipment_mock.reference_number = "REF123"
    shipment_mock.is_finalized = False

    mock_session = MagicMock()
    mock_session.__enter__.return_value = mock_session
    mock_session.query.return_value.filter.return_value.one_or_none.return_value = shipment_mock

    with patch("src.jobs.generate_invoice.session_scope", return_value=mock_session), patch(
        "src.jobs.generate_invoice.logger"
    ) as logger_mock:
        payload = {"shipment_id": str(shipment_mock.id)}
        await job.run(payload)
        logger_mock.warning.assert_called()
        assert "is not finalized yet" in str(logger_mock.warning.call_args)


@pytest.mark.asyncio
async def test_shipment_without_base_rate_skips_invoice() -> None:
    job = GenerateInvoice()

    shipment_mock = MagicMock()
    shipment_mock.id = uuid4()
    shipment_mock.reference_number = "REF123"
    shipment_mock.is_finalized = True
    shipment_mock.base_rate = None

    mock_session = MagicMock()
    mock_session.__enter__.return_value = mock_session
    mock_session.query.return_value.filter.return_value.one_or_none.return_value = shipment_mock

    with patch("src.jobs.generate_invoice.session_scope", return_value=mock_session), patch(
        "src.jobs.generate_invoice.logger"
    ) as logger_mock:
        payload = {"shipment_id": str(shipment_mock.id)}

        await job.run(payload)

        logger_mock.warning.assert_called()
        assert "has no base_rate" in str(logger_mock.warning.call_args)


@pytest.mark.asyncio
async def test_shipper_not_found_logs_warning() -> None:
    job = GenerateInvoice()

    shipment_mock = MagicMock()
    shipment_mock.id = uuid4()
    shipment_mock.reference_number = "REF123"
    shipment_mock.is_finalized = True

    mock_session = MagicMock()
    mock_session.__enter__.return_value = mock_session
    mock_session.query.return_value.filter.side_effect = [
        MagicMock(one_or_none=MagicMock(return_value=shipment_mock)),
        MagicMock(one_or_none=MagicMock(return_value=None)),
    ]

    with patch("src.jobs.generate_invoice.session_scope", return_value=mock_session), patch(
        "src.jobs.generate_invoice.logger"
    ) as logger_mock:
        payload = {"shipment_id": str(shipment_mock.id)}
        await job.run(payload)
        logger_mock.warning.assert_called()
        assert "Shipper not found" in str(logger_mock.warning.call_args)


@pytest.mark.asyncio
async def test_generate_invoice_success() -> None:
    job = GenerateInvoice()

    shipment_mock = MagicMock()
    shipment_mock.id = uuid4()
    shipment_mock.reference_number = "REF123"
    shipment_mock.is_finalized = True
    shipment_mock.base_rate = 4200
    shipment_mock.created_at.strftime.return_value = "2025-11-18"
    shipment_mock.pickup_date.strftime.return_value = "2025-11-18"
    shipment_mock.delivery_date.strftime.return_value = "2025-11-19"
    shipment_mock.truck_type = 1
    shipment_mock.shipment_details.containers = []

    shipper_mock = MagicMock()
    shipper_mock.first_name = "John"
    shipper_mock.last_name = "Doe"
    shipper_mock.email = "john@example.com"
    shipper_mock.company_name = "Company"
    shipper_mock.company_address = "Address"
    shipper_mock.phone_number = "123456"

    mock_session = MagicMock()
    mock_session.__enter__.return_value = mock_session
    mock_session.query.return_value.filter.side_effect = [
        MagicMock(one_or_none=MagicMock(return_value=shipment_mock)),
        MagicMock(one_or_none=MagicMock(return_value=shipper_mock)),
    ]

    with patch("src.jobs.generate_invoice.session_scope", return_value=mock_session), patch(
        "src.jobs.generate_invoice.PDFGenerator"
    ) as PDFMock, patch("src.jobs.generate_invoice.send_email") as send_email_mock, patch(
        "src.jobs.generate_invoice.logger"
    ) as logger_mock:

        pdf_instance = PDFMock.return_value
        pdf_instance.generate_pdf.return_value = b"%PDF-1.4 mock pdf bytes"

        payload = {"shipment_id": str(shipment_mock.id)}
        await job.run(payload)

        PDFMock.assert_called_once_with(doc_type="invoice")
        pdf_instance.generate_pdf.assert_called_once()
        send_email_mock.assert_called_once()
        logger_mock.info.assert_called_with("Invoice sent successfully for shipment %s", shipment_mock.reference_number)


@pytest.mark.asyncio
async def test_generate_invoice_raises_exception_logs_exception() -> None:
    job = GenerateInvoice()

    shipment_mock = MagicMock()
    shipment_mock.id = uuid4()
    shipment_mock.reference_number = "REF123"
    shipment_mock.is_finalized = True
    shipment_mock.created_at.strftime.side_effect = Exception("date error")

    mock_session = MagicMock()
    mock_session.__enter__.return_value = mock_session
    mock_session.query.return_value.filter.side_effect = [
        MagicMock(one_or_none=MagicMock(return_value=shipment_mock)),
    ]

    with patch("src.jobs.generate_invoice.session_scope", return_value=mock_session), patch(
        "src.jobs.generate_invoice.logger"
    ) as logger_mock:
        payload = {"shipment_id": str(shipment_mock.id)}
        with pytest.raises(Exception):
            await job.run(payload)
        logger_mock.exception.assert_called_once()
