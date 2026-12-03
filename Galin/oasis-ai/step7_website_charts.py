"""
Project Oasis - AI part
Step 7: interactive charts for the website, made with Plotly.

Design document, section 5: "measured values are a solid line and predicted values are
a dashed line in a marked area, so nobody reads a prediction as a measurement."

Chart 1 (the website chart of one node):
    the last 48 measured hours (solid) + the prediction for the next 6 hours (dashed, grey area)
Chart 2 (for us, to check the model):
    the whole test period, measured vs predicted 1 hour ahead, with a zoom slider

Plotly saves the charts as .html files: open them in Safari and you can hover, zoom and
click on the legend. Alexandrina can put the same chart on the website.
"""

import pandas as pd
import plotly.graph_objects as go

STATION_NAME = "Veldhoven-Europalaan (NL10247)"
WHO_LIMIT = 15
FORECAST_MADE_AT = pd.Timestamp("2025-11-21 08:00")   # the "now" moment for chart 1 (in the test period)

# the 6 WHO-based levels from the design document (upper limit, name, colour)
LEVELS = [(15, "Good", "#2ecc71"),
          (25, "Moderate", "#f1c40f"),
          (37.5, "Unhealthy for sensitive groups", "#e67e22"),
          (50, "Unhealthy", "#e74c3c"),
          (75, "Very unhealthy", "#8e44ad"),
          (500, "Hazardous", "#7b241c")]

# made by step 5: measured pm25 + the predictions of the best model for 1-6 hours ahead
table = pd.read_csv("./data/processed/step5_test_predictions.csv",
                    index_col="measured_at", parse_dates=["measured_at"])


def add_level_bands(fig, y_max):
    """Light coloured bands behind the chart for the 6 levels (up to the top of the chart)."""
    lower = 0
    for upper, name, color in LEVELS:
        if lower >= y_max:
            break
        fig.add_hrect(y0=lower, y1=min(upper, y_max), fillcolor=color, opacity=0.08,
                      line_width=0, layer="below")
        lower = upper


# ---------------------------------------------------------------------------
# Chart 1: last 48 hours measured + the next 6 hours predicted
# ---------------------------------------------------------------------------
# if the chosen hour has no predictions (a missing hour), use the nearest earlier hour that has all 6
prediction_columns = [f"predicted_in_{h}h" for h in range(1, 7)]
complete_hours = table.dropna(subset=prediction_columns).index
if FORECAST_MADE_AT not in complete_hours:
    FORECAST_MADE_AT = complete_hours[complete_hours <= FORECAST_MADE_AT][-1]

history = table.loc[FORECAST_MADE_AT - pd.Timedelta(hours=47):FORECAST_MADE_AT, "pm25"]

# the row of "now" holds the 6 predictions; prediction h is FOR the time now + h hours
now_row = table.loc[FORECAST_MADE_AT]
forecast_times = [FORECAST_MADE_AT + pd.Timedelta(hours=h) for h in range(1, 7)]
forecast_values = [now_row[f"predicted_in_{h}h"] for h in range(1, 7)]

# start the dashed line at the last measured point, so the two lines connect
forecast_x = [FORECAST_MADE_AT] + forecast_times
forecast_y = [now_row["pm25"]] + forecast_values

# what really happened afterwards (only to check the model, hidden on the website)
really = table.loc[forecast_times[0]:forecast_times[-1], "pm25"]

fig1 = go.Figure()
fig1.add_trace(go.Scatter(x=history.index, y=history.values, mode="lines+markers",
                          name="Measured", line=dict(color="#1f4e79", width=2.5),
                          marker=dict(size=4),
                          hovertemplate="%{x|%d %b %H:%M}<br>Measured: %{y:.1f} µg/m³<extra></extra>"))
fig1.add_trace(go.Scatter(x=forecast_x, y=forecast_y, mode="lines+markers",
                          name="Predicted (next 6 hours)",
                          line=dict(color="#e67e22", width=2.5, dash="dash"),
                          marker=dict(size=6, symbol="circle-open"),
                          hovertemplate="%{x|%d %b %H:%M}<br>Predicted: %{y:.1f} µg/m³<extra></extra>"))
fig1.add_trace(go.Scatter(x=really.index, y=really.values, mode="lines",
                          name="What really happened (check only)",
                          line=dict(color="#7f8c8d", width=1.5, dash="dot"),
                          visible="legendonly",           # hidden until you click it in the legend
                          hovertemplate="%{x|%d %b %H:%M}<br>Really: %{y:.1f} µg/m³<extra></extra>"))

# the marked area for the prediction
fig1.add_vrect(x0=FORECAST_MADE_AT, x1=forecast_times[-1], fillcolor="#7f8c8d", opacity=0.12,
               line_width=0, annotation_text="Prediction", annotation_position="top left")
fig1.add_hline(y=WHO_LIMIT, line_dash="dot", line_color="#c0392b",
               annotation_text="WHO guideline 15 µg/m³", annotation_position="bottom right")

y_max1 = max(history.max(), max(forecast_values), WHO_LIMIT) * 1.15
add_level_bands(fig1, y_max1)
fig1.update_layout(title=f"PM2.5 - {STATION_NAME} - last 48 hours and the next 6 hours",
                   yaxis_title="PM2.5 (µg/m³)", yaxis_range=[0, y_max1],
                   template="plotly_white", hovermode="x unified",
                   legend=dict(orientation="h", y=-0.15))
fig1.write_html("./charts/step7_website_node_chart.html", include_plotlyjs=True)

# ---------------------------------------------------------------------------
# Chart 2: whole test period, measured vs predicted 1 hour ahead
# ---------------------------------------------------------------------------
full = table.asfreq("h")                                   # gaps stay gaps
predicted_1h = full["predicted_in_1h"].shift(1)            # the prediction made at t is FOR t + 1h

fig2 = go.Figure()
fig2.add_trace(go.Scatter(x=full.index, y=full["pm25"], mode="lines", name="Measured",
                          line=dict(color="#1f4e79", width=1.5)))
fig2.add_trace(go.Scatter(x=full.index, y=predicted_1h, mode="lines",
                          name="Predicted 1 hour earlier",
                          line=dict(color="#e67e22", width=1.2, dash="dash")))
fig2.add_hline(y=WHO_LIMIT, line_dash="dot", line_color="#c0392b",
               annotation_text="WHO guideline 15 µg/m³", annotation_position="top left")
fig2.update_layout(title=f"Test period: measured vs predicted PM2.5 (1 hour ahead) - {STATION_NAME}",
                   yaxis_title="PM2.5 (µg/m³)", template="plotly_white", hovermode="x unified",
                   xaxis=dict(rangeslider=dict(visible=True),
                              rangeselector=dict(buttons=[
                                  dict(count=2, label="2 days", step="day", stepmode="backward"),
                                  dict(count=7, label="1 week", step="day", stepmode="backward"),
                                  dict(step="all", label="all")])),
                   legend=dict(orientation="h", y=1.08))
fig2.write_html("./charts/step7_test_period_chart.html", include_plotlyjs=True)

print("Prediction made at", FORECAST_MADE_AT)
for t, v in zip(forecast_times, forecast_values):
    print(f"  {t:%d %b %H:%M}  predicted {v:5.1f} µg/m³")
print("Saved: charts/step7_website_node_chart.html and charts/step7_test_period_chart.html")
print("Open them in Safari (double-click in Finder) to hover and zoom.")
