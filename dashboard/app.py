from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Page configuration

st.set_page_config(page_title="Tennis Pricing Latency Analysis", layout="wide")

# Visual settings

palette = ["#CDB4DB", "#FFC8DD", "#FFAFCC", "#BDE0FE", "#A2D2FF"]
platform_colors = {"new_platform": "#A2D2FF", "legacy_platform": "#FFAFCC", "same_time": "#CDB4DB"}
platform_labels = {"new_platform": "New platform", "legacy_platform": "Legacy platform", "same_time": "Same timestamp"}
plotly_config = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]}


def style_figure(fig: go.Figure, height: int = 360) -> go.Figure:
    fig.update_layout(
        template="plotly_white",
        height=height,
        margin=dict(l=20, r=20, t=25, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        colorway=palette,
        font=dict(color="#30303A"),
        legend_title_text="",
        hoverlabel=dict(bgcolor="white")
    )

    fig.update_xaxes(gridcolor="rgba(205,180,219,0.25)", zerolinecolor="#CDB4DB")
    fig.update_yaxes(gridcolor="rgba(205,180,219,0.25)", zerolinecolor="#CDB4DB")

    return fig


# Database connection

app_dir = Path(__file__).resolve().parent
project_root = app_dir.parent if app_dir.name == "dashboard" else app_dir
analytics_path = project_root / "data" / "analytics.duckdb"

if not analytics_path.exists():
    st.error(
        f"DuckDB database not found: {analytics_path}. "
        "Run dbt build before starting the dashboard."
    )
    st.stop()

database_version = analytics_path.stat().st_mtime_ns


@st.cache_data(show_spinner=False)
def load_query(sql: str, database_mtime_ns: int) -> pd.DataFrame:
    """Execute a read-only DuckDB query and cache the resulting DataFrame."""
    del database_mtime_ns  # Used only to invalidate the cache after a dbt rebuild.
    with duckdb.connect(str(analytics_path), read_only=True) as con:
        return con.sql(sql).df()


def require_columns(dataframe: pd.DataFrame, required_columns: set[str], dataset_name: str) -> None:
    missing_columns = sorted(required_columns - set(dataframe.columns))
    if missing_columns:
        st.error(
            f"{dataset_name} is missing required columns: "
            f"{', '.join(missing_columns)}"
        )
        st.stop()


events = load_query(
    """
    select *
    from main_marts.fct_matched_market_events
    """,
    database_version
)

quality = load_query(
    """
    select *
    from main_marts.mart_data_quality_summary
    order by metric_order
    """,
    database_version
)

require_columns(
    events,
    {
        "competition_name",
        "market_type_name",
        "new_platform_advantage_seconds",
        "absolute_latency_seconds",
        "faster_platform"
    },
    "fct_matched_market_events"
)
require_columns(
    quality,
    {"metric_group", "metric_name", "metric_value", "metric_unit"},
    "mart_data_quality_summary"
)

quality_values = quality.set_index("metric_name")["metric_value"].to_dict()


def quality_value(metric_name: str, default: float = 0) -> float:
    value = quality_values.get(metric_name, default)
    return float(value) if pd.notna(value) else float(default)


# Header

st.title("Tennis Pricing Latency Analysis")
st.caption("Is the new platform faster in providing prices for tennis markets?")
st.caption("Public portfolio demo — included source data is fully synthetic.")
st.info(
    "Positive advantage means the new platform recorded the matched price "
    "event earlier. Negative advantage means the legacy platform was earlier."
)

# Sidebar filters

st.sidebar.header("Filters")
st.sidebar.caption("Leave a filter empty to include all values.")

competition_options = sorted(events["competition_name"].dropna().unique())
market_type_options = sorted(events["market_type_name"].dropna().unique())

selected_competitions = st.sidebar.multiselect("Competition", options=competition_options)
selected_market_types = st.sidebar.multiselect("Market type", options=market_type_options)

active_competitions = selected_competitions or competition_options
active_market_types = selected_market_types or market_type_options

filter_mask = (
        events["competition_name"].isin(active_competitions)
        & events["market_type_name"].isin(active_market_types)
)

filtered_events = events.loc[filter_mask].copy()

if filtered_events.empty:
    st.warning("No matched events satisfy the selected filters.")
    st.stop()

latency_display_limit = 5.0

if st.sidebar.button("Refresh dashboard data", use_container_width=True):
    st.cache_data.clear()
    st.rerun()

st.sidebar.caption(
    "Filters apply to Overview and Performance breakdown. "
    "Data-quality metrics describe the complete pipeline."
)

# Tabs

overview_tab, breakdown_tab, quality_tab = st.tabs(["Overview", "Performance breakdown", "Data quality"])

# Overview

with overview_tab:
    matched_events = len(filtered_events)
    median_advantage = filtered_events["new_platform_advantage_seconds"].median()
    median_absolute_latency = filtered_events["absolute_latency_seconds"].median()
    new_platform_faster_pct = (filtered_events["faster_platform"].eq("new_platform").mean() * 100)

    metric_col1, metric_col2, metric_col3, metric_col4 = st.columns(4)
    metric_col1.metric("Matched market events", f"{matched_events:,}", border=True)
    metric_col2.metric("Median new platform advantage", f"{median_advantage:.3f} s", border=True)
    metric_col3.metric("New platform faster", f"{new_platform_faster_pct:.1f}%", border=True)
    metric_col4.metric("Median absolute latency", f"{median_absolute_latency:.3f} s", border=True)

    winner_counts = (
        filtered_events["faster_platform"].value_counts()
        .reindex(["new_platform", "legacy_platform", "same_time"], fill_value=0)
    )
    winner_percentages = winner_counts / winner_counts.sum() * 100

    winner_figure = go.Figure(
        data=[
            go.Pie(
                labels=[platform_labels[platform] for platform in winner_counts.index],
                values=winner_counts.values,
                marker=dict(
                    colors=[platform_colors[platform] for platform in winner_counts.index],
                    line=dict(color="white", width=2)
                ),
                textinfo="label+percent",
                textposition="inside",
                hovertemplate="%{label}<br>Matched events: %{value:,}<br>Share: %{percent}<extra></extra>",
                sort=False
            )
        ]
    )

    winner_figure.update_layout(
        showlegend=False
    )
    winner_figure = style_figure(winner_figure, height=300)
    winner_figure.update_xaxes(showgrid=False)
    winner_figure.update_yaxes(showgrid=False)

    advantage_column = "new_platform_advantage_seconds"
    same_time_count = filtered_events["faster_platform"].eq("same_time").sum()
    displayed_events = filtered_events.loc[
        filtered_events[advantage_column].abs().le(latency_display_limit)
        & filtered_events["faster_platform"].ne("same_time")
        ]
    outside_range_count = (
            filtered_events[advantage_column].abs().gt(latency_display_limit)
            & filtered_events["faster_platform"].ne("same_time")
    ).sum()

    distribution_figure = go.Figure()
    bin_size = 2 * latency_display_limit / 40

    for platform in ["legacy_platform", "new_platform"]:
        platform_events = displayed_events.loc[displayed_events["faster_platform"].eq(platform), advantage_column]
        distribution_figure.add_histogram(
            x=platform_events, name=platform_labels[platform],
            marker_color=platform_colors[platform], opacity=0.9,
            xbins=dict(start=-latency_display_limit, end=latency_display_limit, size=bin_size),
            hovertemplate="Advantage: %{x:.3f} s<br>Matched events: %{y:,}<extra></extra>"
        )

    distribution_figure.update_layout(
        barmode="stack", bargap=0.04,
        xaxis_title="New platform advantage, seconds", yaxis_title="Matched events",
        xaxis_range=[-latency_display_limit, latency_display_limit],
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0)
    )
    distribution_figure = style_figure(distribution_figure, height=360)
    distribution_figure.update_xaxes(showgrid=False, zeroline=False)
    distribution_figure.update_yaxes(showgrid=False)

    left_column, right_column = st.columns([1, 2])

    with left_column:
        st.subheader("Which platform is faster?")
        st.plotly_chart(winner_figure, use_container_width=True, theme=None, config=plotly_config)
        same_time_pct = winner_counts["same_time"] / winner_counts.sum() * 100
        st.caption(
            f"New and legacy platform shares may appear to sum to less than 100% "
            f"because {same_time_pct:.1f}% of events were recorded at the same timestamp. "
            "Displayed percentages are rounded."
        )

    with right_column:
        st.subheader("Distribution of platform advantage")
        st.plotly_chart(distribution_figure, use_container_width=True, theme=None, config=plotly_config)
        st.caption(
            f"The chart displays non-tied events within ±{latency_display_limit:.1f} seconds. "
            f"{outside_range_count:,} events fall outside this range and "
            f"{same_time_count:,} same-timestamp events are excluded."
        )

