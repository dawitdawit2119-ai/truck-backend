from typing import Any
from typing import Optional
from typing import Type

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.orm import Session
from sqlalchemy.types import JSON
from sqlalchemy.types import TypeDecorator

from src.schemas.common import CommonBaseModel


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSON | JSONB}

    def get_object_session(self) -> Session:
        sess = Session.object_session(self)
        if not sess:
            raise Exception("Object without session")
        return sess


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
