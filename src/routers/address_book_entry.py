from __future__ import annotations

from fastapi import APIRouter
from fastapi import Depends
from fastapi import Query
from fastapi import status
from sqlalchemy import or_
from sqlalchemy import update
from sqlalchemy.orm import Session

from src.core.db import get_session
from src.core.exceptions import CustomHTTPException
from src.middlewares.auth_user import auth_shipper
from src.model.address_book_entry import AddressBookEntry
from src.model.shipper import Shipper
from src.routers.responses import CustomORJSONResponse
from src.schemas.address_book_entry import AddressBookEntryCreate
from src.schemas.address_book_entry import AddressBookEntryData
from src.schemas.address_book_entry import AddressBookEntryUpdate
from src.schemas.common import PageParams
from src.schemas.common import SortParams

router = APIRouter(
    prefix="/address_book_entries",
    tags=["address_book_entries"],
)


@router.get("/search")
def search_addresses(
    page_params: PageParams = Depends(),
    sort_params: SortParams = Depends(),
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_shipper),
    q: str = Query(None, description="Search query, e.g. a zip code or address fragment"),
) -> CustomORJSONResponse:
    query = sess.query(AddressBookEntry).filter(
        AddressBookEntry.shipper_id == auth_user.id, AddressBookEntry.is_deleted.isnot(True)
    )
    if q:
        query = query.filter(or_(AddressBookEntry.country.ilike(f"%{q}%"), AddressBookEntry.region.ilike(f"%{q}%")))
    query = (
        query.order_by(
            AddressBookEntry.updated_at.asc() if sort_params.sort_order == "asc" else AddressBookEntry.updated_at.desc()
        )
        .offset(page_params.to_raw_params().offset)
        .limit(page_params.to_raw_params().limit)
    )

    entries = query.all()

    addresses = [AddressBookEntryData.model_validate(entry) for entry in entries]

    return CustomORJSONResponse(
        addresses,
        page_params=page_params,
        code=status.HTTP_200_OK,
        msg="Address book searched",
    )


@router.get("")
def get_addresses(
    page_params: PageParams = Depends(),
    sort_params: SortParams = Depends(),
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_shipper),
) -> CustomORJSONResponse:
    query = sess.query(AddressBookEntry).filter(
        AddressBookEntry.shipper_id == auth_user.id, AddressBookEntry.is_deleted.isnot(True)
    )
    query = (
        query.order_by(
            AddressBookEntry.updated_at.asc() if sort_params.sort_order == "asc" else AddressBookEntry.updated_at.desc()
        )
        .offset(page_params.to_raw_params().offset)
        .limit(page_params.to_raw_params().limit)
    )

    entries = query.all()

    addresses = [AddressBookEntryData.model_validate(entry) for entry in entries]

    return CustomORJSONResponse(
        addresses,
        page_params=page_params,
        code=status.HTTP_200_OK,
        msg="Address book retrieved",
    )


@router.get("/{id}")
def get_by_id(
    id: int,
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_shipper),
) -> CustomORJSONResponse:
    address = sess.query(AddressBookEntry).filter(AddressBookEntry.id == id).first()

    if not address:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Address not found")

    return CustomORJSONResponse(
        AddressBookEntryData.model_validate(address), code=status.HTTP_200_OK, msg="Address retrieved"
    )


@router.post("")
def create_address(
    address_update: AddressBookEntryCreate,
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_shipper),
) -> CustomORJSONResponse:
    address_book_entry = AddressBookEntry(
        **address_update.model_dump(), shipper_id=auth_user.id, created_by=1, updated_by=1
    )
    sess.add(address_book_entry)
    sess.flush()
    return CustomORJSONResponse(
        AddressBookEntryData.model_validate(address_book_entry),
        code=status.HTTP_200_OK,
        msg="New Address Created",
    )


@router.put("/{id}")
def update_address(
    id: int,
    address_update: AddressBookEntryUpdate,
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_shipper),
) -> CustomORJSONResponse:
    stmt = (
        update(AddressBookEntry)
        .where(AddressBookEntry.id == id)
        .values(dict(**address_update.model_dump(exclude_unset=True)))
    )

    sess.execute(stmt)

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Address updated")


@router.put("/{id}/delete")
def delete_address(
    id: int,
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_shipper),
) -> CustomORJSONResponse:
    address = sess.query(AddressBookEntry).filter(AddressBookEntry.id == id).first()

    if not address:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Address not found")

    address.is_deleted = True

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Address deleted")
