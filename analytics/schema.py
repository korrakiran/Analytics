"""Constrained semantic model for the analytics_sales reporting view."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Dimension = Literal["region", "product", "month"]
Metric = Literal["revenue", "orders", "average_order_value"]


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    metric: Metric
    dimensions: list[Dimension] = Field(default_factory=list, max_length=2)
    start_date: date | None = None
    end_date: date | None = None
    region: str | None = Field(default=None, max_length=100)
    product: str | None = Field(default=None, max_length=100)
    limit: int = Field(default=20, ge=1, le=100)

    @model_validator(mode="after")
    def validate_plan(self):
        if len(set(self.dimensions)) != len(self.dimensions):
            raise ValueError("Duplicate dimensions")
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValueError("Start date must be before end date")
        return self
