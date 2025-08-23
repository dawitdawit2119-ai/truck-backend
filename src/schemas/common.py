from __future__ import annotations

import re
import typing
from types import UnionType
from typing import Any
from typing import Callable
from typing import Literal
from typing import Sequence
from typing import Type
from typing import TypeVar
from typing import get_args
from typing import get_origin

import orjson
from fastapi_pagination.bases import AbstractParams
from fastapi_pagination.bases import RawParams
from pydantic import BaseModel as PydanticBase
from pydantic import ConfigDict

if typing.TYPE_CHECKING:
    from src.model.base import Base

CR = TypeVar("CR", bound="CommonResp")


def orjson_dumps(v: Any, *args: Any, default: Callable[[Any], str]) -> str:
    # orjson.dumps returns bytes
    return orjson.dumps(v, default=default).decode()


def to_camel(string: str) -> str:
    words = string.split("_")
    return words[0] + "".join(word.capitalize() for word in words[1:])


def normalize_whitespace(string: str) -> str:
    return " ".join(string.strip().split())


def validate_password(value: str) -> str:
    pattern = re.compile(
        r"""
        ^                       # start of string
        (?=.*[0-9])             # at least one digit
        (?=.*[a-z])             # at least one lowercase
        (?=.*[A-Z])             # at least one uppercase
        (?=.*[~!@#$%^&*_+=\-])  # at least one special char
        .{8,}                   # at least 8 characters total
        $                       # end of string
        """,
        re.VERBOSE,
    )
    if not pattern.match(value):
        raise ValueError(
            "Password must be at least 8 chars, include upper and lower case letters, "
            "a number, and a special char (~!@#$%^&*_+-=)"
        )
    return value


class CommonBaseModel(PydanticBase):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
        from_attributes=True,
    )


class CommonResp(CommonBaseModel):
    @classmethod
    def from_orm(cls: Type[CR], crud_method_response: Base | Sequence[Base] | tuple[Sequence[Base], ...]) -> CR:
        d = {}
        for i, (field_name, field_info) in enumerate(cls.model_fields.items()):
            if i > 0 and not isinstance(crud_method_response, tuple):
                continue

            if get_origin(field_info.annotation) is UnionType:
                wrapped_cls = get_args(field_info.annotation)[0]
            else:
                wrapped_cls = field_info.annotation

            if get_origin(wrapped_cls) is list:
                wrapped_cls = get_args(wrapped_cls)[0]

            if isinstance(crud_method_response, tuple):
                if isinstance(crud_method_response[i], list):
                    d[field_name] = [wrapped_cls.model_validate(x) for x in crud_method_response[i]]
                else:
                    d[field_name] = wrapped_cls.model_validate(crud_method_response[i])
            elif isinstance(crud_method_response, list):
                d[field_name] = [wrapped_cls.model_validate(x) for x in crud_method_response]
            else:
                d[field_name] = wrapped_cls.model_validate(crud_method_response)
        return cls(**d)


class SortParams(CommonBaseModel):
    sort_order: Literal["asc", "desc"] = "desc"


class PageParams(CommonBaseModel, AbstractParams):
    page_no: int = 1
    page_size: int = 20

    def to_raw_params(self) -> RawParams:
        offset = (self.page_no - 1) * self.page_size
        return RawParams(limit=self.page_size, offset=offset)


class LatLng(CommonBaseModel):
    latitude: float
    longitude: float
