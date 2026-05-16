"""Builder for notebook 1 of the marketing-model exercise series.

Produces two notebooks from a single source of truth:

- `notebooks/01_data_join.ipynb`        — STUDENT exercise (committed)
- `notebooks/perso/01_data_join.ipynb`  — SOLUTION (gitignored)

The Phase 0 synthesis cells are identical in both. From Phase 1 onward, the
exercise version has code cells stripped to TODO placeholders while the
solution version contains the full implementation.

Re-run any time the cell content changes:
    uv run python scripts/build_nb_01_data_join.py
"""

from __future__ import annotations
from pathlib import Path
import nbformat as nbf

ROOT = Path(__file__).resolve().parent.parent
OUT_EXERCISE = ROOT / "notebooks" / "01_data_join.ipynb"
OUT_SOLUTION = ROOT / "notebooks" / "perso" / "01_data_join.ipynb"


cells_solution: list = []
cells_exercise: list = []


def _make(kind: str, src: str):
    src = src.strip("\n")
    if kind == "md":
        return nbf.v4.new_markdown_cell(src)
    return nbf.v4.new_code_cell(src)


def md(src: str) -> None:
    """Markdown cell — identical in both notebooks."""
    cells_solution.append(_make("md", src))
    cells_exercise.append(_make("md", src))


def code(src: str) -> None:
    """Code cell shown in both notebooks (e.g. setup, diagnostics)."""
    cells_solution.append(_make("code", src))
    cells_exercise.append(_make("code", src))


def exercise(solution_src: str, todo_src: str) -> None:
    """Exercise code cell — solution version has the full code,
    exercise version has a TODO placeholder for the student to complete."""
    cells_solution.append(_make("code", solution_src))
    cells_exercise.append(_make("code", todo_src))


# ============================================================================
# T02 — Scaffold: title, framing, imports, constants
# ============================================================================

md(
    """
# NB1 — Joining the data, deciding the grain

This is the first of three notebooks. By the end of it you will have produced
a single tidy feature table at the right grain, with a target column and a
small set of features, saved to `data/nb1_features.parquet`.

NB2 will pick that file up and walk through preprocessing and modelling.
NB3 will frame the so-what.

You are deliberately going to face some judgement calls along the way. The
notebook will pause and prompt you to commit to an answer before showing
the code. Resist the urge to scroll ahead.
"""
)

md(
    """
## How this notebook works

You'll do every dataframe operation **twice** — once in pandas, once in polars
— followed by a small equivalence assertion. This is deliberate. The point is
to internalise that the *concept* (a join, a filter, a group-by) is the same;
the syntax is a translation.

If you've never seen polars before, write the pandas cell first, then look at
the polars cell as a parallel translation. Don't fight it.

Cells marked with a `# TODO` are for you to fill in. Don't peek at the
solution — the gotchas are the point.
"""
)

code(
    """
from __future__ import annotations

from pathlib import Path
from datetime import date, timedelta

import numpy as np
import pandas as pd
import polars as pl

from codetestprep.synth import load_synthetic_marketing_data
"""
)

code(
    """
def _find_repo_root() -> Path:
    \"\"\"Walk up from cwd until we find pyproject.toml. Lets this notebook live
    in either `notebooks/` or `notebooks/perso/` without changing the path.\"\"\"
    here = Path.cwd().resolve()
    for candidate in [here, *here.parents]:
        if (candidate / "pyproject.toml").exists():
            return candidate
    raise RuntimeError("Could not find repo root (no pyproject.toml found upward)")


# Knobs you can play with. ATTRIBUTION_WINDOW_DAYS is the big one — try
# changing it later and re-running the notebook to see what shifts.
SEED = 42
ATTRIBUTION_WINDOW_DAYS = 14

REPO_ROOT = _find_repo_root()
OUTPUT_PATH = REPO_ROOT / "data" / "nb1_features.parquet"
OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

print(f"Attribution window: {ATTRIBUTION_WINDOW_DAYS} days")
print(f"Output target: {OUTPUT_PATH}")
"""
)