# Performance breakdown

with breakdown_tab:
    competition_summary = (
        filtered_events.groupby("competition_name", as_index=False)
        .agg(
            matched_events=("new_platform_advantage_seconds", "size"),
            median_advantage_seconds=("new_platform_advantage_seconds", "median"),
            average_advantage_seconds=("new_platform_advantage_seconds", "mean"),
            median_absolute_latency_seconds=("absolute_latency_seconds", "median"),
            new_platform_faster_pct=("faster_platform", lambda values: values.eq("new_platform").mean() * 100)
        )
        .sort_values("median_advantage_seconds")
    )

    competition_summary["median_leader"] = (
        competition_summary["median_advantage_seconds"].ge(0)
        .map({True: "new_platform", False: "legacy_platform"})
    )
    competition_summary["win_rate_leader"] = (
        competition_summary["new_platform_faster_pct"].ge(50)
        .map({True: "new_platform", False: "legacy_platform"})
    )

    category_order = competition_summary["competition_name"].tolist()

    median_figure = px.bar(
        competition_summary, x="median_advantage_seconds", y="competition_name",
        orientation="h", color="median_leader", color_discrete_map=platform_colors,
        # text="median_advantage_seconds",
        hover_data={
            "matched_events": ":,",
            "new_platform_faster_pct": ":.1f",
            "average_advantage_seconds": ":.3f",
            "median_leader": False
        },
        labels={
            "competition_name": "",
            "median_advantage_seconds": "Median advantage, seconds",
            "matched_events": "Matched events",
            "new_platform_faster_pct": "New platform faster, %",
            "average_advantage_seconds": "Average advantage, seconds"
        },
    )
    median_figure.add_vline(x=0, line_dash="dash", line_color="#CDB4DB")
    median_figure.update_yaxes(categoryorder="array", categoryarray=category_order)
    median_figure.update_layout(showlegend=False)
    median_figure = style_figure(median_figure, height=410)
    median_figure.update_xaxes(showgrid=False, zeroline=False)
    median_figure.update_yaxes(showgrid=False)

    win_rate_figure = px.bar(
        competition_summary,
        x="new_platform_faster_pct",
        y="competition_name",
        orientation="h",
        color="win_rate_leader",
        color_discrete_map=platform_colors,
        hover_data={
            "matched_events": ":,",
            "median_absolute_latency_seconds": ":.3f",
            "win_rate_leader": False
        },
        labels={
            "competition_name": "",
            "new_platform_faster_pct": "New platform faster, %",
            "matched_events": "Matched events",
            "median_absolute_latency_seconds": "Median absolute latency, seconds",
        }
    )
    win_rate_figure.update_xaxes(range=[0, 100])
    win_rate_figure.update_yaxes(categoryorder="array", categoryarray=category_order)
    win_rate_figure.update_layout(showlegend=False)
    win_rate_figure = style_figure(win_rate_figure, height=410)
    win_rate_figure.update_xaxes(showgrid=False, zeroline=False)
    win_rate_figure.update_yaxes(showgrid=False)

    left_column, right_column = st.columns(2)

    with left_column:
        st.subheader("Median advantage by competition")
        st.plotly_chart(median_figure, use_container_width=True, theme=None, config=plotly_config)

    with right_column:
        st.subheader("New platform win rate")
        st.plotly_chart(win_rate_figure, use_container_width=True, theme=None, config=plotly_config)

    extreme_competitions = competition_summary.loc[
        (competition_summary["new_platform_faster_pct"] < 10) | (competition_summary["new_platform_faster_pct"] > 90)
        ]

    if not extreme_competitions.empty:
        competition_names = ", ".join(extreme_competitions["competition_name"].tolist())
        st.warning(
            f"Strongly different performance detected for {competition_names}. "
            "Review these segments separately to confirm that the result is "
            "not driven by matching or coverage differences."
        )

    display_summary = competition_summary.drop(
        columns=["median_leader", "win_rate_leader"]
    ).sort_values("median_advantage_seconds", ascending=False)

    with st.expander("View competition summary data"):
        st.dataframe(
            display_summary, use_container_width=True, hide_index=True,
            column_config={
                "matched_events": st.column_config.NumberColumn(
                    "Matched events", format="%d"
                ),
                "median_advantage_seconds": st.column_config.NumberColumn(
                    "Median advantage, s", format="%.3f"
                ),
                "average_advantage_seconds": st.column_config.NumberColumn(
                    "Average advantage, s", format="%.3f"
                ),
                "median_absolute_latency_seconds": st.column_config.NumberColumn(
                    "Median absolute latency, s", format="%.3f"
                ),
                "new_platform_faster_pct": st.column_config.NumberColumn(
                    "New platform faster, %", format="%.1f"
                ),
            },
        )
        st.download_button(
            "Download competition summary", data=display_summary.to_csv(index=False),
            file_name="competition_summary.csv", mime="text/csv", use_container_width=True
        )

