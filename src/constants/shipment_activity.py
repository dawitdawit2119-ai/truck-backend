from enum import Enum


class ShipmentActivityType(str, Enum):
    ShipmentCreated = "Shipment created"
    MatchingCarrier = "Matching Carriers"
    DriverAssigned = "Driver assigned"
    InTransitToPickup = "In transit to pickup"
    AtPickup = "At pickup"
    InTransitToDelivery = "In transit to delivery"
    AtDelivery = "At delivery"
    DeliveryComplete = "Delivery Complete"
    ShipmentCanceled = "Shipment Canceled"
    ReturningContainers = "Returning containers"
