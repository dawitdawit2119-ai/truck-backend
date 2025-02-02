from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from src.conftest import get_test_client
from src.model.address_book_entry import AddressBookEntry
from src.model.shipper import Shipper
from src.routers.auth import create_access_token
from src.schemas.common import PageParams


@pytest.fixture
def address_book_entries(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> tuple[AddressBookEntry, ...]:
    address1 = AddressBookEntry(
        shipper_id=base_shippers[0].id, address="ZIP 12345, Some City, Some State", created_by=1, updated_by=1
    )

    address2 = AddressBookEntry(
        shipper_id=base_shippers[0].id, address="ZIP 44566, Same City, Same State", created_by=1, updated_by=1
    )

    test_db_session.add(address1)
    test_db_session.add(address2)
    test_db_session.commit()

    return address1, address2


def test_search_address_book_entries(
    test_db_session: Session,
    base_shippers: tuple[Shipper, ...],
) -> None:
    access_token = create_access_token(data={"sub": str(base_shippers[0].id)}, expires_delta=timedelta(days=1))
    page_params = PageParams(page_no=1, page_size=20)
    response = get_test_client(cookies=dict(accessToken=access_token)).get(
        f"/api/v1/address_book_entries/search?q=12345&sortOrder=desc&pageNo={page_params.page_no}&pageSize={page_params.page_size}"  # noqa: E501
    )
    assert response.status_code == 200, response.text
