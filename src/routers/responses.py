from __future__ import annotations

from typing import Optional
from typing import Sequence

from fastapi import status
from fastapi.responses import ORJSONResponse

from src.schemas.common import CommonBaseModel
from src.schemas.common import PageParams


class CustomORJSONResponse(ORJSONResponse):
    def __init__(
        self,
        model: Optional[CommonBaseModel] | Sequence[CommonBaseModel] = None,
        msg: str = "ok",
        code: int = status.HTTP_200_OK,
        page_params: Optional[PageParams] = None,
    ) -> None:
        if isinstance(model, Sequence):
            assert page_params, "Page Parameters missing"
            model_data = {
                "list": [m.model_dump(by_alias=True) for m in model],
                "total": len(model),
                "pageNum": page_params.page_no,
                "pageSize": page_params.page_size,
            }

        elif isinstance(model, CommonBaseModel):
            model_data = model.model_dump(by_alias=True)
        else:
            model_data = None

        self.content = {"code": code, "msg": msg, "data": model_data}
        super().__init__(self.content)