# ============================================================================
# T03 — Phase 0 — synthesis (IDENTICAL in both notebooks)
# ============================================================================

md(
    """
---

## Phase 0 — Load the data

The four input tables (`sends`, `conversions`, `messages`, `ev_purchases`) are
pre-synthesised in the `codetestprep.synth` module so this notebook can stay
focused on the joining logic. The data is deterministic given the seed.

The synthesis deliberately seeds nine "gotchas" — small irregularities you'll
need to handle correctly downstream. The cheat-sheet at the end of this
section counts them so you know what to expect.
"""
)

code(
    """
sends, conversions, messages, ev_purchases = load_synthetic_marketing_data(
    seed=SEED,
    attribution_window_days=ATTRIBUTION_WINDOW_DAYS,
)

print(f"sends:        {sends.shape}, send_ts tz: {sends['send_ts'].dt.tz}")
print(f"conversions:  {conversions.shape}")
print(f"messages:     {messages.shape}")
print(f"ev_purchases: {ev_purchases.shape}, "
      f"ev_purchase_date dtype: {ev_purchases['ev_purchase_date'].dtype} "
      f"({type(ev_purchases['ev_purchase_date'].iloc[0]).__name__})")
"""
)

md(
    """
### `sends` — who was sent what message

Two seeded oddities to be aware of (don't fix them here — you'll handle them
downstream):

1. About 0.5% of rows are duplicated `(customer_id, message_id, send_ts)` tuples.
2. A couple of `message_id` values appear in `sends` but **not** in `messages`.
"""
)

code(
    """
sends.head(3)
"""
)

md(
    """
### `conversions` — who converted when

Three seeded oddities:

1. ~10% of conversions happen **more than `ATTRIBUTION_WINDOW_DAYS` days**
   after the customer's nearest prior send.
2. ~5% of conversions happen **before** the customer's first send.
3. A handful of conversions belong to customers who **never received a send**.

Plus an emergent one: because sends are clustered in time, a meaningful share
of conversions will have multiple sends within their attribution window — you'll
need to decide which send gets credit.
"""
)

code(
    """
conversions.head(3)
"""
)

md(
    """
### `ev_purchases` — who bought an EV on what date

Three seeded oddities:

1. About 30% of customers have an EV purchase row. The other 70% have **no row**.
2. Some EV purchase dates fall **after** sends to that customer. So
   "this customer has an EV" is true *now* but was false at send-time. The
   feature you build downstream must respect that.
3. A handful of `ev_purchases` rows belong to customers who never received a
   send.

Note: `ev_purchase_date` is a **`datetime.date`**, not a tz-aware timestamp.
You'll need to handle the type difference when you compare it to `send_ts`.
"""
)

code(
    """
ev_purchases.head(3)
"""
)

md(
    """
### `messages` — message metadata
"""
)

code(
    """
messages.head(3)
"""
)

md(
    """
### Gotcha cheat-sheet — counts of what the synthesis seeded

If any of these are zero or wildly off, something's broken. Run this cell
now and skim the numbers — your downstream code should find at least these
many cases.
"""
)

