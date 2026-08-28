from __future__ import annotations

from pathlib import Path
import csv
import random
from datetime import datetime, timedelta

ROOT = Path(__file__).resolve().parents[1]
SEEDS = ROOT / "seeds"
SEEDS.mkdir(parents=True, exist_ok=True)
random.seed(42)


def write_csv(name: str, header: list[str], rows: list[list[object]]) -> None:
    with (SEEDS / name).open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


# Public labels are deliberately generic.
sources = [[1, "legacy_platform"], [2, "new_platform"]]
competitions = [[i, f"Competition {chr(64+i)}"] for i in range(1, 7)]
market_types = [[1, "Match Winner"], [2, "Total Games"], [3, "Game Handicap"]]
selection_types = [[1, "Home"], [2, "Away"], [3, "Over"], [4, "Under"]]

write_csv("source.csv", ["id", "name"], sources)
write_csv("competition.csv", ["id", "name"], competitions)
write_csv("market_type.csv", ["id", "name"], market_types)
write_csv("selection_type.csv", ["id", "name"], selection_types)

base = datetime(2026, 1, 10, 10, 0, 0)

# Heartbeats: every second, with two deliberate gaps to demonstrate reliability filtering.
heartbeat_rows: list[list[object]] = []
for source_id in (1, 2):
    t = base - timedelta(minutes=30)
    end = base + timedelta(hours=2)
    tick = 0
    while t <= end:
        # Skip several seconds at different moments for each platform.
        if (source_id == 1 and tick == 1700) or (source_id == 2 and tick == 4200):
            t += timedelta(seconds=5)
        heartbeat_rows.append([
            source_id,
            int(t.timestamp() * 1_000_000),
            "HEARTBEAT",
        ])
        t += timedelta(seconds=1)
        tick += 1
write_csv("heartbeat.csv", ["source_id", "time_created", "value"], heartbeat_rows)

# Simple event-state demo data. It is included to preserve the source schema, although
# the latency marts do not depend on it.
event_state_rows: list[list[object]] = []

# Five segments are mildly favorable to the new platform; one is intentionally anomalous.
advantage_profile = {1: 0.40, 2: 0.28, 3: 0.17, 4: 0.32, 5: 0.12, 6: -2.35}

price_rows: list[list[object]] = []
match_id = 10_000
market_id = 90_000

for competition_id in range(1, 7):
    for match_index in range(5):
        match_id += 1
        match_start = base + timedelta(minutes=(competition_id - 1) * 8 + match_index)
        event_state_rows.extend([
            [match_id, "BETWEEN_POINTS", (match_start - timedelta(minutes=3)).isoformat(sep=" ", timespec="milliseconds")],
            [match_id, "POINT_IS_PLAYING", (match_start - timedelta(minutes=2, seconds=40)).isoformat(sep=" ", timespec="milliseconds")],
        ])

        for market_type_id in (1, 2, 3):
            market_id += 1
            if market_type_id == 1:
                selections = [(1, [0.46, 0.49, 0.44, 0.52, 0.55, 0.50]),
                              (2, [0.54, 0.51, 0.56, 0.48, 0.45, 0.50])]
            else:
                selections = [(3, [0.51, 0.48, 0.53, 0.50, 0.47, 0.55]),
                              (4, [0.49, 0.52, 0.47, 0.50, 0.53, 0.45])]

            for selection_type_id, trajectory in selections:
                # Both feeds begin from the same initial state.
                initial_time = match_start - timedelta(minutes=12)
                for source_id in (1, 2):
                    price_rows.append([
                        match_id, competition_id,
                        match_start.isoformat(sep=" ", timespec="seconds"),
                        source_id, market_id, market_type_id, selection_type_id,
                        initial_time.isoformat(sep=" ", timespec="milliseconds"),
                        trajectory[0],
                    ])

                for step, new_price in enumerate(trajectory[1:], start=1):
                    event_time = match_start - timedelta(minutes=10) + timedelta(seconds=step * 42)
                    advantage = random.gauss(advantage_profile[competition_id], 0.35)
                    legacy_time = event_time
                    # Definition used later: legacy timestamp - new timestamp.
                    new_time = event_time - timedelta(seconds=advantage)

                    price_rows.append([
                        match_id, competition_id,
                        match_start.isoformat(sep=" ", timespec="seconds"),
                        1, market_id, market_type_id, selection_type_id,
                        legacy_time.isoformat(sep=" ", timespec="milliseconds"),
                        new_price,
                    ])
                    price_rows.append([
                        match_id, competition_id,
                        match_start.isoformat(sep=" ", timespec="seconds"),
                        2, market_id, market_type_id, selection_type_id,
                        new_time.isoformat(sep=" ", timespec="milliseconds"),
                        new_price,
                    ])

# Deliberately inject a few quality issues so the cleaning models are demonstrable.
price_rows.append([99_001, 1, base.isoformat(sep=" "), 1, 199_001, 1, 1,
                   (base + timedelta(minutes=1)).isoformat(sep=" ", timespec="milliseconds"), ""])
price_rows.append([99_002, 2, base.isoformat(sep=" "), 2, 199_002, 3, 3,
                   (base + timedelta(minutes=2)).isoformat(sep=" ", timespec="milliseconds"), 52.0])

# Exact duplicate of an existing row.
price_rows.append(price_rows[20].copy())

# Conflicting values for the same series and timestamp.
conflict_ts = (base + timedelta(minutes=3)).isoformat(sep=" ", timespec="milliseconds")
for value in (0.31, 0.67):
    price_rows.append([99_003, 3, base.isoformat(sep=" "), 1, 199_003, 1, 1, conflict_ts, value])

write_csv(
    "price.csv",
    ["match_id", "competition_id", "match_start", "source_id", "market_id",
     "market_type_id", "selection_type_id", "created_at", "price"],
    price_rows,
)
write_csv("event_states.csv", ["match_id", "event_phase", "created_at"], event_state_rows)

print(f"Generated {len(price_rows):,} synthetic price rows and {len(heartbeat_rows):,} heartbeat rows.")
