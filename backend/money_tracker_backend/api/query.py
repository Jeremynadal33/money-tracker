from typing import Annotated, Literal

from fastapi import Query

from money_tracker_backend.models import Valuation

OwnerQuery = Annotated[str, Query(pattern=r"^(household|\d+)$")]
ValuationQuery = Annotated[Valuation, Query()]
HistoryGroup = Annotated[Literal["provider", "envelope"] | None, Query()]
Period = Annotated[Literal["month", "year"], Query()]
ContributionGroup = Annotated[Literal["provider", "asset_class"], Query()]
