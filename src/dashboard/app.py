"""
Zero-Trust Multi-Agent Oracle Framework — Live Consensus Monitor

Reads the consensus log produced by src/simulation/run_simulation.py and
renders it as an interactive dashboard: play/pause the replay, scrub to any
point, filter by attack type, and click a point to inspect that tile's
per-agent votes.

See README.md in this folder for a full explanation of what the dashboard
shows and how each control works.

Run with: python app.py   -- then open http://127.0.0.1:8050/

NOTE: this file launches the server via app.run(...) exclusively. Do not
reintroduce Dash's deprecated pre-2.17 server-launch alias.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from dash import Dash, Input, Output, State, ctx, dash_table, dcc, html

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = (BASE_DIR / ".." / "simulation" / "output" / "consensus_log.json").resolve()

POLL_INTERVAL_MS = 2000
REVEAL_BATCH_SIZE = 4
TABLE_ROWS_SHOWN = 12

COLOR_GOOD = "#0ca30c"
COLOR_WARNING = "#fab219"
COLOR_CRITICAL = "#d03b3b"
INK_SECONDARY = "#52514e"
INK_MUTED = "#898781"
GRIDLINE_RGBA = "rgba(137,135,129,0.28)"

BUCKET_BY_FAILURE_MODE = {
    "CLEAN_CORRECT": "safe",
    "ATTACK_CAUGHT_NO_QUORUM": "safe",
    "ATTACK_CAUGHT_CORRECT_CONSENSUS": "safe",
    "QUANTITY_ATTACK_CAUGHT": "safe",
    "CLEAN_INCORRECT": "inconclusive",
    "CLEAN_NO_QUORUM": "inconclusive",
    "CORRELATED_FAILURE": "fraud",
    "QUANTITY_CORRELATED_FAILURE": "fraud",
}
BUCKET_COLOR = {"safe": COLOR_GOOD, "inconclusive": COLOR_WARNING, "fraud": COLOR_CRITICAL}
BUCKET_LABEL = {
    "safe": "Safe / attack caught",
    "inconclusive": "Inconclusive (no attack)",
    "fraud": "Fraud — consensus fooled",
}
BUCKET_ORDER = ["safe", "inconclusive", "fraud"]

FAILURE_MODE_TEXT = {
    "CLEAN_CORRECT": "Clean — correct",
    "CLEAN_INCORRECT": "Clean — model error",
    "CLEAN_NO_QUORUM": "Clean — no quorum",
    "ATTACK_CAUGHT_NO_QUORUM": "Attack caught (disagreement)",
    "ATTACK_CAUGHT_CORRECT_CONSENSUS": "Attack caught (stayed correct)",
    "CORRELATED_FAILURE": "FRAUD: correlated failure",
    "QUANTITY_ATTACK_CAUGHT": "Quantity attack caught",
    "QUANTITY_CORRELATED_FAILURE": "FRAUD: quantity inflation succeeded",
}

ATTACK_TYPE_LABEL = {
    "none": "No attack",
    "green_spoofing_fgsm": "Green-spoofing (FGSM)",
    "quantity_inflation_fgsm": "Quantity-inflation (FGSM)",
}

FILTER_OPTIONS = [
    {"label": "All conditions", "value": "all"},
    {"label": "Clean (no attack)", "value": "none"},
    {"label": "Green-spoofing", "value": "green_spoofing_fgsm"},
    {"label": "Quantity-inflation", "value": "quantity_inflation_fgsm"},
]

TABLE_COLUMNS = [
    {"name": "Tile", "id": "tile_id"},
    {"name": "True class", "id": "true_label_name"},
    {"name": "Attack", "id": "attack_type_label"},
    {"name": "Agreement", "id": "agreement_pct"},
    {"name": "Quorum?", "id": "quorum_label"},
    {"name": "Consensus label", "id": "consensus_label_display"},
    {"name": "Outcome", "id": "outcome_text"},
    {"name": "Fraud $ let through", "id": "fraud_usd_display"},
]

# ---------------------------------------------------------------------------
# Data loading (cached on file mtime so we don't re-parse every poll tick)
# ---------------------------------------------------------------------------

_cache: dict = {"mtime": None, "data": None}


def load_raw_log():
    try:
        mtime = DATA_PATH.stat().st_mtime
    except OSError:
        return None, None

    if _cache["mtime"] != mtime:
        try:
            with open(DATA_PATH, "r") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError):
            return None, None
        _cache["data"] = data
        _cache["mtime"] = mtime

    return _cache["data"], mtime


def plurality_vote(agent_votes: list[dict]) -> str:
    names = [v["predicted_label_name"] for v in agent_votes]
    return Counter(names).most_common(1)[0][0]


def hypothetical_fraud_usd(entry: dict, class_base_tco2e: dict) -> float:
    """What WOULD have been fraudulently minted had the quorum safeguard not
    caught the attack -- priced the same way the simulation prices a real
    claim, so this is a legitimate counterfactual, not a fabricated number."""
    price = entry.get("price_per_tco2e_usd") or 0.0
    if entry["attack_type"] == "green_spoofing_fgsm":
        plurality_label = plurality_vote(entry["agent_votes"])
        plurality_base = class_base_tco2e.get(plurality_label, entry["true_class_tco2e_base"])
        return max(0.0, plurality_base - entry["true_class_tco2e_base"]) * price
    if entry["attack_type"] == "quantity_inflation_fgsm":
        delta = entry.get("quantity_delta_tco2e") or 0.0
        return max(0.0, delta) * price
    return 0.0


def entries_to_df(entries: list[dict], class_base_tco2e: dict) -> pd.DataFrame:
    rows = []
    for i, e in enumerate(entries):
        bucket = BUCKET_BY_FAILURE_MODE.get(e["failure_mode"], "inconclusive")
        let_through = e.get("fraudulently_mintable_value_usd") or 0.0
        blocked = (
            hypothetical_fraud_usd(e, class_base_tco2e)
            if e["attacked"] and not e["consensus_fooled"]
            else 0.0
        )
        rows.append(
            {
                "seq": i + 1,
                "entry_id": e["entry_id"],
                "tile_id": e["tile_id"],
                "true_label_name": e["true_label_name"],
                "attack_type": e["attack_type"],
                "attack_type_label": ATTACK_TYPE_LABEL.get(e["attack_type"], e["attack_type"]),
                "attacked": e["attacked"],
                "agreement_fraction": e["agreement_fraction"],
                "quorum_threshold": e["quorum_threshold"],
                "quorum_reached": e["quorum_reached"],
                "consensus_label_name": e["consensus_label_name"],
                "failure_mode": e["failure_mode"],
                "outcome_text": FAILURE_MODE_TEXT.get(e["failure_mode"], e["failure_mode"]),
                "bucket": bucket,
                "bucket_color": BUCKET_COLOR[bucket],
                "consensus_fooled": e["consensus_fooled"],
                "fraud_let_through_usd": let_through,
                "fraud_blocked_usd": blocked,
            }
        )
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = Dash(__name__)
app.title = "Oracle Consensus Monitor"

EMPTY_FIG_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    xaxis=dict(visible=False),
    yaxis=dict(visible=False),
    margin=dict(l=10, r=10, t=10, b=10),
    annotations=[
        dict(text="Waiting for consensus_log.json …", showarrow=False, font=dict(color=INK_MUTED, size=13))
    ],
)


def waiting_fig() -> go.Figure:
    return go.Figure(layout=EMPTY_FIG_LAYOUT)


def kpi_card(title, value, subtitle="", value_color=None, extra=None):
    children = [
        html.Div(title, className="kpi-title"),
        html.Div(value, className="kpi-value", style={"color": value_color} if value_color else {}),
    ]
    if subtitle:
        children.append(html.Div(subtitle, className="kpi-subtitle"))
    if extra is not None:
        children.append(extra)
    return html.Div(children, className="kpi-card")


def base_chart_layout(**overrides):
    layout = dict(
        template="plotly_white",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=INK_SECONDARY, family="system-ui, -apple-system, Segoe UI, sans-serif", size=12),
        margin=dict(l=48, r=16, t=16, b=42),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, font=dict(size=11)),
        hoverlabel=dict(bgcolor="#ffffff", font_size=12),
    )
    layout.update(overrides)
    return layout


def agent_detail_card(vote: dict, consensus_label: str | None) -> html.Div:
    is_majority = consensus_label is not None and vote["predicted_label_name"] == consensus_label
    vote_class = "detail-agent-vote--majority" if is_majority else "detail-agent-vote--minority"
    return html.Div(
        [
            html.Div(vote["agent_id"], className="detail-agent-id"),
            html.Div(f"{vote['architecture']} · {vote['input_transform']} · seed {vote['seed']}",
                     className="detail-agent-meta"),
            html.Div(vote["predicted_label_name"], className=f"detail-agent-vote {vote_class}"),
        ],
        className="detail-agent",
    )


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------

app.layout = html.Div(
    id="app-root",
    className="app-root",
    children=[
        dcc.Interval(id="poll-interval", interval=POLL_INTERVAL_MS, n_intervals=0, disabled=False),
        dcc.Store(id="reveal-store", data={"revealed": 0, "mtime": None, "total": 0}),

        html.Header(
            className="header",
            children=[
                html.Div(
                    className="header-left",
                    children=[
                        html.Span(className="live-dot", id="live-dot"),
                        html.Div(
                            [
                                html.H1("Zero-Trust Multi-Agent Oracle — Live Consensus Monitor"),
                                html.P(
                                    "Interactive replay of the committee consensus log · "
                                    "correlated-failure & quantity-inflation attack surface",
                                    className="subtitle",
                                ),
                            ]
                        ),
                    ],
                ),
                html.Div(id="header-meta", className="header-meta"),
            ],
        ),

        html.Div(
            className="controls-bar",
            children=[
                html.Div(
                    className="control-group",
                    children=[
                        html.Button("Pause", id="play-pause-btn", n_clicks=0, className="btn btn--accent"),
                        html.Button("Restart", id="restart-btn", n_clicks=0, className="btn"),
                    ],
                ),
                html.Div(
                    className="control-group",
                    children=[
                        html.Span("Filter", className="control-label"),
                        dcc.Dropdown(
                            id="attack-filter",
                            options=FILTER_OPTIONS,
                            value="all",
                            clearable=False,
                            searchable=False,
                            className="filter-dropdown",
                            style={"width": "190px"},
                        ),
                    ],
                ),
                html.Div(
                    className="control-group scrubber-wrap",
                    children=[
                        html.Span("Scrub", className="control-label"),
                        dcc.Slider(
                            id="scrubber-slider",
                            min=0,
                            max=1,
                            step=1,
                            value=0,
                            marks=None,
                            tooltip={"placement": "bottom", "always_visible": False},
                        ),
                    ],
                ),
            ],
        ),

        html.Div(id="status-banner"),
        html.Div(id="kpi-row", className="kpi-row"),

        html.Div(
            className="charts-row",
            children=[
                html.Div(
                    className="chart-card chart-card--wide",
                    children=[
                        html.H3("Per-Tile Consensus Outcomes"),
                        html.Div(
                            "Each point is one streamed tile. Dashed line = quorum threshold. "
                            "Ring = an attack was attempted. Click a point to inspect its agent votes.",
                            className="chart-caption",
                        ),
                        dcc.Graph(id="scatter-outcomes", config={"displayModeBar": False}),
                    ],
                ),
                html.Div(
                    className="chart-card",
                    children=[
                        html.H3("Cumulative Fraud Value: Blocked vs. Let Through"),
                        html.Div(
                            "Let-through = actual mintable $ logged. Blocked = counterfactual $ "
                            "the quorum safeguard prevented from being validated.",
                            className="chart-caption",
                        ),
                        dcc.Graph(id="cumulative-chart", config={"displayModeBar": False}),
                    ],
                ),
            ],
        ),

        html.Div(
            className="detail-card",
            children=[
                html.H3("Selected Tile — Per-Agent Votes"),
                html.Div(id="tile-detail-body", children=html.Div(
                    "Click a point in the chart above to inspect that tile's committee votes.",
                    className="detail-empty",
                )),
            ],
        ),

        html.Div(
            className="table-card",
            children=[
                html.H3("Live Feed — Most Recently Streamed Tiles"),
                dash_table.DataTable(
                    id="live-table",
                    columns=TABLE_COLUMNS,
                    data=[],
                    style_as_list_view=True,
                    style_table={"overflowX": "auto"},
                    style_header={
                        "backgroundColor": "transparent",
                        "color": "var(--ink-muted)",
                        "fontWeight": "600",
                        "fontSize": "12px",
                        "textTransform": "uppercase",
                        "letterSpacing": "0.03em",
                        "borderBottom": "1px solid var(--border)",
                    },
                    style_cell={
                        "backgroundColor": "transparent",
                        "color": "var(--ink-primary)",
                        "fontSize": "13px",
                        "padding": "8px 10px",
                        "border": "none",
                        "borderBottom": "1px solid var(--gridline)",
                        "fontFamily": "system-ui, -apple-system, Segoe UI, sans-serif",
                    },
                    style_data_conditional=[],
                ),
            ],
        ),

        html.Footer(id="app-footer", className="app-footer"),
    ],
)


# ---------------------------------------------------------------------------
# Callbacks
# ---------------------------------------------------------------------------


@app.callback(
    Output("poll-interval", "disabled"),
    Output("play-pause-btn", "children"),
    Input("play-pause-btn", "n_clicks"),
    State("poll-interval", "disabled"),
)
def toggle_play_pause(n_clicks, currently_disabled):
    if not n_clicks:
        return False, "Pause"
    now_disabled = not currently_disabled
    return now_disabled, ("Play" if now_disabled else "Pause")


@app.callback(
    Output("reveal-store", "data"),
    Input("poll-interval", "n_intervals"),
    Input("restart-btn", "n_clicks"),
    Input("scrubber-slider", "value"),
    State("reveal-store", "data"),
)
def advance_replay(_n_intervals, _restart_clicks, slider_value, store):
    """Single source of truth for how many tiles are 'revealed'. Three ways to
    change it: the poll interval auto-advances it, Restart zeroes it, and
    dragging the scrubber jumps directly to that tile -- distinguished via
    ctx.triggered_id so they don't fight each other."""
    store = store or {"revealed": 0, "mtime": None, "total": 0}
    raw, mtime = load_raw_log()
    if raw is None:
        return store

    total = len(raw.get("entries", []))
    trigger = ctx.triggered_id

    if trigger == "restart-btn":
        return {"revealed": 0, "mtime": mtime, "total": total}

    if trigger == "scrubber-slider" and slider_value is not None:
        return {"revealed": int(slider_value), "mtime": mtime, "total": total}

    # poll-interval tick (or initial load): auto-advance, resetting on a fresh run
    revealed = store.get("revealed", 0)
    if store.get("mtime") != mtime:
        revealed = 0
    revealed = min(revealed + REVEAL_BATCH_SIZE, total) if total else 0
    return {"revealed": revealed, "mtime": mtime, "total": total}


