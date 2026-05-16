"""Synthetic marketing data for the exercise series.

The synthesised data is deliberately not pristine — it seeds nine
specific "gotchas" the student is expected to find and handle correctly
in NB1 (joining/grain/target/features) and downstream notebooks.

Public API:

    from codetestprep.synth import load_synthetic_marketing_data

    sends, conversions, messages, ev_purchases = load_synthetic_marketing_data(seed=42)
"""

from __future__ import annotations

from typing import NamedTuple

import numpy as np
import pandas as pd


# --- Default knobs ----------------------------------------------------------

DEFAULT_N_CUSTOMERS = 5_000
DEFAULT_N_MESSAGES = 30
DEFAULT_TARGET_N_SENDS = 20_000
DEFAULT_TARGET_N_CONVERSIONS = 1_000
DEFAULT_ATTRIBUTION_WINDOW_DAYS = 14
DEFAULT_DATE_START = pd.Timestamp("2024-01-01", tz="UTC")
DEFAULT_DATE_END = pd.Timestamp("2024-06-30", tz="UTC")


class MarketingData(NamedTuple):
    """Bundle returned by `load_synthetic_marketing_data`.

    Field order matches typical tuple unpacking:

        sends, conversions, messages, ev_purchases = load_synthetic_marketing_data()
    """

    sends: pd.DataFrame
    conversions: pd.DataFrame
    messages: pd.DataFrame
    ev_purchases: pd.DataFrame


# --- Per-table synthesisers -------------------------------------------------


def _synth_customers(n: int) -> pd.DataFrame:
    return pd.DataFrame(
        {"customer_id": [f"cust_{i:05d}" for i in range(1, n + 1)]}
    )


def _synth_messages(n: int, rng: np.random.Generator) -> pd.DataFrame:
    channels = rng.choice(["email", "sms", "push"], size=n, p=[0.7, 0.2, 0.1])
    campaigns = rng.choice(
        ["loyalty_q1", "loyalty_q2", "winback", "seasonal"], size=n
    )
    subject_length = rng.integers(20, 80, size=n)
    return pd.DataFrame(
        {
            "message_id": [f"msg_{i:03d}" for i in range(1, n + 1)],
            "channel": channels,
            "campaign": campaigns,
            "subject_length": subject_length,
        }
    )


def _synth_sends(
    customers: pd.DataFrame,
    messages: pd.DataFrame,
    rng: np.random.Generator,
    date_start: pd.Timestamp,
    date_end: pd.Timestamp,
) -> pd.DataFrame:
    """Per-customer clustered sends. Seeded gotchas: duplicate rows, orphan message_ids."""
    n_customers = len(customers)
    is_active = rng.random(n_customers) < 0.80
    raw_counts = rng.poisson(lam=5.0, size=n_customers)
    counts = np.where(is_active, np.clip(raw_counts, 1, 12), 0)

    total_seconds = (date_end - date_start).total_seconds()

    rows = []
    for cust_id, n_sends in zip(customers["customer_id"].to_numpy(), counts):
        if n_sends == 0:
            continue
        center_frac = rng.random()
        cluster_span_seconds = rng.uniform(3, 30) * 86_400
        offsets = rng.normal(loc=0.0, scale=cluster_span_seconds / 2.5, size=n_sends)
        send_seconds = np.clip(
            center_frac * total_seconds + offsets, 0, total_seconds - 1
        )
        send_ts = [date_start + pd.Timedelta(seconds=float(s)) for s in send_seconds]
        msg_ids = rng.choice(messages["message_id"].to_numpy(), size=n_sends)
        for ts, mid in zip(send_ts, msg_ids):
            rows.append((cust_id, mid, ts))

    sends = pd.DataFrame(rows, columns=["customer_id", "message_id", "send_ts"])

    # ~0.5% duplicate rows
    n_dupes = max(1, int(0.005 * len(sends)))
    dupe_idx = rng.choice(len(sends), size=n_dupes, replace=False)
    sends = pd.concat([sends, sends.iloc[dupe_idx]], ignore_index=True)

    # ~30 orphan message_ids
    orphan_idx = rng.choice(len(sends), size=30, replace=False)
    orphan_ids = rng.choice(["msg_999", "msg_998"], size=30)
    sends.loc[orphan_idx, "message_id"] = orphan_ids

    sends = sends.sort_values("send_ts").reset_index(drop=True)
    return sends