code(
    """
dup_sends = sends.duplicated(subset=["customer_id", "message_id", "send_ts"]).sum()
orphan_msg = (~sends["message_id"].isin(messages["message_id"])).sum()
ev_orphans = (~ev_purchases["customer_id"].isin(sends["customer_id"])).sum()
conv_no_sends = (~conversions["customer_id"].isin(sends["customer_id"])).sum()

conv_with_send_info = conversions.merge(
    sends.groupby("customer_id")["send_ts"].agg(["min", "max"]).reset_index(),
    on="customer_id",
    how="left",
)
conv_before_first = (conv_with_send_info["conversion_ts"] < conv_with_send_info["min"]).sum()

def _nearest_prior(row):
    if pd.isna(row["min"]):
        return np.nan
    cust_sends = sends.loc[sends["customer_id"] == row["customer_id"], "send_ts"]
    prior = cust_sends[cust_sends < row["conversion_ts"]]
    if prior.empty:
        return np.nan
    return (row["conversion_ts"] - prior.max()).total_seconds() / 86_400

sample = conv_with_send_info.sample(min(200, len(conv_with_send_info)), random_state=0)
deltas = sample.apply(_nearest_prior, axis=1)
share_out_of_window = (deltas > ATTRIBUTION_WINDOW_DAYS).mean()
est_out_of_window = int(share_out_of_window * len(conversions))

def _has_post_send_ev(cid, ev_date):
    cust_sends = sends.loc[sends["customer_id"] == cid, "send_ts"]
    if cust_sends.empty:
        return False
    sd = cust_sends.dt.tz_convert("UTC").dt.date
    return (sd < ev_date).any() and (sd >= ev_date).any()

post_send_evs = ev_purchases.apply(
    lambda r: _has_post_send_ev(r["customer_id"], r["ev_purchase_date"]), axis=1
).sum()

_cross = conversions.merge(sends[["customer_id", "send_ts"]], on="customer_id", how="inner")
_cross["delta"] = (_cross["conversion_ts"] - _cross["send_ts"]) / pd.Timedelta(days=1)
_in_window = _cross[(_cross["delta"] > 0) & (_cross["delta"] <= ATTRIBUTION_WINDOW_DAYS)]
multi_touch = (_in_window.groupby(["customer_id", "conversion_ts"]).size() > 1).sum()

print(f"Synthesis cheat-sheet (downstream code should find each of these):")
print(f"  #1 conversions out of attribution window (est.): ~{est_out_of_window}")
print(f"  #2 conversions before customer's first send:     {conv_before_first}")
print(f"  #3 EV-owners with post-send ev_purchase_date:    {post_send_evs}")
n_cust_with_sends = sends["customer_id"].nunique()
n_ev_in_sends = ev_purchases.loc[
    ev_purchases["customer_id"].isin(sends["customer_id"]), "customer_id"
].nunique()
missing_ev = n_cust_with_sends - n_ev_in_sends
print(f"  #4 missing-EV: {missing_ev} customers in sends have no ev_purchases row")
print(f"  #5 conversions with multiple in-window sends:    {multi_touch}")
print(f"  #6 duplicate send rows:                          {dup_sends}")
print(f"  #7a orphan message_ids (in sends, not messages): {orphan_msg}")
print(f"  #7b orphan customer_ids (ev, not in sends):      {ev_orphans}")
print(f"  #8 conversions for customers with no sends:      {conv_no_sends}")
print(f"  #9 timezone gotcha will surface in the has_ev_at_send join (Phase 3)")
"""
)

# ============================================================================
# T04 — Phase 1: define the grain
# ============================================================================

md(
    """
---

## Phase 1 — Define the grain

> **Stop and think.** What is one row of your modelling table going to be?
> Four candidates worth considering:
>
> - one row per **customer**
> - one row per **customer × day**
> - one row per **customer × send**
> - one row per **customer × campaign**
>
> Pick one in your head before scrolling.
"""
)

md(
    """
**Recommended grain: one row per send (customer × send).**

Reasoning: the *decision* being scored is "did this particular send drive a
conversion?" Each row in our feature table represents one such decision.

A customer-level grain throws away the time dimension and can't tell you
which send mattered. A customer × day grain collapses multiple same-day
sends. A customer × campaign grain is reasonable but coarser than we need.

Now build the base table.
"""
)

exercise(
    """
# Pandas
base_pd = sends.copy()
print("pandas base shape:", base_pd.shape)
print("unique customers:", base_pd["customer_id"].nunique())
base_pd.head(3)
""",
    """
# TODO: in pandas, build the base table from `sends`. Call it `base_pd`.
# Then print its shape and the number of unique customers.
""",
)

