from typing import Optional

import googlemaps  # type: ignore[import-untyped]

from src.clients.common import CommonHTTPClient
from src.core.config import CONFIG
from src.core.config import Env
from src.core.logging import logger
from src.schemas.shipment import LatLng
from src.schemas.shipment import RouteInfo


class GoogleMapsClient(CommonHTTPClient):
    def __init__(self, api_key: str = CONFIG.GOOGLE_MAPS_API_KEY):
        assert CONFIG.ENV is not Env.LOCAL_TEST, f"Unmocked {self.__class__} client in test"
        """Initialize Google Maps Client & Routes API"""
        super().__init__()
        self.gmaps = googlemaps.Client(key=api_key)
        self.routes_api_url = "https://routes.googleapis.com/directions/v2:computeRoutes"
        self.api_key = api_key

    def geocode_address(self, address: str) -> Optional[tuple[float, float]]:
        """
        Convert an address into latitude and longitude using Google Maps SDK.
        :param address: Address as a string
        :return: (lat, lng) tuple if found, else None
        """
        try:
            geocode_result = self.gmaps.geocode(address)
            if geocode_result:
                location = geocode_result[0]["geometry"]["location"]
                return location["lat"], location["lng"]
            return None
        except Exception:
            logger.exception("Error in geocoding", extra=dict(address=address))
            return None

    def get_route_distance_time(self, origin: str, destination: str, travel_mode: str = "DRIVE") -> Optional[RouteInfo]:
        """
        Calculate route distance & time using Google Routes API.
        :param origin: Address or (lat, lng) tuple
        :param destination: Address or (lat, lng) tuple
        :param travel_mode: 'DRIVE', 'BICYCLE', 'WALK' (Truck mode not yet supported)
        :return: Dictionary with 'distance_km' and 'duration_min'
        """
        origin_latlng = self._get_latlng(origin)
        destination_latlng = self._get_latlng(destination)

        if not origin_latlng or not destination_latlng:
            logger.error("Invalid origin or destination.", extra=dict(origin=origin, destination=destination))
            return None

        payload = {
            "origin": {"location": {"latLng": origin_latlng}},
            "destination": {"location": {"latLng": destination_latlng}},
            "travelMode": travel_mode,
        }

        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": self.api_key,
            "X-Goog-FieldMask": "routes.distanceMeters,routes.duration",
        }

        # payload = {
        #     "origin": {"address": origin},
        #     "destination": {"address": destination},
        #     "travelMode": travel_mode,
        # }

        response = self._client.post(self.routes_api_url, json=payload, headers=headers)

        if response.status_code == 200:
            data = response.json()
            if "routes" in data and len(data["routes"]) > 0:
                route = data["routes"][0]
                distance_km = route["distanceMeters"] // 1000  # Convert meters to km
                duration_days = (
                    int(route["duration"].replace("s", "")) // (60 * 60 * 8) + 1
                )  # Convert seconds to minutes
                # origin_coords = route["legs"][0]["startLocation"]["latLng"]
                # destination_coords = route["legs"][-1]["endLocation"]["latLng"]
                return RouteInfo(
                    origin_coords=LatLng(**origin_latlng),
                    destination_coords=LatLng(**destination_latlng),
                    distance=distance_km,
                    duration=duration_days,
                )

        return None

    def _get_latlng(self, location: str | tuple[float, float] | list[float]) -> Optional[dict[str, float]]:
        """Converts an address to lat/lng dictionary format"""
        if isinstance(location, str):
            latlng = self.geocode_address(location)
            return {"latitude": latlng[0], "longitude": latlng[1]} if latlng else None
        elif isinstance(location, tuple) or isinstance(location, list):
            return {"latitude": location[0], "longitude": location[1]}
        return None


_client = None


def client() -> GoogleMapsClient:
    global _client
    if _client is None:
        _client = GoogleMapsClient()
    return _client


# # Example Usage
# if __name__ == "__main__":
#     # API_KEY = os.getenv("GOOGLE_MAPS_API_KEY")  # Load API key from env variable
#     routes_client = GoogleMapsClient()

#     origin = "Addis Ababa, Ethiopia"
#     destination = "Djibouti City, Djibouti"

#     # Get Coordinates
#     addis_coords = routes_client.geocode_address(origin)
#     djibouti_coords = routes_client.geocode_address(destination)
#     print(f"Addis Ababa Coordinates: {addis_coords}")
#     print(f"Djibouti City Coordinates: {djibouti_coords}")

#     # Get Distance & Time
#     result = routes_client.get_route_distance_time(origin, destination, travel_mode="DRIVE")

#     print(f"Driving Distance: {result['distance_km']} km")
#     print(f"Estimated Time: {result['duration_min']} minutes")
