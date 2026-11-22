"""
dashboard.py — focused Plotly Dash app visualizing Fraudulently Mintable Value
(FMV) and the consensus-agreement drop under attack, reading the real PoC
output at src/simulation/output/consensus_log.json.

CRITICAL: this app is launched with `app.run(...)` only. Do not change this to
the deprecated Dash server-launch alias (superseded by `app.run`).

This is a smaller, more focused sibling of src/dashboard/app.py (which is a
fuller live-polling monitor); this file specifically answers "how much fraud
value survived / was blocked, and how much did agreement collapse under each
attack, compared to clean".
"""
import json
import os

import dash
from dash import dcc, html
import plotly.graph_objects as go
import pandas as pd

DATA_PATH = os.path.join(
    os.path.dirname(__file__), "simulation", "output", "consensus_log.json"
)


def load_data():
    with open(DATA_PATH) as f:
        raw = json.load(f)
    df = pd.DataFrame(raw["entries"])
    return raw["metadata"], raw["summary_stats"], df


def build_fmv_figure(summary_stats):
    labels = ["Clean", "Green-spoofing", "Quantity-inflation"]
    fmv = [
        0.0,
        summary_stats.get("green_spoofing_fgsm", {}).get("total_fraudulently_mintable_value_usd", 0.0),
        summary_stats.get("quantity_inflation_fgsm", {}).get("total_fraudulently_mintable_value_usd", 0.0),
    ]
    fig = go.Figure(
        data=[go.Bar(x=labels, y=fmv, marker_color=["#2a9d8f", "#b3492e", "#e9884a"],
                     text=[f"${v:,.0f}" for v in fmv], textposition="outside")]
    )
    fig.update_layout(
        title="Fraudulently Mintable Value (FMV) surviving the committee, by condition",
        yaxis_title="USD",
        template="plotly_white",
        margin=dict(t=60, b=40),
    )
    return fig


def build_agreement_drop_figure(df):
    rows = []
    for attack_type, label in [
        ("none", "Clean"),
        ("green_spoofing_fgsm", "Green-spoofing"),
        ("quantity_inflation_fgsm", "Quantity-inflation"),
    ]:
        subset = df[df["attack_type"] == attack_type]
        if len(subset) == 0:
            continue
        rows.append({
            "condition": label,
            "mean_agreement_fraction": subset["agreement_fraction"].mean(),
            "quorum_reached_rate": subset["quorum_reached"].mean(),
        })
    agg = pd.DataFrame(rows)

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=agg["condition"], y=agg["mean_agreement_fraction"],
        name="Mean committee agreement fraction", marker_color="#3d5a80",
    ))
    fig.add_trace(go.Bar(
        x=agg["condition"], y=agg["quorum_reached_rate"],
        name="Quorum-reached rate", marker_color="#5c6b73",
    ))
    fig.update_layout(
        barmode="group",
        title="Consensus drop under attack: agreement and quorum-reached rate",
        yaxis_title="Fraction",
        yaxis_range=[0, 1],
        template="plotly_white",
        margin=dict(t=60, b=40),
    )
    return fig


def build_outcome_table(summary_stats):
    clean = summary_stats.get("clean_baseline", {})
    gs = summary_stats.get("green_spoofing_fgsm", {})
    qi = summary_stats.get("quantity_inflation_fgsm", {})
    rows = [
        ["Clean", clean.get("num_tiles", "-"), f"{clean.get('consensus_correct_rate', 0):.0%}", "-", "$0"],
        ["Green-spoofing", gs.get("num_attacked_tiles", "-"),
         "-", f"{gs.get('correlated_failure_rate', 0):.0%}",
         f"${gs.get('total_fraudulently_mintable_value_usd', 0):,.0f}"],
        ["Quantity-inflation", qi.get("num_attacked_tiles", "-"),
         "-", f"{qi.get('fooled_rate', 0):.0%}",
         f"${qi.get('total_fraudulently_mintable_value_usd', 0):,.0f}"],
    ]
    header = ["Condition", "Tiles", "Consensus correct rate", "Fooled / correlated-failure rate", "Total FMV"]
    return header, rows


metadata, summary_stats, df = load_data()
header, rows = build_outcome_table(summary_stats)

app = dash.Dash(__name__)
app.title = "ZT-MAOF — FMV & Consensus Drop"

app.layout = html.Div(
    style={"fontFamily": "system-ui, sans-serif", "maxWidth": "980px", "margin": "0 auto", "padding": "24px"},
    children=[
        html.H2("Zero-Trust Multi-Agent Oracle — FMV & Consensus Drop"),
        html.P(
            f"Data source: {metadata.get('data_source', 'unknown')} · "
            f"{metadata.get('num_agents', '?')}-agent committee · "
            f"quorum {metadata.get('quorum_threshold', 0):.0%} · "
            f"attack ε={metadata.get('attack_eps', 0):.3f} · "
            f"price ${metadata.get('price_per_tco2e_usd', 0):.0f}/tCO2e",
            style={"color": "#5c6b73"},
        ),
        dcc.Graph(figure=build_fmv_figure(summary_stats)),
        dcc.Graph(figure=build_agreement_drop_figure(df)),
        html.H4("Outcome summary"),
        html.Table(
            [html.Tr([html.Th(h) for h in header])]
            + [html.Tr([html.Td(cell) for cell in row]) for row in rows],
            style={"width": "100%", "borderCollapse": "collapse"},
        ),
        html.P(
            "This is a static replay of one PoC run's consensus_log.json, not a live "
            "feed. See src/dashboard/app.py for the polling/live-updating monitor.",
            style={"color": "#5c6b73", "fontSize": "0.85em", "marginTop": "24px"},
        ),
    ],
)

# CRITICAL SYNTAX RULE: launch via app.run(...) only -- never its deprecated predecessor.
if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=8060)