exercise(
    """
# Polars
base_pl = pl.from_pandas(sends)
print("polars base shape:", base_pl.shape)
print("unique customers:", base_pl["customer_id"].n_unique())
base_pl.head(3)
""",
    """
# TODO: in polars, build the base table from `sends`. Call it `base_pl`.
# Hint: `pl.from_pandas(...)` is the easiest way to start.
# Print its shape and the number of unique customers.
""",
)

exercise(
    """
# Equivalence check
assert base_pd.shape == base_pl.shape
print("pandas & polars base tables match:", base_pd.shape)
""",
    """
# TODO: assert that `base_pd` and `base_pl` have the same shape.
""",
)

md(
    """
### Gotcha #6 — duplicate sends

You've got duplicated `(customer_id, message_id, send_ts)` rows in the raw
data. Decide: drop them, keep them, or aggregate?

Default for this exercise: **drop duplicates**, on the assumption that they
represent the same logical event recorded twice. State this assumption in
your closing summary at the end of the notebook.
"""
)

exercise(
    """
dup_count = base_pd.duplicated(subset=["customer_id", "message_id", "send_ts"]).sum()
print(f"Duplicate sends found: {dup_count}")

# Pandas — drop dupes
sends_dedup_pd = (
    base_pd
    .drop_duplicates(subset=["customer_id", "message_id", "send_ts"])
    .reset_index(drop=True)
)

# Polars — drop dupes
sends_dedup_pl = base_pl.unique(subset=["customer_id", "message_id", "send_ts"], keep="first")

# Equivalence
assert len(sends_dedup_pd) == len(sends_dedup_pl)
print(f"After dedup: {len(sends_dedup_pd):,} rows in both libraries.")
""",
    """
# TODO: count the duplicate (customer_id, message_id, send_ts) rows in `base_pd`.
# Then produce `sends_dedup_pd` (pandas, no duplicates, reset index)
# and `sends_dedup_pl` (polars, no duplicates).
# Hint (polars): `base_pl.unique(subset=[...], keep="first")`.
# Assert the row counts match.
""",
)

# ============================================================================
# T05 — Phase 2: add the target
# ============================================================================

md(
    """
---

## Phase 2 — Add the target

> **Stop and think.** Should a conversion that happens 90 days after a send
> count as "this send drove it"?

Probably not. The relationship between an email today and a purchase three
months later is too tenuous to attribute. We define an **attribution window**
— a max number of days between send and conversion — and only label sends
positive if a conversion falls inside it.

`ATTRIBUTION_WINDOW_DAYS` is defined at the top of the notebook. Right now
it's `14` days. Try changing it after you finish the notebook and re-running
to see how the positive rate shifts.
"""
)

md(
    """
**Hint — stable per-row identity.** You need to mark *specific send rows*
as converted, not customer rows. Add a `send_idx` column to the dedup'd
sends so each row has a stable identity through the joins.
"""
)

exercise(
    """
# Pandas — attribution-window join
sends_idx_pd = sends_dedup_pd.reset_index().rename(columns={"index": "send_idx"})

joined_pd = sends_idx_pd.merge(
    conversions[["customer_id", "conversion_ts"]],
    on="customer_id",
    how="left",
)
joined_pd["delta_days"] = (
    (joined_pd["conversion_ts"] - joined_pd["send_ts"]) / pd.Timedelta(days=1)
)
in_window_pd = joined_pd[
    (joined_pd["delta_days"] > 0)
    & (joined_pd["delta_days"] <= ATTRIBUTION_WINDOW_DAYS)
]
print(f"Send-conversion pairs in window: {len(in_window_pd):,}")
in_window_pd.head(3)
""",
    """
# TODO (pandas):
# 1. Add a `send_idx` column to `sends_dedup_pd` (call the result `sends_idx_pd`).
# 2. Left-merge `sends_idx_pd` with `conversions[["customer_id", "conversion_ts"]]` on customer_id.
# 3. Compute `delta_days` = (conversion_ts - send_ts) in days.
# 4. Filter to rows where 0 < delta_days <= ATTRIBUTION_WINDOW_DAYS. Call it `in_window_pd`.
# 5. Print how many send-conversion pairs are in the window.
""",
)