# Data quality

with quality_tab:
    classified_rows = quality_value("classified_price_rows")
    clean_rows = quality_value("clean_price_rows")
    excluded_rows = quality_value("excluded_price_rows")

    quality_col1, quality_col2, quality_col3, quality_col4 = st.columns(4)
    quality_col1.metric(
        "Clean price records", f'{quality_value("clean_price_percentage"):.1f}%', border=True
    )
    quality_col2.metric(
        "Matching coverage", f'{quality_value("combined_matching_coverage_percentage"):.1f}%', border=True
    )
    quality_col3.metric(
        "Excluded price records", f"{excluded_rows:,.0f}", border=True
    )
    quality_col4.metric(
        "Invalid heartbeat intervals", f'{quality_value("invalid_heartbeat_intervals"):,.0f}', border=True
    )

    pipeline_data = pd.DataFrame(
        {
            "stage": [
                "Classified price records",
                "Clean price records",
                "Matched event pairs"
            ],
            "rows": [
                quality_value("classified_price_rows"),
                quality_value("clean_price_rows"),
                quality_value("matched_pairs")
            ],
            "color": ["classified", "clean", "matched"]
        }
    )

    pipeline_figure = px.bar(
        pipeline_data, x="rows", y="stage",
        orientation="h", text="rows", color="color",
        color_discrete_map={
            "classified": "#CDB4DB",
            "clean": "#BDE0FE",
            "matched": "#A2D2FF"
        },
        labels={"rows": "Rows", "stage": ""}
    )

    pipeline_figure.update_traces(texttemplate="%{text:,.0f}", textposition="outside", cliponaxis=False)
    pipeline_figure.update_layout(showlegend=False)
    pipeline_figure = style_figure(pipeline_figure, height=310)
    pipeline_figure.update_xaxes(showgrid=False, zeroline=False)
    pipeline_figure.update_yaxes(showgrid=False)

    issue_data = pd.DataFrame(
        {
            "reason": [
                "Missing price", "Out of range", "Conflicting record", "Duplicate record", "Heartbeat outage"
            ],
            "rows": [
                quality_value("missing_price_rows"), quality_value("out_of_range_price_rows"),
                quality_value("conflicting_record_rows"), quality_value("duplicate_rows_excluded"),
                quality_value("heartbeat_rows_excluded")
            ],
        }
    ).sort_values("rows")

    issue_figure = px.bar(
        issue_data, x="rows", y="reason",
        orientation="h", text="rows",
        color_discrete_sequence=["#FFC8DD"],
        labels={"rows": "Excluded rows", "reason": ""}
    )
    issue_figure.update_traces(
        texttemplate="%{text:,.0f}", textposition="outside", cliponaxis=False,
        marker_line_color="#FFAFCC", marker_line_width=0.7
    )
    issue_figure = style_figure(issue_figure, height=310)
    issue_figure.update_xaxes(showgrid=False, zeroline=False)
    issue_figure.update_yaxes(showgrid=False)

    left_column, right_column = st.columns(2)

    with left_column:
        st.subheader("Data volume by pipeline stage")
        st.plotly_chart(pipeline_figure, use_container_width=True, theme=None, config=plotly_config)
        st.caption(
            "Matched pairs require a comparable event on both platforms, so "
            "they are not directly equivalent to clean price rows."
        )

    with right_column:
        st.subheader("Primary exclusion reasons")
        st.plotly_chart(issue_figure, use_container_width=True, theme=None, config=plotly_config)
        st.caption(
            "Each excluded price record is assigned to exactly one primary reason. "
            "The bars therefore sum to the total number of excluded price records."
        )

    coverage_data = pd.DataFrame(
        {
            "metric": ["Legacy platform changes matched", "New platform changes matched", "Combined matching coverage"
            ],
            "percentage": [
                quality_value("legacy_changes_matched_percentage"),
                quality_value("new_changes_matched_percentage"),
                quality_value("combined_matching_coverage_percentage")
            ],
            "color": ["legacy_platform", "new_platform", "same_time"]
        }
    )

    coverage_figure = px.bar(
        coverage_data, x="percentage", y="metric",
        orientation="h", text="percentage",
        color="color", color_discrete_map=platform_colors,
        labels={"percentage": "Coverage, %", "metric": ""}
    )
    coverage_figure.update_traces(texttemplate="%{text:.1f}%", textposition="inside")
    coverage_figure.update_xaxes(range=[0, 100])
    coverage_figure.update_layout(showlegend=False)
    coverage_figure = style_figure(coverage_figure, height=300)
    coverage_figure.update_xaxes(showgrid=False, zeroline=False)
    coverage_figure.update_yaxes(showgrid=False)

    st.subheader("Matching coverage")
    st.plotly_chart(coverage_figure, use_container_width=True, theme=None, config=plotly_config)

    total_invalid_seconds = quality_value("total_invalid_heartbeat_seconds")
    if total_invalid_seconds:
        st.caption(
            "Heartbeat monitoring detected "
            f"{quality_value('invalid_heartbeat_intervals'):,.0f} invalid "
            f"intervals totalling {total_invalid_seconds / 3600:.2f} hours."
        )

    with st.expander("View complete data-quality mart"):
        st.dataframe(
            quality[["metric_group", "metric_name", "metric_value", "metric_unit"]],
            use_container_width=True, hide_index=True
        )
