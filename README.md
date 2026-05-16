# codetestprep — marketing-model exercise series

A three-notebook teaching series on building a marketing response model end-to-end. The exercises are deliberately structured to surface the judgement calls (attribution windows, point-in-time correctness, missing-as-zero, last-touch attribution, join cardinality) that beginners typically discover only after a model has gone to production with leakage.

## Status

| Notebook | Topic | State |
|---|---|---|
| `notebooks/01_data_join.ipynb` | Joining the data, deciding the grain, adding the target, joining features | available |
| `notebooks/02_*` | Preprocessing + first model | planned |
| `notebooks/03_*` | So-what / business read | planned |

## Setup

Requires Python 3.13 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run jupyter lab
```

Open `notebooks/01_data_join.ipynb` and work top-to-bottom. The notebook expects to be run from `notebooks/` (the path-resolution helper walks up to find `pyproject.toml`, so it also works from `notebooks/perso/`).

## How the exercise notebooks work

Each exercise notebook follows the same shape:

1. **Phase 0 — load the data.** One call to `codetestprep.synth.load_synthetic_marketing_data(seed=42)` returns four pandas DataFrames: `sends`, `conversions`, `messages`, `ev_purchases`. The data is deterministic given the seed and is regenerated in-memory on every run. Nothing is read from disk.

2. **Gotcha cheat-sheet.** A diagnostic cell that counts how many instances of each seeded irregularity the data contains. If the student's downstream code finds fewer cases, something's wrong.

3. **Exercises.** Markdown cells set the prompt and ask "stop and think" questions; code cells are marked `# TODO` for the student to fill in. Every dataframe operation is requested twice — once in pandas, once in polars — followed by a small equivalence assertion.

4. **Persist.** Notebook 1 writes `data/nb1_features.parquet` for NB2 to pick up. The `data/` directory is gitignored.

## Repo layout

```
src/codetestprep/synth.py        # synthetic marketing data — the source of truth
notebooks/                       # student exercise notebooks (committed)
notebooks/perso/                 # instructor solutions (gitignored)
scripts/build_nb_01_data_join.py # builder — single source for exercise + solution
artifacts/tickets/WORK-001-.../  # ticket / design / plan for NB1
data/                            # parquet outputs (gitignored)
```

## Regenerating the notebooks

The exercise and solution notebooks are both generated from a single builder script — they are not authored directly. Editing a notebook by hand will be overwritten on the next build.

```bash
uv run python scripts/build_nb_01_data_join.py
```

This writes `notebooks/01_data_join.ipynb` (exercise, committed) and `notebooks/perso/01_data_join.ipynb` (solution, gitignored).

## Synthetic data

All data is synthesised in-process via `codetestprep.synth`. The synthesis deliberately seeds nine irregularities for the student to find and handle:

1. Conversions more than `ATTRIBUTION_WINDOW_DAYS` after their nearest prior send.
2. Conversions before the customer's first send.
3. EV purchase dates that fall after some of the customer's sends (point-in-time correctness).
4. Customers with no `ev_purchases` row at all (missing-as-zero decision).
5. Multiple sends within one conversion's window (multi-touch attribution).
6. Duplicate `(customer_id, message_id, send_ts)` rows.
7. Orphan join keys on both sides — `message_id`s in `sends` not in `messages`, and `customer_id`s in `ev_purchases` not in `sends`.
8. Conversions for customers with no sends.
9. Timezone vs date type mismatch — `send_ts` is tz-aware UTC, `ev_purchase_date` is a plain `datetime.date`.

Defaults (`seed=42`): ~5,000 customers, ~20,000 sends, ~1,000 conversions, ~1,500 EV-owning customers, 30 messages. All knobs are keyword args on `load_synthetic_marketing_data`.