exercise(
    """
# Polars — attribution-window join
sends_idx_pl = sends_dedup_pl.with_row_index("send_idx")

joined_pl = sends_idx_pl.join(
    pl.from_pandas(conversions[["customer_id", "conversion_ts"]]),
    on="customer_id",
    how="left",
)
joined_pl = joined_pl.with_columns(
    delta_days=(pl.col("conversion_ts") - pl.col("send_ts")).dt.total_seconds() / 86_400.0
)
in_window_pl = joined_pl.filter(
    (pl.col("delta_days") > 0) & (pl.col("delta_days") <= ATTRIBUTION_WINDOW_DAYS)
)
print(f"Send-conversion pairs in window (polars): {in_window_pl.shape[0]:,}")
in_window_pl.head(3)
""",
    """
# TODO (polars): translate the pandas attribution-window join into polars.
# Hint: `with_row_index("send_idx")` is the polars equivalent of `reset_index().rename(...)`.
# Hint: `.dt.total_seconds() / 86_400.0` is the cleanest way to express delta_days.
# Produce `in_window_pl`. Print its row count.
""",
)

exercise(
    """
# Equivalence
assert len(in_window_pd) == in_window_pl.shape[0]
print("In-window pair count matches across libraries.")
""",
    """
# TODO: assert that the in-window row counts match across pandas and polars.
""",
)

md(
    """
> **Stop and think.** A conversion has three sends within its 14-day window.
> Which send gets credit?

Common attribution rules:
- **Last-touch**: latest send before the conversion gets credit. Simple, biased toward recent.
- **First-touch**: earliest send before the conversion. Biased toward initial contact.
- **Even-split**: each send gets 1/k credit.

For this exercise we use **last-touch**: the most recent send before the
conversion is the one that gets credit, and earlier sends within the
window are labelled `converted=0`. Last-touch is the most common default
in marketing analytics and the easiest to defend without an experiment.
"""
)

exercise(
    """
# Pandas — last-touch dedupe
last_touch_pd = (
    in_window_pd
    .sort_values("send_ts")
    .groupby(["customer_id", "conversion_ts"], as_index=False)
    .tail(1)
)
attributed_send_idx_pd = set(last_touch_pd["send_idx"].tolist())

sends_with_target_pd = sends_idx_pd.copy()
sends_with_target_pd["converted"] = (
    sends_with_target_pd["send_idx"].isin(attributed_send_idx_pd).astype("int8")
)
print(f"Positive sends (pandas): {sends_with_target_pd['converted'].sum():,}")
""",
    """
# TODO (pandas): pick the LAST-TOUCH send for each (customer_id, conversion_ts) pair,
# then mark those specific send rows as converted=1, all others 0.
# Hint: sort by send_ts, group_by [customer_id, conversion_ts], take .tail(1).
# Produce `sends_with_target_pd` with a `converted` int8 column.
""",
)

exercise(
    """
# Polars — last-touch dedupe
last_touch_pl = (
    in_window_pl
    .sort("send_ts")
    .group_by(["customer_id", "conversion_ts"])
    .tail(1)
)
attributed_send_idx_pl = last_touch_pl["send_idx"].to_list()

sends_with_target_pl = sends_idx_pl.with_columns(
    converted=pl.col("send_idx").is_in(attributed_send_idx_pl).cast(pl.Int8)
)
print(f"Positive sends (polars): {sends_with_target_pl['converted'].sum():,}")
""",
    """
# TODO (polars): same last-touch logic in polars.
# Produce `sends_with_target_pl` with a `converted` Int8 column.
""",
)

exercise(
    """
# Equivalence + sanity asserts
assert sends_with_target_pd["converted"].sum() == sends_with_target_pl["converted"].sum()
assert sends_with_target_pd["converted"].isin([0, 1]).all()
assert len(sends_with_target_pd) == len(sends_dedup_pd)
print("Target column is binary, row count preserved, libraries agree.")
""",
    """
# TODO: assert that
#  - the pandas and polars converted-sums match,
#  - the target column is binary (only 0 and 1),
#  - the row count equals `len(sends_dedup_pd)`.
""",
)