def _synth_conversions(
    customers: pd.DataFrame,
    sends: pd.DataFrame,
    rng: np.random.Generator,
    target_n: int,
    window_days: int,
    date_start: pd.Timestamp,
    date_end: pd.Timestamp,
) -> pd.DataFrame:
    """Seeded gotchas: out-of-window, pre-send, no-send conversions, multi-touch."""
    cust_with_sends = set(sends["customer_id"].unique())
    # Sort to ensure deterministic order (set diff has non-deterministic iteration order).
    cust_no_sends = sorted(set(customers["customer_id"]) - cust_with_sends)
    cust_with_sends_sorted = sorted(cust_with_sends)

    sends_by_cust = sends.groupby("customer_id")["send_ts"].apply(list).to_dict()

    rows = []

    # ~80% — in-window
    n_normal = int(0.80 * target_n)
    cust_ids = rng.choice(cust_with_sends_sorted, size=n_normal, replace=True)
    for cid in cust_ids:
        ts_list = sends_by_cust[cid]
        chosen_send = ts_list[rng.integers(0, len(ts_list))]
        delta_days = rng.uniform(0.1, window_days - 0.5)
        conv_ts = chosen_send + pd.Timedelta(days=float(delta_days))
        if conv_ts <= date_end:
            rows.append((cid, conv_ts))

    # ~10% — out of window
    n_out = int(0.10 * target_n)
    cust_ids = rng.choice(cust_with_sends_sorted, size=n_out, replace=True)
    for cid in cust_ids:
        ts_list = sends_by_cust[cid]
        chosen_send = ts_list[rng.integers(0, len(ts_list))]
        delta_days = rng.uniform(window_days + 1.0, window_days + 30.0)
        conv_ts = chosen_send + pd.Timedelta(days=float(delta_days))
        if conv_ts <= date_end + pd.Timedelta(days=60):
            rows.append((cid, conv_ts))

    # ~5% — before customer's first send
    n_before = int(0.05 * target_n)
    cust_ids = rng.choice(cust_with_sends_sorted, size=n_before, replace=True)
    for cid in cust_ids:
        first_send = min(sends_by_cust[cid])
        delta_days = rng.uniform(1.0, 30.0)
        conv_ts = first_send - pd.Timedelta(days=float(delta_days))
        if conv_ts >= date_start:
            rows.append((cid, conv_ts))

    # ~5% — customers with no sends
    n_no_sends = int(0.05 * target_n)
    cust_ids = rng.choice(
        cust_no_sends, size=min(n_no_sends, len(cust_no_sends)), replace=False
    )
    for cid in cust_ids:
        delta_seconds = rng.uniform(0, (date_end - date_start).total_seconds())
        conv_ts = date_start + pd.Timedelta(seconds=float(delta_seconds))
        rows.append((cid, conv_ts))

    conversions = pd.DataFrame(rows, columns=["customer_id", "conversion_ts"])
    conversions["conversion_value"] = rng.uniform(20, 200, size=len(conversions)).round(2)
    conversions = conversions.sort_values("conversion_ts").reset_index(drop=True)
    return conversions


def _synth_ev_purchases(
    customers: pd.DataFrame,
    sends: pd.DataFrame,
    rng: np.random.Generator,
    date_start: pd.Timestamp,
    date_end: pd.Timestamp,
) -> pd.DataFrame:
    """Seeded gotchas: post-send purchase dates, missing rows (70% of customers),
    orphan customer_ids."""
    n_customers = len(customers)
    has_ev_mask = rng.random(n_customers) < 0.30
    ev_customers = customers.loc[has_ev_mask, "customer_id"].to_numpy()

    sends_by_cust = (
        sends.groupby("customer_id")["send_ts"].agg(["min", "max"]).to_dict("index")
    )

    rows = []
    for cid in ev_customers:
        bought_after_a_send = rng.random() < 0.30
        if cid in sends_by_cust:
            first = sends_by_cust[cid]["min"]
            last = sends_by_cust[cid]["max"]
            if bought_after_a_send:
                span = (last - first).total_seconds()
                offset = rng.uniform(0.1, max(span, 86_400))
                ev_ts = first + pd.Timedelta(seconds=float(offset))
            else:
                max_offset = (first - date_start).total_seconds()
                if max_offset < 1.0:
                    ev_ts = date_start
                else:
                    offset = rng.uniform(1.0, max_offset)
                    ev_ts = first - pd.Timedelta(seconds=float(offset))
        else:
            offset = rng.uniform(0, (date_end - date_start).total_seconds())
            ev_ts = date_start + pd.Timedelta(seconds=float(offset))

        rows.append((cid, ev_ts.date()))

    ev = pd.DataFrame(rows, columns=["customer_id", "ev_purchase_date"])
    ev = ev.sort_values("customer_id").reset_index(drop=True)
    return ev


# --- Public API -------------------------------------------------------------


def load_synthetic_marketing_data(
    seed: int = 42,
    n_customers: int = DEFAULT_N_CUSTOMERS,
    n_messages: int = DEFAULT_N_MESSAGES,
    target_n_sends: int = DEFAULT_TARGET_N_SENDS,
    target_n_conversions: int = DEFAULT_TARGET_N_CONVERSIONS,
    attribution_window_days: int = DEFAULT_ATTRIBUTION_WINDOW_DAYS,
    date_start: pd.Timestamp = DEFAULT_DATE_START,
    date_end: pd.Timestamp = DEFAULT_DATE_END,
) -> MarketingData:
    """Return the four marketing datasets for the exercise series.

    The data is deterministic given `seed`. The `attribution_window_days`
    parameter shapes the synthesis of out-of-window vs in-window conversions —
    it does NOT label the data. Labelling is the student's job in NB1.

    Unpack as a 4-tuple:

        sends, conversions, messages, ev_purchases = load_synthetic_marketing_data()
    """
    rng = np.random.default_rng(seed)
    customers = _synth_customers(n_customers)
    messages = _synth_messages(n_messages, rng)
    sends = _synth_sends(customers, messages, rng, date_start, date_end)
    conversions = _synth_conversions(
        customers,
        sends,
        rng,
        target_n_conversions,
        attribution_window_days,
        date_start,
        date_end,
    )
    ev_purchases = _synth_ev_purchases(customers, sends, rng, date_start, date_end)
    return MarketingData(
        sends=sends,
        conversions=conversions,
        messages=messages,
        ev_purchases=ev_purchases,
    )
