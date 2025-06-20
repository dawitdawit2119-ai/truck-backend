from fastapi import FastAPI
from fastapi import HTTPException
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from src.core.exceptions import CustomHTTPException
from src.core.exceptions import UnauthorizedError
from src.core.exceptions import custom_http_exception_handler
from src.middlewares.exception_handler import ExceptionHandlerMiddleware

app = FastAPI()
app.add_exception_handler(CustomHTTPException, custom_http_exception_handler)
app.add_middleware(ExceptionHandlerMiddleware)


@app.get("/boom")
async def boom() -> None:
    raise Exception("boom")


@app.get("/runtime")
async def runtime_error() -> None:
    raise RuntimeError("runtime fail")


@app.get("/unauthorized")
async def unauthorized_error() -> None:
    raise UnauthorizedError("no way")


@app.get("/http")
async def http_error() -> None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="not found")


@app.get("/integrity")
async def integrity_error() -> None:
    raise IntegrityError("stmt", {}, Exception())


def test_exception_handler() -> None:
    client = TestClient(app)
    response = client.get("/boom")
    assert response.status_code == 500
    assert response.json() == {"code": 500, "msg": "Internal Server Error", "data": None}


def test_runtime_error() -> None:
    client = TestClient(app)
    response = client.get("/runtime")
    assert response.status_code == 500
    assert response.json() == {"code": 500, "msg": "runtime fail", "data": None}


def test_unauthorized_error() -> None:
    client = TestClient(app)
    response = client.get("/unauthorized")
    assert response.status_code == 401
    assert response.json() == {"code": 401, "msg": "no way", "data": None}


def test_http_error() -> None:
    client = TestClient(app)
    response = client.get("/http")
    assert response.status_code == 404
    assert response.json() == {"code": 404, "msg": "not found", "data": None}


def test_integrity_error() -> None:
    client = TestClient(app)
    response = client.get("/integrity")
    assert response.status_code == 400
    assert response.json() == {"code": 400, "msg": "Integrity error", "data": None}