md(
    """
### Gotcha #2 — what happened to the pre-send conversions?

Some conversions in `conversions` happened *before* the customer's first
send. These never appear as positive labels in our feature table — they
were excluded by the `delta_days > 0` filter.

That might be the right call (you can't credit a send for a conversion that
happened first), but it's worth surfacing the count so you know what's been
silently dropped.
"""
)

exercise(
    """
unattributed_conv = conversions.copy()
unattributed_conv["conversion_in_table"] = unattributed_conv["customer_id"].isin(
    sends_with_target_pd.loc[sends_with_target_pd["converted"] == 1, "customer_id"]
)
n_unattributed = (~unattributed_conv["conversion_in_table"]).sum()
print(f"Conversions whose customer has no positive send: {n_unattributed} of {len(conversions)}")
print("These are the union of gotchas #1 (out-of-window), #2 (pre-send), and #8 (no sends).")
""",
    """
# TODO: count how many rows in `conversions` belong to customers that have
# NO positive send in `sends_with_target_pd`. These are the silent drops.
""",
)

# ============================================================================
# T06 — Phase 3a: messages join
# ============================================================================

md(
    """
---

## Phase 3 — Join features

First the easy one: bring in the message metadata. This is a straight
left-join on `message_id`.

Always check the row count before and after — if your join causes row
inflation, it means `messages` has duplicate `message_id` values and you'll
need to dedupe before joining.
"""
)

exercise(
    """
# Pandas — join messages
n_before = len(sends_with_target_pd)
features_pd = sends_with_target_pd.merge(messages, on="message_id", how="left")
n_after = len(features_pd)
orphan_msg_count = features_pd["channel"].isna().sum()

print(f"Rows before join: {n_before:,}")
print(f"Rows after join:  {n_after:,}")
print(f"Orphan message_ids (left-side has no match in messages): {orphan_msg_count}")
assert n_after == n_before, "Row inflation — check messages for duplicate message_ids"
""",
    """
# TODO (pandas): left-join `messages` onto `sends_with_target_pd` on message_id.
# Produce `features_pd`. Print rows before/after and the orphan count.
# Assert no row inflation.
""",
)

exercise(
    """
# Polars — join messages
features_pl = sends_with_target_pl.join(pl.from_pandas(messages), on="message_id", how="left")
print(f"Rows after join (polars): {features_pl.shape[0]:,}")
assert features_pl.shape[0] == len(features_pd)
""",
    """
# TODO (polars): same join in polars. Produce `features_pl`.
# Assert row count matches `features_pd`.
""",
)

md(
    """
### Gotcha #7 — orphan `message_id`s

A handful of `message_id`s in `sends` aren't present in `messages`, so
their `channel`, `campaign`, and `subject_length` are now null. Options:

- **Drop those rows** if you don't trust unknown messages.
- **Impute** with a sentinel value (`channel = "unknown"`).
- **Leave the nulls** and rely on downstream preprocessing.

For this exercise: **leave as-is**, flag the count in the closing summary.
NB2 will decide on imputation strategy.
"""
)

# ============================================================================
# T07 — Phase 3b: point-in-time has_ev_at_send
# ============================================================================

md(
    """
> **Stop and think.** A customer bought an EV on 2024-03-15 and you sent
> them a marketing email on 2024-03-10. What should `has_ev_at_send` be?

`0`. At the moment the email was sent, the customer had not yet bought the
EV. If you set this to `1`, you've leaked information from the future into
your training data — your model will look amazing in development and fail
in production.

The naïve `LEFT JOIN ev_purchases ON customer_id` does exactly that wrong
thing. It joins the EV purchase to every send for that customer, regardless
of which came first. The fix is to **condition the comparison on time**:
only treat a customer as having an EV if their purchase date is strictly
before the send timestamp.

Plus a related gotcha: about 70% of customers have **no** `ev_purchases`
row at all. After the left join those become NULL. We assume "no record"
means "no EV" and `fillna(0)` accordingly — but state the assumption,
because in real life that may not be safe (the data could be incomplete).
"""
)

