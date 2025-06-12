from __future__ import annotations

from typing import Dict
from typing import Type

from .base import Job
from .example import ExampleJob

# Registry mapping job names to job classes
JOB_REGISTRY: Dict[str, Type[Job]] = {
    "example": ExampleJob,
}

__all__ = ["Job", "JOB_REGISTRY", "ExampleJob"]
