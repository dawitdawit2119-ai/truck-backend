from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter
from fastapi import Depends
from fastapi import File
from fastapi import Query
from fastapi import UploadFile
from fastapi import status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from src.clients import s3
from src.constants import ShippingStatus
from src.constants import TruckStatus
from src.core.db import get_session
from src.core.dt import now_utc
from src.core.exceptions import CustomHTTPException
from src.middlewares.auth_user import auth_transporter
from src.model.shipment import Shipment
from src.model.transporter import Transporter
from src.model.truck import Truck
from src.routers.responses import CustomORJSONResponse
from src.schemas.common import PageParams
from src.schemas.common import SortParams
from src.schemas.shipment import TransporterShipment
from src.schemas.truck import Truck as TruckSchema
from src.schemas.truck import TruckCreate
from src.services.file_validation import ensure_allowed

router = APIRouter(prefix="/trucks", tags=["trucks"])


@router.get("", response_model=TruckSchema)
def get_trucks(
    page_params: PageParams = Depends(),
    sort_params: SortParams = Depends(),
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
    truck_status: Optional[TruckStatus] = Query(None, alias="truckStatus"),
) -> CustomORJSONResponse:
    query = sess.query(Truck).filter(Truck.transporter_id == auth_user.id)

    if truck_status:
        query = query.filter(Truck.status == truck_status)

    query = query.order_by(Truck.updated_at.asc() if sort_params.sort_order == "asc" else Truck.updated_at.desc())
    raw = page_params.to_raw_params()
    trucks = query.offset(raw.offset).limit(raw.limit).all()

    return CustomORJSONResponse(
        [TruckSchema.model_validate(t) for t in trucks],
        page_params=page_params,
        msg="Trucks retrieved",
        code=status.HTTP_200_OK,
    )


@router.get("/search")
def search_trucks(
    q: str = Query(..., description="Search trucks by VIN or plate number"),
    page_params: PageParams = Depends(),
    sort_params: SortParams = Depends(),
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    query = sess.query(Truck).filter(Truck.transporter_id == auth_user.id)
    query = query.filter(or_(Truck.vin.ilike(f"%{q}%"), Truck.plate_number.ilike(f"%{q}%")))

    query = query.order_by(Truck.updated_at.asc() if sort_params.sort_order == "asc" else Truck.updated_at.desc())
    raw = page_params.to_raw_params()
    trucks = query.offset(raw.offset).limit(raw.limit).all()

    return CustomORJSONResponse(
        [TruckSchema.model_validate(t) for t in trucks],
        page_params=page_params,
        code=status.HTTP_200_OK,
        msg="Trucks retrieved based on search",
    )


@router.get("/{truck_id}", response_model=TruckSchema)
def get_truck_by_id(
    truck_id: int,
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    truck = sess.query(Truck).filter_by(id=truck_id, transporter_id=auth_user.id).first()

    if not truck:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Truck not found")

    return CustomORJSONResponse(TruckSchema.model_validate(truck), code=status.HTTP_200_OK, msg="Truck retrieved")


@router.post("", response_model=TruckSchema)
def add_truck(
    truck_create: TruckCreate,
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    if truck_create.transporter_id != auth_user.id:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Not Authorized")

    existing = (
        sess.query(Truck)
        .filter((Truck.vin == truck_create.vin) | (Truck.plate_number == truck_create.plate_number))
        .first()
    )

    if existing:
        raise CustomHTTPException(
            status_code=status.HTTP_409_CONFLICT,
            msg="A truck with the same VIN or plate number already exists.",
        )

    new_truck = Truck(
        **truck_create.model_dump(exclude_unset=True, exclude_none=True),
        created_by=1,
        updated_by=1,
    )

    sess.add(new_truck)
    sess.flush()

    return CustomORJSONResponse(TruckSchema.model_validate(new_truck), msg="Truck added successfully")


@router.patch("/{truck_id}/deactivate", response_model=TruckSchema)
def deactivate_truck(
    truck_id: int,
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    truck = sess.query(Truck).filter_by(id=truck_id, transporter_id=auth_user.id).first()
    if not truck:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Truck not found")

    if truck.libre_key is None:
        raise CustomHTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, msg="No libre document")

    truck.status = TruckStatus.INACTIVE
    sess.flush()

    return CustomORJSONResponse(TruckSchema.model_validate(truck), msg="Truck deactivated")


@router.patch("/{truck_id}/activate", response_model=TruckSchema)
def activate_truck(
    truck_id: int,
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    truck = sess.query(Truck).filter_by(id=truck_id, transporter_id=auth_user.id).first()
    if not truck:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Truck not found")

    if truck.libre_key is None:
        raise CustomHTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, msg="No libre document")

    truck.status = TruckStatus.ACTIVE
    sess.flush()

    return CustomORJSONResponse(TruckSchema.model_validate(truck), msg="Truck activated")


@router.post("/{truck_id}/libre")
def upload_libre(
    truck_id: int,
    libre: UploadFile = File(...),
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    truck = sess.query(Truck).filter_by(id=truck_id, transporter_id=auth_user.id).first()

    if not truck:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Truck not found")

    client = s3.client()
    now = now_utc()

    try:
        ext = ensure_allowed(libre, {"application/pdf"})
    except ValueError as e:
        raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg=str(e))

    truck.libre_key = f"{now.isoformat()}/libre"
    key_prefix = f"{auth_user.get_table_name()}/{auth_user.id}/{truck.get_model_name()}/libre/{truck.libre_key}"
    client.upload_file(libre, key_prefix, ext)
    truck.status = TruckStatus.ACTIVE

    sess.flush()

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Libre uploaded successfully")


@router.get("/{truck_id}/shipments", response_model=TransporterShipment)
def get_truck_shipments(
    truck_id: int,
    page_params: PageParams = Depends(),
    sort_params: SortParams = Depends(),
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
    shipping_status: Optional[list[ShippingStatus]] = Query(default=[], alias="shippingStatus"),
) -> CustomORJSONResponse:
    query = sess.query(Shipment).filter(
        Shipment.assigned_transporter_id == auth_user.id, Shipment.assigned_truck_id == truck_id
    )
    query = query.order_by(Shipment.updated_at.asc() if sort_params.sort_order == "asc" else Shipment.updated_at.desc())

    if shipping_status:
        query = query.filter(Shipment.shipping_status.in_(shipping_status))

    raw = page_params.to_raw_params()
    shipments = query.offset(raw.offset).limit(raw.limit).all()

    return CustomORJSONResponse(
        [TransporterShipment.model_validate(s) for s in shipments],
        page_params=page_params,
        code=status.HTTP_200_OK,
        msg="Shipments retrieved",
    )


@router.get("/{truck_id}/shipments/{shipment_id}", response_model=TransporterShipment)
def get_truck_shipment_by_id(
    truck_id: int,
    shipment_id: UUID,
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    shipment = (
        sess.query(Shipment)
        .filter(
            Shipment.assigned_transporter_id == auth_user.id,
            Shipment.assigned_truck_id == truck_id,
            Shipment.id == shipment_id,
        )
        .one_or_none()
    )

    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    return CustomORJSONResponse(TransporterShipment.model_validate(shipment), msg="Shipment retrieved")
