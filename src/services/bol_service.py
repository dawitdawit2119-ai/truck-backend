from typing import Dict
from typing import List
from typing import Tuple

from src.clients import google_ai
from src.clients.google_ai import GoogleAIClientError


def extract_bol_fields_safe(content: bytes, mime: str | None) -> Tuple[Dict[str, List[str]], bool, str]:
    """
    Returns:
        fields (dict): mapping of label -> list of values
        success (bool): True if extraction succeeded
        error_message (str): non-empty if extraction failed
    """
    try:
        response = google_ai.client().process_bol(content=content, mime_type=mime)
        document = getattr(response, "document", None)
        if document is None:
            return {}, False, "BOL response missing document data"

        fields: Dict[str, List[str]] = {}

        for entity in getattr(document, "entities", []):
            label = getattr(entity, "type_", None)
            value = getattr(entity, "mention_text", None)

            if not label or not value:
                continue

            value = value.strip()

            if label not in fields:
                fields[label] = []

            fields[label].append(value)

        return fields, True, ""

    except GoogleAIClientError as e:
        return {}, False, f"BOL extraction failed: {str(e)}"
