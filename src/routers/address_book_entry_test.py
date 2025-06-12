from __future__ import annotations

from datetime import datetime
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
        shipper_id=base_shippers[0].id,
        name="test facility1",
        contact_name="david",
        contact_phone_number="9990008888",
        contact_email="123@456.com",
        notes="hello welcome",
        country="djibouti",
        region="djibouti city",
        address="ZIP 12345, Some City, Some State",
        created_by=1,
        updated_by=1,
        created_at=datetime(2024, 1, 1, 1, 1, 1),
        updated_at=datetime(2024, 1, 1, 1, 1, 1),
    )

    address2 = AddressBookEntry(
        shipper_id=base_shippers[0].id,
        name="test facility2",
        contact_name="beckham",
        contact_phone_number="9990008881",
        contact_email="123@666.com",
        notes="hello byebye",
        country="ethiopia",
        region="addis ababa",
        address="ZIP 11111, Some City, Some State",
        created_by=1,
        updated_by=1,
        created_at=datetime(2024, 2, 1, 1, 1, 1),
        updated_at=datetime(2024, 2, 1, 1, 1, 1),
    )

    address3 = AddressBookEntry(
        shipper_id=base_shippers[0].id,
        name="test facility2",
        contact_name="beckham2",
        contact_phone_number="9990008889",
        contact_email="1234@666.com",
        notes="hello deleted",
        country="ethiopia",
        region="addis ababa",
        address="Some Street, Some Building",
        is_deleted=True,
        created_by=1,
        updated_by=1,
        created_at=datetime(2024, 2, 1, 1, 1, 1),
        updated_at=datetime(2024, 2, 1, 1, 1, 1),
    )

    test_db_session.add(address1)
    test_db_session.add(address2)
    test_db_session.add(address3)
    test_db_session.commit()

    return address1, address2, address3


def test_search_address_book_entries(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], address_book_entries: tuple[AddressBookEntry, ...]
) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )

    page_params = PageParams(page_no=1, page_size=20)
    response = get_test_client(cookies=dict(webToken=access_token)).get(
        f"/api/v1/address_book_entries/search?q=addis&sortOrder=desc&pageNo={page_params.page_no}&pageSize={page_params.page_size}"  # noqa: E501
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["msg"] == "Address book searched"
    assert response_body["data"]["list"][0]["contactName"] == "beckham"
    assert response_body["data"]["list"][0]["name"] == "test facility2"


def test_search_address_book_entries_found_nothing(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], address_book_entries: tuple[AddressBookEntry, ...]
) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    page_params = PageParams(page_no=1, page_size=20)
    response = get_test_client(cookies=dict(webToken=access_token)).get(
        f"/api/v1/address_book_entries/search?q=new%york&sortOrder=desc&pageNo={page_params.page_no}&pageSize={page_params.page_size}"  # noqa: E501
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["msg"] == "Address book searched"
    assert response_body["data"]["list"] == []


def test_get_addresses(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], address_book_entries: tuple[AddressBookEntry, ...]
) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    page_params = PageParams(page_no=1, page_size=20)
    response = get_test_client(cookies=dict(webToken=access_token)).get(
        f"/api/v1/address_book_entries?sortOrder=desc&pageNo={page_params.page_no}&pageSize={page_params.page_size}"  # noqa: E501
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["msg"] == "Address book retrieved"
    assert response_body["data"]["list"][0]["name"] == "test facility2"
    assert response_body["data"]["list"][1]["name"] == "test facility1"


def test_get_address_by_id(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], address_book_entries: tuple[AddressBookEntry, ...]
) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    response = get_test_client(cookies=dict(webToken=access_token)).get(
        f"/api/v1/address_book_entries/{address_book_entries[0].id}"  # noqa: E501
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["msg"] == "Address retrieved"
    assert response_body["data"]["name"] == "test facility1"


def test_create_address_book_entry(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    response = get_test_client(cookies=dict(webToken=access_token)).post(
        "/api/v1/address_book_entries",
        json={
            "country": "ethiopia",
            "region": "addis ababa",
            "name": "kality port",
            "contact_name": "jason",
            "contact_phone_number": "8887776666",
            "contact_email": "jason@example.com",
            "address": "warehouse clearing portal",
            "notes": None,
        },
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["msg"] == "New Address Created"
    assert response_body["data"]["name"] == "kality port"


def test_update_address_book_entry(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], address_book_entries: tuple[AddressBookEntry, ...]
) -> None:
    assert address_book_entries[0].notes == "hello welcome"
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )

    response = get_test_client(cookies=dict(webToken=access_token)).put(
        f"/api/v1/address_book_entries/{address_book_entries[0].id}",
        json={
            "country": "ethiopia",
            "region": "addis ababa",
            "name": "kality port",
            "contact_name": "jason",
            "contact_phone_number": "8887776666",
            "contact_email": "jason@example.com",
            "address": "warehouse clearing portal",
            "notes": "New note",
        },
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["msg"] == "Address updated"
    updated_address_book_entry = address_book_entries[0]
    test_db_session.refresh(updated_address_book_entry)
    assert updated_address_book_entry.notes == "New note"


def test_delete_address_book_entry(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], address_book_entries: tuple[AddressBookEntry, ...]
) -> None:
    assert address_book_entries[0].notes == "hello welcome"
    assert not address_book_entries[0].is_deleted
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )

    response = get_test_client(cookies=dict(webToken=access_token)).put(
        f"/api/v1/address_book_entries/{address_book_entries[0].id}/delete",
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["msg"] == "Address deleted"

    updated_address = address_book_entries[0]
    test_db_session.refresh(updated_address)
    assert updated_address.is_deleted
