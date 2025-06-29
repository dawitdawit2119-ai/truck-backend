from __future__ import annotations

from typing import Union
from uuid import UUID

from fastapi import APIRouter
from fastapi import Depends
from fastapi import Query
from fastapi import status
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import aggregate_order_by
from sqlalchemy.orm import Session

from src.core.db import get_session
from src.core.exceptions import CustomHTTPException
from src.middlewares.auth_user import auth_driver
from src.middlewares.auth_user import auth_user
from src.model.driver import Driver
from src.model.driver_location import DriverLocation
from src.model.shipment import Shipment
from src.model.shipper import Shipper
from src.model.transporter import Transporter
from src.routers.responses import CustomORJSONResponse
from src.schemas.common import PageParams
from src.schemas.location import DriverLocation as DriverLocationSchema
from src.schemas.location import DriverLocationCreate
from src.schemas.location import ShipmentPath

router = APIRouter(prefix="/locations", tags=["locations"])


@router.post("", response_model=DriverLocationSchema)
def add_driver_location(
    location_create: DriverLocationCreate,
    sess: Session = Depends(get_session),
    auth_user: Driver = Depends(auth_driver),
) -> CustomORJSONResponse:
    shipment_id = location_create.shipment_id or auth_user.active_shipment_id
    if shipment_id:
        shipment = sess.query(Shipment).filter_by(id=shipment_id).one_or_none()
        if not shipment:
            raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")
    else:
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg="Shipment not specified")

    location_create.shipment_id = shipment_id

    location = DriverLocation(
        **location_create.model_dump(exclude_none=True, exclude_unset=True),
        driver_id=auth_user.id,
        created_by=1,
        updated_by=1,
    )
    sess.add(location)
    sess.flush()

    return CustomORJSONResponse(
        DriverLocationSchema.model_validate(location),
        msg="Location added",
        code=status.HTTP_200_OK,
    )


@router.get("/shipments/{shipment_id}", response_model=list[DriverLocationSchema])
def get_shipment_locations(
    shipment_id: UUID,
    page_params: PageParams = Depends(),
    sess: Session = Depends(get_session),
    auth_user_obj: Union[Shipper, Transporter] = Depends(auth_user),
) -> CustomORJSONResponse:
    shipment = sess.query(Shipment).filter_by(id=shipment_id).one_or_none()
    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    authorized = False

    if isinstance(auth_user_obj, Shipper):
        authorized = shipment.shipper_id == auth_user_obj.id
    elif isinstance(auth_user_obj, Transporter):
        authorized = shipment.assigned_transporter_id == auth_user_obj.id

    if not authorized:
        raise CustomHTTPException(status_code=status.HTTP_403_FORBIDDEN, msg="Not authorized")

    raw_params = page_params.to_raw_params()
    locations = (
        sess.query(DriverLocation)
        .filter(DriverLocation.shipment_id == shipment_id)
        .order_by(DriverLocation.recorded_at.desc())
        .offset(raw_params.offset)
        .limit(raw_params.limit)
        .all()
    )

    return CustomORJSONResponse(
        [DriverLocationSchema.model_validate(loc) for loc in locations],
        page_params=page_params,
        code=status.HTTP_200_OK,
        msg="Locations retrieved",
    )


@router.get("/shipments/{shipment_id}/path", response_model=ShipmentPath)
def get_shipment_path(
    shipment_id: UUID,
    tolerance: float = Query(0.0001, description="Simplification tolerance"),
    sess: Session = Depends(get_session),
    auth_user_obj: Union[Shipper, Transporter] = Depends(auth_user),
) -> CustomORJSONResponse:
    shipment = sess.query(Shipment).filter_by(id=shipment_id).one_or_none()
    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    authorized = False
    if isinstance(auth_user_obj, Shipper):
        authorized = shipment.shipper_id == auth_user_obj.id
    elif isinstance(auth_user_obj, Transporter):
        authorized = shipment.assigned_transporter_id == auth_user_obj.id
    if not authorized:
        raise CustomHTTPException(status_code=status.HTTP_403_FORBIDDEN, msg="Not authorized")

    ordered_coords = aggregate_order_by(DriverLocation._coords_raw, DriverLocation.recorded_at)
    line_expr = func.ST_MakeLine(ordered_coords)
    simplified = func.ST_Simplify(line_expr, tolerance)
    encoded = func.ST_AsEncodedPolyline(simplified)
    point_count = func.ST_NPoints(line_expr)
    length_m = func.ST_Length(func.Geography(line_expr))

    result = (
        sess.query(encoded.label("polyline"), point_count.label("points"), length_m.label("length"))
        .filter(DriverLocation.shipment_id == shipment_id)
        .one_or_none()
    )

    if not result or result.polyline is None:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="No locations found")

    path = ShipmentPath(
        encoded_polyline=result.polyline,
        point_count=int(result.points or 0),
        length_meters=float(result.length or 0.0),
    )
    return CustomORJSONResponse(path, code=status.HTTP_200_OK, msg="Shipment path retrieved")
