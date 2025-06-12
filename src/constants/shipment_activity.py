from __future__ import annotations

from enum import Enum


class ShipmentActivityType(str, Enum):
    ShipmentCreated = "Shipment created"
    MatchingCarrier = "Matching Carriers"
    DriverAssigned = "Driver assigned"
    InTransitToPickup = "In transit to pickup"
    InTransitToDelivery = "In transit to delivery"
    DeliveryCompleted = "Delivery Completed"
    ShipmentCanceled = "Shipment Canceled"
    ContainerReturned = "Container Returned"
