from __future__ import annotations

from enum import Enum as EnumClass
from enum import IntEnum as IntEnumClass
from typing import Any
from typing import Optional
from typing import Type

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.orm import Session
from sqlalchemy.types import JSON
from sqlalchemy.types import Integer
from sqlalchemy.types import String
from sqlalchemy.types import TypeDecorator

from src.schemas.common import CommonBaseModel


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSON | JSONB}

    def get_object_session(self) -> Session:
        sess = Session.object_session(self)
        if not sess:
            raise Exception("Object without session")
        return sess

    def get_table_name(self) -> Any:
        return self.__class__.__tablename__

    def get_model_name(self) -> str:
        return self.__class__.__name__


class PydanticJSONB(TypeDecorator[Any]):
    """
    A SQLAlchemy type to automatically serialize/deserialize a Pydantic model
    to/from a PostgreSQL JSONB column.
    """

    impl = JSONB
    cache_ok = True

    def __init__(self, pydantic_model: Type[CommonBaseModel], *args: Any, **kwargs: Any) -> None:
        """
        :param pydantic_model: a Pydantic model class to use for conversion
        """
        self.pydantic_model = pydantic_model
        super().__init__(*args, **kwargs)

    def process_bind_param(
        self, value: Optional[CommonBaseModel | dict[str, Any]], dialect: Any
    ) -> Optional[dict[str, Any]]:
        """
        Convert the Pydantic model instance to a dictionary when saving to the database.
        """
        if value is not None:
            if isinstance(value, self.pydantic_model):
                return value.model_dump()
            elif isinstance(value, dict):
                return value
            else:
                raise ValueError("Unexpected value type for PydanticJSONB column")
        return value

    def process_result_value(self, value: Optional[dict[str, Any]], dialect: Any) -> Optional[CommonBaseModel]:
        """
        Convert the dictionary from the database back into a Pydantic model instance.
        """
        if value is not None:
            return self.pydantic_model.model_validate(value)
        return value


class IntEnum(TypeDecorator):  # type: ignore[type-arg]
    impl = Integer
    cache_ok = True

    def __init__(self, enum_type: Any) -> None:
        if not issubclass(enum_type, IntEnumClass):
            raise ValueError("expected class that inherits from enum.IntEnum")
        super(IntEnum, self).__init__()
        self.enum_type = enum_type

    def process_bind_param(self, value: Any | None, dialect: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, self.enum_type):
            return value.value
        raise ValueError("expected %s value, got %s" % (self.enum_type.__name__, value.__class__.__name__))

    def process_result_value(self, value: int | None, dialect: Any) -> Any:
        return self.enum_type(value) if isinstance(value, int) else None

    def copy(self, **kwargs: Any) -> Any:
        return IntEnum(self.enum_type)


class StringEnum(TypeDecorator):  # type: ignore[type-arg]
    impl = String
    cache_ok = True

    def __init__(self, enum_type: Any) -> None:
        if not issubclass(enum_type, EnumClass):
            raise ValueError("expected class that inherits from enum.Enum")
        super(StringEnum, self).__init__()
        self.enum_type = enum_type

    def process_bind_param(self, value: Any | None, dialect: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, self.enum_type):
            return value.value
        raise ValueError("expected %s value, got %s" % (self.enum_type.__name__, value.__class__.__name__))

    def process_result_value(self, value: str | None, dialect: Any) -> Any:
        return self.enum_type(value) if value else None

    def copy(self, **kwargs: Any) -> Any:
        return StringEnum(self.enum_type)