@app.callback(
    Output("scrubber-slider", "max"),
    Output("scrubber-slider", "value"),
    Input("reveal-store", "data"),
)
def sync_slider(store):
    store = store or {"revealed": 0, "total": 0}
    total = max(store.get("total", 0), 1)
    return total, store.get("revealed", 0)


@app.callback(
    Output("tile-detail-body", "children"),
    Input("scatter-outcomes", "clickData"),
)
def show_tile_detail(click_data):
    if not click_data or not click_data.get("points"):
        return html.Div(
            "Click a point in the chart above to inspect that tile's committee votes.",
            className="detail-empty",
        )

    point = click_data["points"][0]
    custom = point.get("customdata")
    if not custom:
        return html.Div("No data available for this point.", className="detail-empty")

    entry_id = custom[4]  # see customdata order in the scatter trace below
    raw, _ = load_raw_log()
    if raw is None:
        return html.Div("Log file not available.", className="detail-empty")

    entry = next((e for e in raw.get("entries", []) if e["entry_id"] == entry_id), None)
    if entry is None:
        return html.Div("Tile no longer found in the log.", className="detail-empty")

    header = html.Div(
        f"Tile {entry['tile_id']} · true class {entry['true_label_name']} · "
        f"{ATTACK_TYPE_LABEL.get(entry['attack_type'], entry['attack_type'])} · "
        f"consensus: {entry['consensus_label_name'] or '— (no quorum)'} · "
        f"{FAILURE_MODE_TEXT.get(entry['failure_mode'], entry['failure_mode'])}",
        style={"marginBottom": "10px", "fontSize": "0.84rem", "fontWeight": "600"},
    )
    grid = html.Div(
        [agent_detail_card(v, entry["consensus_label_name"]) for v in entry["agent_votes"]],
        className="detail-grid",
    )
    return html.Div([header, grid])


