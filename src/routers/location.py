from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from src.core.db import get_session
from src.core.exceptions import CustomHTTPException
from src.middlewares.auth_user import auth_driver, auth_user
from src.model.driver import Driver
from src.model.location import DriverLocation
from src.model.shipment import Shipment
from src.routers.responses import CustomORJSONResponse
from src.schemas.location import DriverLocation as DriverLocationSchema
from src.schemas.location import DriverLocationCreate

router = APIRouter(prefix="/locations", tags=["locations"])


@router.post("", response_model=DriverLocationSchema)
def add_location(
    location_create: DriverLocationCreate,
    sess: Session = Depends(get_session),
    auth_user_obj: Driver = Depends(auth_driver),
) -> CustomORJSONResponse:
    shipment = sess.query(Shipment).filter_by(id=location_create.shipment_id).one_or_none()
    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    location = DriverLocation(
        driver_id=auth_user_obj.id,
        shipment_id=location_create.shipment_id,
        geometry=location_create.geometry,
        timestamp=location_create.timestamp,
        created_by=1,
        updated_by=1,
    )
    sess.add(location)
    sess.flush()
    return CustomORJSONResponse(
        DriverLocationSchema.model_validate(location),
        msg="Location created",
        code=status.HTTP_200_OK,
    )


@router.get("/shipments/{shipment_id}", response_model=list[DriverLocationSchema])
def get_shipment_locations(
    shipment_id: UUID,
    sess: Session = Depends(get_session),
    auth_user_obj=Depends(auth_user),
) -> CustomORJSONResponse:
    shipment = sess.query(Shipment).filter_by(id=shipment_id).one_or_none()
    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    authorized = False
    from src.model.shipper import Shipper
    from src.model.transporter import Transporter

    if isinstance(auth_user_obj, Shipper):
        authorized = shipment.shipper_id == auth_user_obj.id
    elif isinstance(auth_user_obj, Transporter):
        authorized = shipment.assigned_transporter_id == auth_user_obj.id

    if not authorized:
        raise CustomHTTPException(status_code=status.HTTP_403_FORBIDDEN, msg="Not authorized")

    locations = (
        sess.query(DriverLocation)
        .filter(DriverLocation.shipment_id == shipment_id)
        .order_by(DriverLocation.timestamp.asc())
        .all()
    )

    return CustomORJSONResponse(
        [DriverLocationSchema.model_validate(loc) for loc in locations],
        code=status.HTTP_200_OK,
        msg="Locations retrieved",
    )
