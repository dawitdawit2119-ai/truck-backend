from __future__ import annotations

# from src.clients.common import CommonHTTPClient
# from src.core.config import CONFIG


# class HereMapsClient(CommonHTTPClient):
#     def __init__(self, api_key: str = CONFIG.HERE_API_KEY, base_url: str = "https://router.hereapi.com/v8"):
#         super().__init__(base_url=base_url)
#         self.api_key = api_key

#     def geocode(self, address: str):
#         params = {"q": address, "apiKey": self.api_key}
#         response = self._client.get(url="geocode", params=params)
#         data = response.json()
#         print(data)
#         if data and "items" in data and data["items"]:
#             position = data["items"][0]["position"]
#             return position["lat"], position["lng"]

#         return None

#     def get_route(self, origin: str, destination: str, transport_mode: str = "truck"):
#         """
#         Get the route between two locations.
#         """
#         params = {
#             "transportMode": transport_mode,
#             "origin": origin,
#             "destination": destination,
#             "return": "summary",
#             "apiKey": self.api_key,
#         }
#         return self._client.get(url="routes", params=params)


# _client = None


# def client() -> HereMapsClient:
#     global _client
#     if _client is None:
#         _client = HereMapsClient()
#     return _client


# if __name__ == "__main__":
#     here_maps_client = client()
#     # origin = "J43Q+WHQ Djibouti Container Terminal, Djibouti"
#     # destination = "WQR8+9XX, Addis Ababa, Ethiopia"
#     origin = "Place Lagarde, Djibouti City, Djibouti"
#     destination = "Kality, Addis Ababa, Ethiopia"
#     origin_coordinate = here_maps_client.geocode(origin)
#     print(origin_coordinate)
#     detination_coordinate = here_maps_client.geocode(destination)
#     print(detination_coordinate)
#     response = here_maps_client.get_route(origin_coordinate, detination_coordinate)
#     print(response)
