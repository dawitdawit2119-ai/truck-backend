from fastapi import APIRouter
from fastapi import Depends
from fastapi import Query
from fastapi import status
from sqlalchemy.orm import Session

from src.core.db import get_session
from src.middlewares.auth_user import auth_user
from src.model.address_book_entry import AddressBookEntry
from src.model.shipper import Shipper
from src.routers.responses import CustomORJSONResponse
from src.schemas.address_book_entry import AddressBookEntryData
from src.schemas.common import PageParams
from src.schemas.common import SortParams

router = APIRouter(
    prefix="/address_book_entries",
    tags=["address_book_entries"],
)


@router.get("/search")
def get_address_book_entries(
    page_params: PageParams = Depends(),
    sort_params: SortParams = Depends(),
    sess: Session = Depends(get_session),
    auth_user: Shipper = Depends(auth_user),
    q: str = Query(None, description="Search query, e.g. a zip code or address fragment"),
) -> CustomORJSONResponse:
    query = sess.query(AddressBookEntry).filter(AddressBookEntry.shipper_id == auth_user.id)
    if q:
        query = query.filter(AddressBookEntry.address.ilike(f"%{q}%"))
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
        msg="Address book entries retrieved",
    )
