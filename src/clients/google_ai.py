from __future__ import annotations

import json
from typing import Optional

from google.api_core import exceptions as google_exceptions
from google.auth import default as google_auth_default
from google.auth import exceptions
from google.auth import load_credentials_from_dict
from google.auth.impersonated_credentials import Credentials as ImpersonatedCredentials
from google.cloud import documentai
from google.oauth2 import service_account

from src.core.app_logging import logger
from src.core.config import CONFIG


class GoogleAIClientError(RuntimeError):
    """Raised when Google Document AI requests fail."""


class GoogleAIClient:
    def __init__(
        self,
        *,
        project_id: str = CONFIG.GOOGLE_DOCUMENT_AI_PROJECT_ID,
        location: str = CONFIG.GOOGLE_DOCUMENT_AI_LOCATION,
        ocr_processor_id: str = CONFIG.GOOGLE_DOCUMENT_AI_OCR_PROCESSOR_ID,
        id_verification_processor_id: str = CONFIG.GOOGLE_DOCUMENT_AI_ID_VERIFICATION_PROCESSOR_ID,
        bol_processor_id: str = CONFIG.GOOGLE_DOCUMENT_AI_BOL_PROCESSOR_ID,
        credentials_json: str | None = CONFIG.GOOGLE_DOCUMENT_AI_CREDENTIALS_JSON,
    ) -> None:
        # Validate required fields
        config_fields = {
            "GOOGLE_DOCUMENT_AI_PROJECT_ID": project_id,
            "GOOGLE_DOCUMENT_AI_LOCATION": location,
            "GOOGLE_DOCUMENT_AI_OCR_PROCESSOR_ID": ocr_processor_id,
            "GOOGLE_DOCUMENT_AI_ID_VERIFICATION_PROCESSOR_ID": id_verification_processor_id,
            "GOOGLE_DOCUMENT_AI_BOL_PROCESSOR_ID": bol_processor_id,
        }
        missing_fields = [name for name, value in config_fields.items() if not value]
        if missing_fields:
            raise GoogleAIClientError("Missing Google Document AI configuration values: " + ", ".join(missing_fields))

        # Load credentials
        credentials_json = credentials_json or ""
        credentials = None
        if credentials_json:
            try:
                info = json.loads(credentials_json)
            except json.JSONDecodeError as exc:
                raise GoogleAIClientError("Invalid Google Document AI credentials JSON") from exc

            cred_type = info.get("type")
            try:
                if cred_type == "service_account":
                    credentials = service_account.Credentials.from_service_account_info(  # type:ignore[no-untyped-call]
                        info, scopes=["https://www.googleapis.com/auth/cloud-platform"]
                    )
                else:
                    credentials, _ = load_credentials_from_dict(  # type: ignore[no-untyped-call]
                        info,
                        scopes=["https://www.googleapis.com/auth/cloud-platform"],
                    )
            except ValueError as exc:
                raise GoogleAIClientError("Unsupported Google Document AI credential format") from exc
        else:
            try:
                credentials, _ = google_auth_default(  # type: ignore[no-untyped-call]
                    scopes=["https://www.googleapis.com/auth/cloud-platform"]
                )
            except exceptions.DefaultCredentialsError as exc:
                raise GoogleAIClientError("Unable to obtain default Google credentials") from exc

        # Handle impersonation
        target_principal = CONFIG.GOOGLE_DOCUMENT_AI_IMPERSONATION_SERVICE_ACCOUNT
        if target_principal:
            credentials = ImpersonatedCredentials(  # type: ignore[no-untyped-call]
                source_credentials=credentials,
                target_principal=target_principal,
                target_scopes=["https://www.googleapis.com/auth/cloud-platform"],
                lifetime=3600,
            )

        # Initialize client
        self._client = documentai.DocumentProcessorServiceClient(credentials=credentials)
        self._project_id = project_id
        self._location = location
        self._ocr_processor_id = ocr_processor_id
        self._id_verification_processor_id = id_verification_processor_id
        self._bol_processor_id = bol_processor_id

    def _process_document(
        self, processor_id: str, content: bytes, mime_type: Optional[str]
    ) -> documentai.ProcessResponse:
        processor_name = self._client.processor_path(self._project_id, self._location, processor_id)
        raw_document = documentai.RawDocument(content=content, mime_type=mime_type or "application/pdf")
        request = documentai.ProcessRequest(name=processor_name, raw_document=raw_document)
        try:
            response = self._client.process_document(request=request)
        except google_exceptions.GoogleAPICallError as exc:
            logger.exception(
                "Document AI request failed",
                extra={"processor_id": processor_id, "location": self._location, "project_id": self._project_id},
            )
            raise GoogleAIClientError("Document AI request failed") from exc
        return response

    # Existing processors
    def process_ocr(self, *, content: bytes, mime_type: Optional[str]) -> documentai.ProcessResponse:
        return self._process_document(self._ocr_processor_id, content, mime_type)

    def process_id_verification(self, *, content: bytes, mime_type: Optional[str]) -> documentai.ProcessResponse:
        return self._process_document(self._id_verification_processor_id, content, mime_type)

    # BOL processor
    def process_bol(self, *, content: bytes, mime_type: Optional[str]) -> documentai.ProcessResponse:
        """Process a Bill of Lading document using the configured BOL processor."""
        return self._process_document(self._bol_processor_id, content, mime_type)


_client: GoogleAIClient | None = None


def client() -> GoogleAIClient:
    global _client
    if _client is None:
        _client = GoogleAIClient()
    return _client
