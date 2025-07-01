from __future__ import annotations

from http.client import HTTPConnection
from http.client import HTTPResponse
from typing import Any

from src.clients.common import RequestMetadata
from src.core.app_logging import logger

IS_INITIALIZED = False


def install_third_party_client_logging() -> None:
    global IS_INITIALIZED

    if IS_INITIALIZED:
        return

    real_putrequest = HTTPConnection.putrequest
    real_getresponse = HTTPConnection.getresponse

    def new_putrequest(self: HTTPConnection, method: str, url: str, *args: Any, **kwargs: Any) -> None:
        logger.append_keys(
            request_metadata_3p=RequestMetadata(
                host=self.host,
                method=method,
                uri=url,
            ).model_dump()
        )
        logger.info("Outgoing Request from Library started")
        real_putrequest(self, method, url, *args, **kwargs)

    def new_getresponse(self: HTTPConnection) -> HTTPResponse:
        returned_response = real_getresponse(self)
        logger.info("Outgoing Request from Library complete", extra={"status_code": returned_response.status})
        return returned_response

    # This mirrors how Sentry patches the stdlib for request logging.
    HTTPConnection.putrequest = new_putrequest  # type: ignore[method-assign]
    HTTPConnection.getresponse = new_getresponse  # type: ignore[method-assign]

    IS_INITIALIZED = True
