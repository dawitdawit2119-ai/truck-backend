from __future__ import annotations

from datetime import datetime
from typing import Any
from typing import Dict
from typing import List
from typing import Optional

from fpdf import FPDF


class PDFGenerator(FPDF):
    def __init__(self, doc_type: str = "invoice") -> None:
        super().__init__(format="A4")
        self.doc_type: str = doc_type.lower()
        self.set_auto_page_break(auto=True, margin=15)

    # ------------------------------------------------------
    # HEADER
    # ------------------------------------------------------
    def _header(self, data: Dict[str, Any]) -> None:
        logo: Optional[str] = data.get("logo_path")
        if logo:
            try:
                self.image(logo, x=10, y=8, w=40)
            except Exception:
                pass

        self.set_font("Helvetica", "B", 20)
        title: str = "INVOICE" if self.doc_type == "invoice" else "PAYMENT RECEIPT"
        self.cell(0, 10, title, ln=True, align="C")

        self.ln(3)
        self.set_font("Helvetica", size=12)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(5)

    # ------------------------------------------------------
    # INFO SECTION
    # ------------------------------------------------------
    def _add_invoice_info(self, data: Dict[str, Any]) -> None:
        now: str = datetime.utcnow().strftime("%Y-%m-%d")

        if self.doc_type == "invoice":
            self.cell(0, 6, f"Invoice #: {data.get('invoice_number', '')}", ln=True)
            self.cell(0, 6, f"Invoice Date: {data.get('invoice_date', now)}", ln=True)
            self.cell(0, 6, f"Shipment Ref #: {data.get('shipment_ref', '')}", ln=True)
        else:
            self.cell(0, 6, f"Receipt #: {data.get('receipt_number', '')}", ln=True)
            self.cell(0, 6, f"Receipt Date: {data.get('receipt_date', now)}", ln=True)
            self.cell(0, 6, f"Payment Ref #: {data.get('payment_ref', '')}", ln=True)
            self.cell(0, 6, f"Shipment Ref #: {data.get('shipment_ref', '')}", ln=True)

        self.ln(5)

    # ------------------------------------------------------
    # SHIPPER
    # ------------------------------------------------------
    def _add_shipper_info(self, shipper: Dict[str, Any]) -> None:
        self.set_font("Helvetica", "B", 14)
        title: str = "BILL TO:" if self.doc_type == "invoice" else "PAID BY:"
        self.cell(0, 8, title, ln=True)

        self.set_font("Helvetica", size=12)
        fields = [
            ("full_name", "Shipper Name"),
            ("company_name", "Company"),
            ("email", "Email"),
            ("address", "Address"),
            ("phone", "Phone"),
        ]

        for field, label in fields:
            value = shipper.get(field)
            if value:
                self.cell(0, 6, f"{label}: {value}", ln=True)

        self.ln(5)

    # ------------------------------------------------------
    # PAYMENT DETAILS
    # ------------------------------------------------------
    def _add_payment_details(self, data: Dict[str, Any]) -> None:
        if self.doc_type != "receipt":
            return

        self.set_font("Helvetica", "B", 14)
        self.cell(0, 8, "PAYMENT DETAILS:", ln=True)

        self.set_font("Helvetica", size=12)
        now: str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

        self.cell(0, 6, f"Amount Paid: {data.get('amount_paid', 0):,.2f} ETB", ln=True)
        self.cell(0, 6, f"Payment Method: {data.get('payment_method', 'N/A')}", ln=True)
        self.cell(0, 6, f"Payment Date: {data.get('payment_date', now)}", ln=True)

        self.ln(5)

    # ------------------------------------------------------
    # SHIPMENT DETAILS
    # ------------------------------------------------------
    def _add_shipment_details(self, shipment: Dict[str, Any]) -> None:
        self.set_font("Helvetica", "B", 14)
        self.cell(0, 8, "SHIPMENT DETAILS:", ln=True)

        self.set_font("Helvetica", size=12)
        fields = [
            ("pickup_facility", "Pickup Facility"),
            ("delivery_facility", "Delivery Facility"),
            ("truck_type", "Truck Type"),
            ("load_priority", "Load Priority"),
            ("pickup_date", "Pickup Date"),
            ("delivery_date", "Delivery Date"),
            ("service_fee", "Service Fee"),

        ]

        for field, label in fields:
            value = shipment.get(field)
            if value:
             if field == "service_fee":
                self.cell(0, 6, f"{label}: {value} ETB", ln=True)
             else:
                self.cell(0, 6, f"{label}: {value}", ln=True)

        self.ln(5)

    # ------------------------------------------------------
    # ITEMS TABLE
    # ------------------------------------------------------
    def _add_items_table(self, containers: List[Dict[str, Any]]) -> float:
        if not containers:
            return 0.0

        self.set_font("Helvetica", "B", 12)
        self.cell(40, 6, "Container Type", border=1)
        self.cell(40, 6, "Gross Weight (kg)", border=1)
        self.cell(40, 6, "Rate ($)", border=1)
        self.cell(40, 6, "Total ($)", border=1, ln=True)

        total: float = 0.0
        self.set_font("Helvetica", size=12)

        for c in containers:
            subtotal: float = float(c.get("price", 0))
            total += subtotal

            self.cell(40, 6, str(c.get("type", "")), border=1)
            self.cell(40, 6, f"{float(c.get('weight', 0)):.2f}", border=1)
            self.cell(40, 6, f"${float(c.get('price', 0)):.2f}", border=1)
            self.cell(40, 6, f"${subtotal:.2f}", border=1, ln=True)

        self.set_font("Helvetica", "B", 12)
        self.cell(120, 6, "TOTAL AMOUNT:", border=1)
        self.cell(40, 6, f"${total:.2f}", border=1, ln=True)

        self.ln(5)
        return total

    # ------------------------------------------------------
    # NOTES
    # ------------------------------------------------------
    def _add_notes(self) -> None:
        self.set_font("Helvetica", "I", 10)

        if self.doc_type == "invoice":
            text = "- Thank you for using our logistics service.\n- Terms & Conditions apply."
        else:
            text = "- This is an official receipt.\n- Keep this for your records."

        self.multi_cell(0, 5, text)
        self.ln(5)

    # ------------------------------------------------------
    # SIGNATURES
    # ------------------------------------------------------
    def _add_signatures(self, data: Dict[str, Any]) -> None:
        sig: Optional[str] = data.get("signature_path")
        stamp: Optional[str] = data.get("stamp_path")

        if stamp:
            try:
                self.image(stamp, x=150, y=self.get_y(), w=40)
            except Exception:
                pass

        if sig:
            try:
                self.image(sig, x=20, y=self.get_y(), w=35)
            except Exception:
                pass

    # ------------------------------------------------------
    # MAIN BUILDER
    # ------------------------------------------------------
    def generate_pdf(self, data: Dict[str, Any]) -> bytes:
        self.add_page()

        self._header(data)
        self._add_invoice_info(data)
        self._add_shipper_info(data.get("shipper", {}))

        if self.doc_type == "receipt":
            self._add_payment_details(data)

        shipment: Dict[str, Any] = data.get("shipment", {})
        self._add_shipment_details(shipment)
        self._add_items_table(shipment.get("containers", []))

        self._add_notes()
        self._add_signatures(data)

        pdf_str = self.output(dest="S")
        assert isinstance(pdf_str, str)
        return pdf_str.encode("latin1")