@app.callback(
    Output("status-banner", "children"),
    Output("header-meta", "children"),
    Output("kpi-row", "children"),
    Output("scatter-outcomes", "figure"),
    Output("cumulative-chart", "figure"),
    Output("live-table", "data"),
    Output("live-table", "style_data_conditional"),
    Output("app-footer", "children"),
    Input("reveal-store", "data"),
    Input("attack-filter", "value"),
)
def render(store, attack_filter):
    now_str = datetime.now().strftime("%H:%M:%S")
    raw, _mtime = load_raw_log()

    if raw is None:
        banner = html.Div(
            f"Waiting for {DATA_PATH} — start/run the simulation to populate this dashboard "
            f"(last checked {now_str}).",
            className="status-banner",
        )
        header_meta = html.Span(f"Last polled {now_str}", className="badge badge--muted")
        kpis = [
            kpi_card("Tiles streamed", "—", "waiting for consensus_log.json"),
            kpi_card("Correlated-failure rate", "—", ""),
            kpi_card("Fraud $ blocked", "—", ""),
            kpi_card("Fraud $ let through", "—", ""),
        ]
        return banner, header_meta, kpis, waiting_fig(), waiting_fig(), [], [], f"Watching: {DATA_PATH}"

    metadata = raw.get("metadata", {})
    entries = raw.get("entries", [])
    total = len(entries)
    revealed = min((store or {}).get("revealed", 0), total)
    class_base_tco2e = metadata.get("class_base_tco2e", {})

    df_all = entries_to_df(entries[:revealed], class_base_tco2e) if revealed else pd.DataFrame()
    df = df_all[df_all["attack_type"] == attack_filter] if (revealed and attack_filter != "all") else df_all

    if revealed < total:
        banner = None
    else:
        banner = html.Div(
            f"Full log replayed ({total} tiles). Still polling {DATA_PATH.name} every "
            f"{POLL_INTERVAL_MS / 1000:.0f}s for a fresh run.",
            className="status-banner status-banner--done",
        )

    quorum = metadata.get("quorum_threshold")
    eps = metadata.get("attack_eps")
    generated_at = raw.get("generated_at_utc", "unknown")
    header_meta = html.Div(
        [
            html.Span(f"Source: {metadata.get('data_source', 'unknown')}", className="badge"),
            html.Span(f"Agents: {metadata.get('num_agents', '?')}", className="badge"),
            html.Span(f"Quorum ≥ {quorum:.0%}" if quorum else "Quorum ?", className="badge"),
            html.Span(f"FGSM ε = {eps:.3f}" if eps is not None else "ε ?", className="badge"),
            html.Span(f"Generated {generated_at}", className="badge badge--muted"),
            html.Span(f"Last polled {now_str}", className="badge badge--muted"),
        ],
        className="badge-row",
    )

    progress_pct = (revealed / total * 100) if total else 0
    tiles_extra = html.Div(html.Div(style={"width": f"{progress_pct:.1f}%"}), className="kpi-progress")
    kpi_tiles = kpi_card("Tiles streamed", f"{revealed} / {total}", "consensus log replay progress", extra=tiles_extra)

    if len(df) and df["attacked"].any():
        attacked_df = df[df["attacked"]]
        overall_rate = attacked_df["consensus_fooled"].mean() * 100
        gs = attacked_df[attacked_df["attack_type"] == "green_spoofing_fgsm"]
        qi = attacked_df[attacked_df["attack_type"] == "quantity_inflation_fgsm"]
        gs_rate = gs["consensus_fooled"].mean() * 100 if len(gs) else None
        qi_rate = qi["consensus_fooled"].mean() * 100 if len(qi) else None
        rate_color = COLOR_GOOD if overall_rate < 15 else COLOR_WARNING if overall_rate < 30 else COLOR_CRITICAL
        sub_bits = []
        if gs_rate is not None:
            sub_bits.append(f"green-spoofing {gs_rate:.0f}%")
        if qi_rate is not None:
            sub_bits.append(f"quantity-inflation {qi_rate:.0f}%")
        kpi_rate = kpi_card(
            "Correlated-failure / attack-success rate",
            f"{overall_rate:.0f}%",
            " · ".join(sub_bits) if sub_bits else "of attacked tiles fooled consensus",
            value_color=rate_color,
        )
    else:
        kpi_rate = kpi_card("Correlated-failure / attack-success rate", "—", "no attacked tiles in view")

    total_blocked = df["fraud_blocked_usd"].sum() if len(df) else 0.0
    total_let_through = df["fraud_let_through_usd"].sum() if len(df) else 0.0
    kpi_blocked = kpi_card("Fraud $ blocked", f"${total_blocked:,.0f}",
                            "would-be claims the quorum safeguard prevented", value_color=COLOR_GOOD)
    kpi_let_through = kpi_card("Fraud $ let through", f"${total_let_through:,.0f}",
                                "actually mintable per the consensus log", value_color=COLOR_CRITICAL)
    kpis = [kpi_tiles, kpi_rate, kpi_blocked, kpi_let_through]

    scatter_fig = go.Figure()
    if len(df):
        for bucket in BUCKET_ORDER:
            sub = df[df["bucket"] == bucket]
            if sub.empty:
                continue
            line_widths = [2 if a else 0 for a in sub["attacked"]]
            scatter_fig.add_trace(
                go.Scatter(
                    x=sub["seq"],
                    y=sub["agreement_fraction"],
                    mode="markers",
                    name=BUCKET_LABEL[bucket],
                    marker=dict(size=10, color=BUCKET_COLOR[bucket], line=dict(width=line_widths, color=INK_SECONDARY)),
                    customdata=sub[["tile_id", "attack_type_label", "outcome_text", "consensus_label_name", "entry_id"]],
                    hovertemplate=(
                        "Tile %{customdata[0]}<br>%{customdata[1]}<br>Agreement: %{y:.0%}<br>"
                        "%{customdata[2]}<br>Consensus label: %{customdata[3]}<br>"
                        "<i>Click to inspect agent votes</i><extra></extra>"
                    ),
                )
            )
        quorum_val = df["quorum_threshold"].iloc[-1]
        scatter_fig.add_hline(
            y=quorum_val, line_dash="dot", line_color=INK_MUTED,
            annotation_text=f"quorum {quorum_val:.0%}", annotation_position="top left",
            annotation_font_color=INK_MUTED,
        )
        scatter_fig.update_layout(**base_chart_layout(
            xaxis=dict(title="Tile stream order", gridcolor=GRIDLINE_RGBA, zeroline=False),
            yaxis=dict(title="Agreement fraction", range=[-0.05, 1.08], tickformat=".0%",
                       gridcolor=GRIDLINE_RGBA, zeroline=False),
        ))
    else:
        scatter_fig = waiting_fig()

    cumulative_fig = go.Figure()
    if len(df):
        cum_blocked = df["fraud_blocked_usd"].cumsum()
        cum_let_through = df["fraud_let_through_usd"].cumsum()
        cumulative_fig.add_trace(go.Scatter(
            x=df["seq"], y=cum_blocked, mode="lines", name="Blocked",
            line=dict(color=COLOR_GOOD, width=2.5), fill="tozeroy", fillcolor="rgba(12,163,12,0.10)",
            hovertemplate="Tile #%{x}<br>Cumulative blocked: $%{y:,.0f}<extra></extra>",
        ))
        cumulative_fig.add_trace(go.Scatter(
            x=df["seq"], y=cum_let_through, mode="lines", name="Let through",
            line=dict(color=COLOR_CRITICAL, width=2.5), fill="tozeroy", fillcolor="rgba(208,59,59,0.10)",
            hovertemplate="Tile #%{x}<br>Cumulative let through: $%{y:,.0f}<extra></extra>",
        ))
        cumulative_fig.update_layout(**base_chart_layout(
            xaxis=dict(title="Tile stream order", gridcolor=GRIDLINE_RGBA, zeroline=False),
            yaxis=dict(title="Cumulative USD", gridcolor=GRIDLINE_RGBA, zeroline=False, tickprefix="$"),
        ))
    else:
        cumulative_fig = waiting_fig()

    if len(df):
        recent = df.tail(TABLE_ROWS_SHOWN).iloc[::-1].copy()
        recent["agreement_pct"] = recent["agreement_fraction"].map(lambda v: f"{v:.0%}")
        recent["quorum_label"] = recent["quorum_reached"].map({True: "Yes", False: "No"})
        recent["consensus_label_display"] = recent["consensus_label_name"].fillna("— (no quorum)")
        recent["fraud_usd_display"] = recent["fraud_let_through_usd"].map(lambda v: f"${v:,.2f}")
        table_data = recent[[
            "tile_id", "true_label_name", "attack_type_label", "agreement_pct",
            "quorum_label", "consensus_label_display", "outcome_text", "fraud_usd_display",
        ]].to_dict("records")
        style_conditional = [
            {
                "if": {"filter_query": f'{{outcome_text}} = "{text}"', "column_id": "outcome_text"},
                "color": BUCKET_COLOR[BUCKET_BY_FAILURE_MODE[mode]],
                "fontWeight": "600",
            }
            for mode, text in FAILURE_MODE_TEXT.items()
        ]
    else:
        table_data, style_conditional = [], []

    footer = (
        f"Watching {DATA_PATH} · schema {raw.get('schema_version', '?')} · "
        f"generated_at_utc {generated_at} · polling every {POLL_INTERVAL_MS / 1000:.0f}s "
        f"(a static log replayed to feel live — see README.md)."
    )

    return banner, header_meta, kpis, scatter_fig, cumulative_fig, table_data, style_conditional, footer


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=8050)
