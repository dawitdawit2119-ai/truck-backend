import time
from typing import Any
from typing import Optional
from typing import cast

import httpx

from src.clients.common import CommonHTTPClient
from src.core.app_logging import logger
from src.core.config import CONFIG
from src.schemas.gps import GpsGetAllDevicesResponse
from src.schemas.gps import GpsGetBatchDeviceLocationResponse
from src.schemas.gps import GpsGetSingleDeviceInfoResponse
from src.schemas.gps import GpsGetSingleDeviceLocationResponse
from src.schemas.gps import GpsGetSingleDeviceTrajectoryResponse
from src.schemas.gps import GpsLoginResponse

log = logger

TOKEN_VALIDITY_SECONDS = 60
TOKEN_REFRESH_MARGIN = 10


# ===============================
# GPS Client
# ===============================
class GpsClient(CommonHTTPClient):
    """
    Client to interact with the 18GPS API.

    Handles authentication, token refresh, and querying devices, locations, and trajectories.
    """

    BASE_URL: str = "https://openapi.18gps.net"

    def __init__(self, *, transport: Optional[httpx.BaseTransport] = None) -> None:
        """
        Initialize GPS client.

        Args:
            transport: Optional httpx transport (useful for tests/mocking)
        """
        super().__init__(transport=transport or httpx.HTTPTransport(verify=True))
        self.gps_username: str = CONFIG.GPS_USERNAME
        self.gps_password: str = CONFIG.GPS_PASSWORD
        self.mds_token: Optional[str] = None
        self.mds_token_expiry: float = 0.0  # UNIX timestamp
        self.account_id: str

    # ========================
    # Internal HTTP Helper
    # ========================
    def _get(self, endpoint: str, params: dict[str, Any]) -> Optional[dict[str, Any]]:
        """
        Safe GET request wrapper.

        Args:
            endpoint: API endpoint relative to BASE_URL
            params: query parameters

        Returns:
            Parsed JSON as dict or None on failure
        """
        try:
            resp = self._client.get(f"{self.BASE_URL}//{endpoint}", params=params)
            resp.raise_for_status()
            return cast(dict[str, Any], resp.json())
        except httpx.TimeoutException:
            log.error(f"[GPS_CLIENT]: Timeout for {endpoint}")
        except httpx.RequestError as e:
            log.error(f"[GPS_CLIENT]: Network error: {e}")
        except httpx.HTTPStatusError as e:
            log.error(f"[GPS_CLIENT]: HTTP {e.response.status_code}: {e.response.text}")
        except ValueError:
            log.error(f"[GPS_CLIENT]: Failed to parse JSON from {endpoint}")
        except Exception as e:
            log.exception(f"[GPS_CLIENT]: Unexpected error: {e}")
        return None

    # ========================
    # Authentication
    # ========================
    def _login(self) -> GpsLoginResponse:
        """
        Perform login to GPS API and store token.

        Returns:
            GpsLoginResponse object
        """
        params = {
            "LoginType": "ENTERPRISE",
            "LoginName": self.gps_username,
            "LoginPassword": self.gps_password,
            "language": "en",
            "apply": "APP",
        }

        for attempt in range(1, 4):  # retry 3 times
            log.info(f"[GPS_CLIENT]: Attempting GPS login (try {attempt}/3)...")
            json_data = self._get("GetDateServices.asmx/loginSystem", params)

            if not json_data:
                log.warning("[GPS_CLIENT]: Empty response from login endpoint.")
                continue
            try:
                login_data = GpsLoginResponse(**json_data)
                if login_data.success == "true" and login_data.error_code == 200:
                    self.mds_token = login_data.mds
                    self.mds_token_expiry = time.time() + TOKEN_VALIDITY_SECONDS
                    self.account_id = login_data.id
                    log.info(f"[GPS_CLIENT]: Login successful, token valid until {self.mds_token_expiry}")
                    return login_data
                log.warning("[GPS_CLIENT]: Login failed:")
            except Exception as e:
                log.error(f"[GPS_CLIENT]: Error parsing login response: {e}")

        log.error("[GPS_CLIENT]: All GPS login attempts failed.")
        return GpsLoginResponse(
            success="false",
            error_code=401,
            grade=0,
            id="",
            login_type="ENTERPRISE",
            mds="",
            poi_address="",
            set_position_type="",
            user_name="",
            msg="",
        )

    def _refresh_token(self) -> bool:
        """
        Refresh the token if nearing expiry.

        Returns:
            GpsRefreshMdsResponse or None on failure
        """
        if not self.mds_token:
            log.warning("[GPS_CLIENT]: No token to refresh.")
            return False

        params = {"method": "RefreshMds", "mds": self.mds_token}
        try:
            # didn't use self._get | it doesn't return json data
            response = self._client.get(f"{self.BASE_URL}//Command.aspx", params=params)
            text = response.text.strip()
            if response.status_code == 200 and (not text or text == "{}"):
                log.info("[GPS_CLIENT]:  MDS Token refreshed successfully.")
                self.mds_token_expiry = time.time() + TOKEN_VALIDITY_SECONDS
                return True

            if "logout.aspx" in text or "window.location.href" in text or text != "":
                log.warning("[GPS_CLIENT]: Token refresh failed: Re-login required.")
                self.mds_token = ""
                self.mds_token_expiry = 0
                self.account_id = ""
                return False
        except Exception as e:
            log.error(f"[GPS_CLIENT]: Token refresh parsing error: {e}")
            self.mds_token = ""
            self.mds_token_expiry = 0
            self.account_id = ""
            return False
        return False

    def _ensure_token(self) -> bool:
        """
        Ensure a valid token exists (login or refresh).

        Returns:
            True if token is valid, False otherwise
        """
        now = time.time()
        if not self.mds_token or now >= self.mds_token_expiry:
            log.info("[GPS_CLIENT]: Token missing or expired, logging in...")
            login_resp = self._login()
            return login_resp.success == "true" and login_resp.error_code == 200
        if self.mds_token_expiry - now < TOKEN_REFRESH_MARGIN:
            log.info("[GPS_CLIENT]: Token nearing expiry, refreshing...")
            self._refresh_token()
        return True

    # ========================
    # Devices Endpoints
    # ========================
    def get_all_gps_devices(self) -> GpsGetAllDevicesResponse:
        """Fetch all GPS devices."""
        if not self._ensure_token():
            log.error("[GPS_CLIENT]: No valid token.")
            return GpsGetAllDevicesResponse(
                success="false",
                error_code="401",
                error_describe="Unauthorized",
            )

        params = {"method": "getDeviceList", "id": self.account_id, "mds": self.mds_token, "mapType": "GOOGLE"}
        json_data = self._get("GetDateServices.asmx/GetDate", params)
        if not json_data:
            return GpsGetAllDevicesResponse(
                success="false",
                error_code="400",
                error_describe="Failed to fetch devices",
            )
        try:
            return GpsGetAllDevicesResponse(**json_data)
        except Exception as e:
            log.error(f"[GPS_CLIENT]: Failed to parse devices response: {e}")
            return GpsGetAllDevicesResponse(
                success="false",
                error_code="400",
                error_describe="Failed to fetch devices",
            )

    def get_single_gps_device_info(self, device_id: str) -> GpsGetSingleDeviceInfoResponse:
        """Fetch GPS device info by Gps device id."""
        if not self._ensure_token():
            return GpsGetSingleDeviceInfoResponse(
                success="false",
                error_code="401",
                error_describe="Unauthorized",
                data=[],
            )

        params = {
            "method": "loadUser",
            "user_id": device_id,
            "mds": self.mds_token,
            "mapType": "GOOGLE",
        }
        json_data = self._get("GetDateServices.asmx/GetDate", params)

        if not json_data:
            return GpsGetSingleDeviceInfoResponse(
                success="false",
                error_code="400",
                error_describe="Failed to fetch device info",
                data=[],
            )
        try:
            return GpsGetSingleDeviceInfoResponse(**json_data)
        except Exception as e:
            log.error(f"[GPS_CLIENT]: Failed to parse device info: {e}")
            return GpsGetSingleDeviceInfoResponse(
                success="false",
                error_code="400",
                error_describe="Failed to fetch device info",
                data=[],
            )

    # ========================
    # Location Endpoints
    # ========================
    def get_single_gps_device_location(self, device_id: str) -> GpsGetSingleDeviceLocationResponse:
        """Fetch latest GPS location by Object ID. e.g(d4797f6e-9d22-4415-b1c7-5f460a0681ff)"""  #
        if not self._ensure_token():
            return GpsGetSingleDeviceLocationResponse(
                success="false",
                error_code="401",
                error_describe="Unauthorized",
                data=[],
            )

        params = {
            "method": "getUserAndGpsInfoByIDsUtcNew",
            "user_id": device_id,
            "mds": self.mds_token,
            "option": "en",
            "mapType": "GOOGLE",
        }
        json_data = self._get("GetDateServices.asmx/GetDate", params)
        if not json_data:
            return GpsGetSingleDeviceLocationResponse(
                success="false",
                error_code="400",
                error_describe="Failed to fetch location",
                data=[],
            )
        try:
            return GpsGetSingleDeviceLocationResponse.from_api(json_data)
        except Exception as e:
            log.error(f"[GPS_CLIENT]: Failed to parse location response: {e}")
            return GpsGetSingleDeviceLocationResponse(
                success="false",
                error_code="400",
                error_describe="Failed to fetch location",
                data=[],
            )

    def get_batch_gps_device_location(self, macids: str) -> GpsGetBatchDeviceLocationResponse:
        """Fetch latest GPS location of multiple macids | imei_numbers eg. (21124081091, 11124081093 )"""
        if not self._ensure_token():
            return GpsGetBatchDeviceLocationResponse(
                success="false",
                error_code="401",
                error_describe="Unauthorized",
                data=[],
            )

        params = {
            "method": "GetGpsInfoByMacsUtc",
            "macids": macids,
            "id": self.account_id,
            "mds": self.mds_token,
            "option": "en",
            "mapType": "GOOGLE",
        }
        json_data = self._get("GetDateServices.asmx/GetDate", params)

        if not json_data:
            return GpsGetBatchDeviceLocationResponse(
                success="false",
                error_code="400",
                error_describe="Failed to fetch location",
                data=[],
            )
        try:
            return GpsGetBatchDeviceLocationResponse.from_api(json_data)
        except Exception as e:
            log.error(f"[GPS_CLIENT]: Failed to parse location response: {e}")
            return GpsGetBatchDeviceLocationResponse(
                success="false",
                error_code="400",
                error_describe="Failed to fetch location",
                data=[],
            )

    # ========================
    # Trajectory Endpoints
    # ========================

    def get_single_gps_device_trajectory(
        self, macid: str, starttime: int, endtime: int
    ) -> GpsGetSingleDeviceTrajectoryResponse:
        """Fetch GPS trajectory by MAC ID and time range."""
        if not self._ensure_token():
            return GpsGetSingleDeviceTrajectoryResponse(
                success="false",
                error_code="401",
                error_describe="Unauthorized",
                data=None,
            )

        params = {
            "method": "getHistoryMByMUtcNew",
            "macid": macid,
            "mds": self.mds_token,
            "mapType": "GOOGLECN",
            "from": starttime,
            "to": endtime,
            "playLBS": "true",
        }
        for attempt in range(1, 3):
            log.info(f"[GPS_CLIENT]: Attempting Get Gps Trajectory (try {attempt}/2)...")
            json_data = self._get("GetDateServices.asmx/GetDate", params)
            if not json_data:
                log.warning("[GPS_CLIENT]: Empty response from trajectory endpoint.")
                continue
            try:
                res = GpsGetSingleDeviceTrajectoryResponse(**json_data)
                log.info(f"[GPS_CLIENT]: Trajectory successful , {res}")
                return res
            except Exception as e:
                log.error(f"[GPS_CLIENT]: Failed to parse trajectory: {e}")
        log.error("[GPS_CLIENT]: All GPS Trajectory attempts failed.")
        return GpsGetSingleDeviceTrajectoryResponse(
            success="false",
            error_code="400",
            error_describe="Failed to fetch trajectory",
            data=None,
        )

    def get_gps_health(self) -> GpsLoginResponse:
        resp = self._login()
        return resp


_client: Optional[GpsClient] = None


def client(*, transport: Optional[httpx.BaseTransport] = None) -> GpsClient:
    """
    Get singleton GPS client instance.

    Args:
        transport: Optional transport (for tests)
    """
    global _client
    if _client is None:
        _client = GpsClient(transport=transport)
    return _client