exercise(
    """
# Pandas — point-in-time has_ev_at_send
features_pd = features_pd.merge(ev_purchases, on="customer_id", how="left")

# Compare ev_purchase_date (a datetime.date) against send_ts.dt.date.
# Decision: we treat "day of send in UTC" as the comparison reference.
send_date_utc = features_pd["send_ts"].dt.tz_convert("UTC").dt.date

features_pd["has_ev_at_send"] = (
    features_pd["ev_purchase_date"].notna()
    & (features_pd["ev_purchase_date"] < send_date_utc)
).astype("int8")

features_pd = features_pd.drop(columns=["ev_purchase_date"])
print(f"has_ev_at_send=1: {features_pd['has_ev_at_send'].sum():,} of {len(features_pd):,}")
assert features_pd["has_ev_at_send"].isin([0, 1]).all()
assert features_pd["has_ev_at_send"].notna().all()
""",
    """
# TODO (pandas): build `has_ev_at_send` in a POINT-IN-TIME-CORRECT way.
# Steps:
# 1. Left-join `ev_purchases` onto `features_pd` on customer_id.
# 2. Compare `ev_purchase_date` (datetime.date) against the UTC date of `send_ts`.
#    Hint: `features_pd["send_ts"].dt.tz_convert("UTC").dt.date` gives you a Series of dates.
# 3. `has_ev_at_send` = 1 ONLY if `ev_purchase_date` exists AND is strictly before send_date.
#    Otherwise 0 (this implicitly handles the missing-EV case — state your assumption).
# 4. Drop the `ev_purchase_date` column after.
# 5. Assert the result is {0, 1} with no nulls.
""",
)

exercise(
    """
# Polars — point-in-time has_ev_at_send
features_pl = features_pl.join(pl.from_pandas(ev_purchases), on="customer_id", how="left")
features_pl = features_pl.with_columns(
    has_ev_at_send=(
        pl.col("ev_purchase_date").is_not_null()
        & (pl.col("ev_purchase_date") < pl.col("send_ts").dt.convert_time_zone("UTC").dt.date())
    ).cast(pl.Int8)
).drop("ev_purchase_date")

print(f"has_ev_at_send=1 (polars): {features_pl['has_ev_at_send'].sum():,}")
""",
    """
# TODO (polars): same point-in-time `has_ev_at_send` logic.
# Hint: `pl.col("send_ts").dt.convert_time_zone("UTC").dt.date()` extracts the UTC date.
# Hint: `.cast(pl.Int8)` at the end.
""",
)

exercise(
    """
# Equivalence
assert features_pd["has_ev_at_send"].sum() == features_pl["has_ev_at_send"].sum()
print("pandas & polars has_ev_at_send sums match.")
""",
    """
# TODO: assert that the pandas and polars has_ev_at_send sums match.
""",
)

md(
    """
### Leakage check

Verify there's no future leakage: every row where `has_ev_at_send == 1`
must have an `ev_purchase_date` strictly before the `send_ts`.
"""
)

exercise(
    """
# Leakage check (pandas)
check = features_pd.merge(ev_purchases, on="customer_id", how="left")
positives = check[check["has_ev_at_send"] == 1].copy()
positives["send_date_utc"] = positives["send_ts"].dt.tz_convert("UTC").dt.date

assert (positives["ev_purchase_date"] < positives["send_date_utc"]).all(), \\
    "Leakage detected: a positive has_ev_at_send precedes its ev_purchase_date"
print(f"Leakage check passed across {len(positives):,} positive rows.")
""",
    """
# TODO: build an explicit leakage check.
# Re-join `ev_purchases` so you can inspect the dates, then for every row
# where has_ev_at_send==1, assert that ev_purchase_date < send_date_utc.
""",
)

