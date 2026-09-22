"""Outcome history becomes a feature only after the outcome happened."""

from dataclasses import dataclass
from typing import Self

import numpy as np
import pandas as pd


@dataclass
class PointInTimeFrame:
    values: pd.DataFrame
    event_time: pd.Series
    available_at: pd.Series

    def validate(self) -> Self:
        if self.values.empty:
            raise ValueError("Point-in-time validation refuses an empty feature frame")
        invalid = self.available_at.notna() & (self.available_at >= self.event_time)
        if invalid.any():
            raise ValueError("Feature outcome was not observable before purchase")
        return self


def seller_history(orders: pd.DataFrame, lookback_days: int = 90) -> PointInTimeFrame:
    """Search completion events, not purchase order, to exclude pending outcomes."""
    values = pd.DataFrame(
        index=orders.index, columns=["seller_prior_lead_days", "seller_prior_completed"], dtype=float
    )
    availability = pd.Series(pd.NaT, index=orders.index, dtype="datetime64[ns]")
    for _, group in orders.groupby("seller_id", sort=False):
        completed = group[group.delivered_date.notna() & group.delivery_days.notna()].sort_values(
            "delivered_date"
        )
        # The warehouse retains delivery dates, not clock times. Availability starts the next day.
        times = completed.delivered_date.to_numpy(dtype="datetime64[ns]") + np.timedelta64(1, "D")
        cumulative = np.r_[0, np.cumsum(completed.delivery_days.to_numpy())]
        query = group.purchase_timestamp.to_numpy(dtype="datetime64[ns]")
        right = np.searchsorted(times, query, side="left")
        left = np.searchsorted(times, query - np.timedelta64(lookback_days, "D"), side="left")
        counts = right - left
        mean = np.divide(
            cumulative[right] - cumulative[left], counts, out=np.zeros(len(counts)), where=counts > 0
        )
        values.loc[group.index, "seller_prior_lead_days"] = mean
        values.loc[group.index, "seller_prior_completed"] = counts
        has_history = counts > 0
        availability.loc[group.index[has_history]] = times[right[has_history] - 1]
    return PointInTimeFrame(values, orders.purchase_timestamp, availability).validate()
