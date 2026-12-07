
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SourceLocation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file: str | None = None

    line: int | None = Field(default=None, ge=1)
    column: int | None = Field(default=None, ge=1)

    end_line: int | None = Field(default=None, ge=1)
    end_column: int | None = Field(default=None, ge=1)


class Evidence(BaseModel):
    """
    Records the origin of an extracted fact.

    Evidence describes what the frontend actually observed.
    It must not represent an unsupported functional assumption.
    """

    model_config = ConfigDict(extra="forbid")

    subject: str
    description: str

    method: Literal[
        "parser",
        "compiler",
        "static_analysis",
        "manual",
        "unknown",
    ] = "unknown"

    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )

    location: SourceLocation | None = None