# ============================================================================
# T08 — Final integrity + persist
# ============================================================================

md(
    """
---

## Final integrity checks and handoff

Before writing to parquet, run a battery of asserts. If any of these fail,
fix the cause — don't disable the assert.
"""
)

exercise(
    """
features_final = features_pd.drop(columns=["send_idx"]).reset_index(drop=True)

assert len(features_final) == len(sends_dedup_pd)
assert not features_final.duplicated(subset=["customer_id", "message_id", "send_ts"]).any()
assert features_final["converted"].isin([0, 1]).all()
assert features_final["has_ev_at_send"].isin([0, 1]).all()
assert features_final[["converted", "has_ev_at_send"]].notna().all().all()

print("All integrity checks passed.")
print()
print("Final schema:")
print(features_final.dtypes.to_string())
print()
print("Final head:")
features_final.head()
""",
    """
# TODO: build the final feature table `features_final` by dropping the
# internal `send_idx` column from `features_pd`.
# Then assert:
#  - row count equals len(sends_dedup_pd)
#  - no duplicate (customer_id, message_id, send_ts)
#  - converted and has_ev_at_send are both binary {0,1} with no nulls
# Print the schema and head.
""",
)

exercise(
    """
features_final.to_parquet(OUTPUT_PATH, engine="pyarrow", index=False)

roundtrip = pd.read_parquet(OUTPUT_PATH)
assert roundtrip.shape == features_final.shape
assert list(roundtrip.dtypes) == list(features_final.dtypes)

print(f"Wrote {len(roundtrip):,} rows × {roundtrip.shape[1]} columns to {OUTPUT_PATH}")
print(f"Conversion rate (target prior): {roundtrip['converted'].mean():.3%}")
print(f"has_ev_at_send rate:             {roundtrip['has_ev_at_send'].mean():.3%}")
""",
    """
# TODO: write `features_final` to OUTPUT_PATH as parquet (pyarrow engine, no index).
# Then round-trip read it back and assert shape + dtypes match.
# Print the row count, target rate, and has_ev rate.
""",
)

# ============================================================================
# T09 — Closing summary
# ============================================================================

md(
    """
---

## Your judgement calls — write them down

You made (at least) four judgement calls in this notebook. Edit this cell
and fill in your own answers. NB2 will assume your handoff file embodies
these choices.

1. **Attribution window**: I used `ATTRIBUTION_WINDOW_DAYS = ___` days.
   Why this number? What would change with a longer / shorter window?

2. **Multi-touch attribution rule**: I picked **last-touch** because ___.
   When would first-touch or even-split be better?

3. **Missing EV → 0**: I assumed customers with no `ev_purchases` row are
   non-EV-owners. This relies on the source data being complete. If it's
   not, the model's `has_ev_at_send` feature will be systematically biased.

4. **Timestamp ↔ date comparison**: I compared `ev_purchase_date` against
   the **UTC date** of `send_ts`. A customer who bought an EV on the same
   calendar day in their local time as the send went UTC could end up
   classified either way depending on time zone. For this exercise that's
   acceptable; in production you'd resolve to the customer's local time.

**Next up:** NB2 picks up `data/nb1_features.parquet` and walks through
preprocessing, train/test split, and the first model.
"""
)


# ============================================================================
# Assemble + write both notebooks
# ============================================================================

def _write(cells: list, out: Path) -> None:
    nb = nbf.v4.new_notebook()
    nb["cells"] = cells
    nb["metadata"] = {
        "kernelspec": {
            "display_name": "Python 3",
            "language": "python",
            "name": "python3",
        },
        "language_info": {"name": "python", "version": "3.13"},
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w") as f:
        nbf.write(nb, f)
    print(f"Wrote {out} with {len(cells)} cells.")


_write(cells_exercise, OUT_EXERCISE)
_write(cells_solution, OUT_SOLUTION)
