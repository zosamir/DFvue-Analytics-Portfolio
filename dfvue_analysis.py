"""
DFvue analysis: KPIs and the 9 charts used in the portfolio.

Data: calibrated simulation of DFvue usage in 2025 (not real user data).
Run it cell by cell in VS Code (each "# %%" block is a cell) or all at once:  python dfvue_analysis.py
Outputs go to the "charts" folder: one PNG per chart, a combined dashboard PNG and kpis.csv.
"""
# %% 1. Configuration -------------------------------------------------------
import os
import urllib.parse

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

SOURCE = "sql"                               # "sql" = read from SQL Server, "csv" = read the CSV files
SERVER = r"LAPTOP-P027USC1\SQLEXPRESS"       # same name you use in SSMS
DATABASE = "dfvue"
CSV_DIR = r"C:\dfvue"                        # folder with the 6 CSV files (used when SOURCE = "csv")
OUT_DIR = "charts"
SHOW = os.getenv("DFVUE_NO_SHOW") is None    # show charts on screen as well as saving them

GREEN, ORANGE, YELLOW, GRAY, INK = "#26C06D", "#F8A435", "#F3DD2C", "#8FA39A", "#12201A"
os.makedirs(OUT_DIR, exist_ok=True)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#B7C7BE",
                     "axes.titleweight": "bold", "axes.titlesize": 12, "figure.dpi": 110, "font.size": 10})

# %% 2. Load the six tables --------------------------------------------------
TABLES = ["languages", "users", "devices", "sessions", "errors", "language_downloads"]


def load_tables():
    if SOURCE == "csv":
        return {t: pd.read_csv(os.path.join(CSV_DIR, f"{t}.csv")) for t in TABLES}
    from sqlalchemy import create_engine
    odbc = ("DRIVER={ODBC Driver 18 for SQL Server};" f"SERVER={SERVER};DATABASE={DATABASE};"
            "Trusted_Connection=yes;TrustServerCertificate=yes;")
    engine = create_engine("mssql+pyodbc:///?odbc_connect=" + urllib.parse.quote_plus(odbc))
    return {t: pd.read_sql(f"SELECT * FROM dbo.{t}", engine) for t in TABLES}


raw = load_tables()
languages, users, devices = raw["languages"], raw["users"], raw["devices"]
sessions, errors = raw["sessions"], raw["errors"]
for df, cols in [(users, ["signup_date"]), (sessions, ["session_start"])]:
    for c in cols:
        df[c] = pd.to_datetime(df[c])
print({t: len(df) for t, df in raw.items()})

# %% 3. Derived columns -------------------------------------------------------
sessions["has_glasses"] = sessions["device_id"].notna()
sessions["is_usable"] = (sessions["accuracy_pct"] >= 70) & (sessions["avg_latency_ms"] < 1000)
sessions["noise_band"] = pd.cut(sessions["noise_db"], [0, 50, 60, 70, 80, 200], right=False,
                                labels=["<50", "50-59", "60-69", "70-79", "80+"])
sessions["accuracy_band"] = pd.cut(sessions["accuracy_pct"], [0, 60, 70, 80, 101], right=False,
                                   labels=["<60", "60-69", "70-79", "80+"])


# %% 4. KPIs ------------------------------------------------------------------
def retention_d30(users, sessions):
    """Share of users with a session 28-35 days after signup (only users old enough to be measured)."""
    last_day = sessions["session_start"].max().normalize()
    cohort = users[users["signup_date"] <= last_day - pd.Timedelta(days=35)][["user_id", "signup_date", "has_glasses"]].copy()
    s = sessions[["user_id", "session_start"]].assign(day=sessions["session_start"].dt.normalize()).merge(cohort, on="user_id")
    in_window = s[(s["day"] >= s["signup_date"] + pd.Timedelta(days=28)) & (s["day"] <= s["signup_date"] + pd.Timedelta(days=35))]
    cohort["has_glasses"] = cohort["has_glasses"].astype(int)   # 0 / 1 (SQL Server returns ints)
    cohort["retained"] = cohort["user_id"].isin(set(in_window["user_id"]))
    return cohort


cohort = retention_d30(users, sessions)
kpis = {
    "users": len(users),
    "sessions": len(sessions),
    "avg_accuracy_pct": round(sessions["accuracy_pct"].mean(), 1),
    "usable_sessions_pct": round(100 * sessions["is_usable"].mean(), 1),
    "retention_d30_pct": round(100 * cohort["retained"].mean(), 1),
    "avg_rating": round(sessions["user_rating"].mean(), 2),
    "errors_per_100_sessions": round(100 * len(errors) / len(sessions), 1),
}
pd.Series(kpis, dtype=object).to_csv(os.path.join(OUT_DIR, "kpis.csv"), header=["value"])
print(pd.Series(kpis, dtype=object).to_string())

# %% 5. Aggregations behind the charts --------------------------------------
noise = sessions.groupby("noise_band", observed=True)["accuracy_pct"].mean().round(1)
env = sessions.groupby("environment")["accuracy_pct"].mean().sort_values().round(1)
quiet = sessions[sessions["noise_db"] < 50].groupby("has_glasses")["accuracy_pct"].mean()
noisy = sessions[sessions["noise_db"] >= 70].groupby("has_glasses")["accuracy_pct"].mean()
lang = (sessions.merge(languages, on="language_code").groupby("language_name")["accuracy_pct"]
        .mean().sort_values().round(1))
g = sessions[sessions["has_glasses"]].copy()
g["drain"] = g["battery_start_pct"] - g["battery_end_pct"]
by_fw = g.groupby("firmware_version")[["drain", "duration_sec"]].sum()
drain = (by_fw["drain"] * 3600 / by_fw["duration_sec"]).round(1)
err = errors["error_type"].str.replace("_", " ").value_counts().sort_values()
monthly = sessions.groupby(sessions["session_start"].dt.month).size()
ret = (100 * cohort.groupby("has_glasses")["retained"].mean()).round(1)
rate = sessions.dropna(subset=["user_rating"]).groupby("accuracy_band", observed=True)["user_rating"].mean().round(2)


# %% 6. Chart functions (one per portfolio chart) ------------------------------
def c_noise(ax):
    bars = ax.bar(noise.index.astype(str), noise.values, color=[GREEN, GREEN, "#9CCB5A", ORANGE, "#E5603A"])
    ax.bar_label(bars, fmt="%.1f", padding=3); ax.set_ylim(0, 100)
    ax.set(title="Accuracy by noise level (dB)", ylabel="accuracy %")


def c_env(ax):
    bars = ax.barh(env.index, env.values, color=[ORANGE] * 3 + [GREEN] * (len(env) - 3))
    ax.bar_label(bars, fmt="%.1f", padding=3); ax.set_xlim(0, 100)
    ax.set(title="Accuracy by environment", xlabel="accuracy %")


def c_glasses(ax):
    x, w = np.arange(2), 0.38
    a = ax.bar(x - w / 2, [quiet[False], noisy[False]], w, label="App only", color=GRAY)
    b = ax.bar(x + w / 2, [quiet[True], noisy[True]], w, label="Glasses", color=GREEN)
    ax.bar_label(a, fmt="%.1f", padding=3); ax.bar_label(b, fmt="%.1f", padding=3)
    ax.set_xticks(x, ["Quiet (<50 dB)", "Noisy (70+ dB)"]); ax.set_ylim(0, 100); ax.legend(frameon=False)
    ax.set(title="Glasses vs app only", ylabel="accuracy %")


def c_lang(ax):
    bars = ax.barh(lang.index, lang.values, color=[ORANGE] + [GREEN] * (len(lang) - 1))
    ax.bar_label(bars, fmt="%.1f", padding=3); ax.set_xlim(0, 100)
    ax.set(title="Accuracy by language", xlabel="accuracy %")


def c_battery(ax):
    bars = ax.bar(drain.index, drain.values, color=[ORANGE if v > 14 else GREEN for v in drain.values])
    ax.bar_label(bars, fmt="%.1f", padding=3)
    ax.set(title="Battery drain per hour by firmware", ylabel="% per hour")


def c_errors(ax):
    bars = ax.barh(err.index, err.values, color=GREEN)
    ax.bar_label(bars, labels=[f"{v:,}" for v in err.values], padding=3); ax.set_xlim(0, err.max() * 1.15)
    ax.set(title="Errors by type", xlabel="errors")


def c_monthly(ax):
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    ax.plot(months[:len(monthly)], monthly.values, marker="o", color=GREEN, linewidth=2)
    ax.fill_between(months[:len(monthly)], monthly.values, color=GREEN, alpha=0.18)
    ax.set(title="Sessions per month", ylabel="sessions"); ax.yaxis.set_major_formatter(lambda v, _: f"{int(v):,}")


def c_retention(ax):
    bars = ax.bar(["App only", "Glasses owners"], [ret.loc[0], ret.loc[1]], color=[GRAY, GREEN])
    ax.bar_label(bars, fmt="%.1f", padding=3); ax.set_ylim(0, 100)
    ax.set(title="30-day retention", ylabel="% of users")


def c_rating(ax):
    bars = ax.bar(rate.index.astype(str), rate.values, color=YELLOW, edgecolor="#B8A400")
    ax.bar_label(bars, fmt="%.2f", padding=3); ax.set_ylim(0, 5)
    ax.set(title="Average rating by accuracy band (%)", ylabel="rating (1-5)")


CHARTS = [("1_noise", c_noise), ("2_environment", c_env), ("3_glasses_vs_app", c_glasses),
          ("4_language", c_lang), ("5_battery_firmware", c_battery), ("6_errors", c_errors),
          ("7_sessions_month", c_monthly), ("8_retention", c_retention), ("9_rating", c_rating)]

# %% 7. Save every chart as its own PNG ------------------------------------------
for name, fn in CHARTS:
    fig, ax = plt.subplots(figsize=(7, 4))
    fn(ax)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, f"{name}.png"), dpi=150)
    if SHOW:
        plt.show()
    plt.close(fig)
print("saved", len(CHARTS), "charts to", OUT_DIR)

# %% 8. One combined dashboard image ------------------------------------------------
fig, axes = plt.subplots(3, 3, figsize=(19, 12))
for ax, (_, fn) in zip(axes.ravel(), CHARTS):
    fn(ax)
fig.suptitle(f"DFvue analytics  |  {kpis['users']:,} users  |  {kpis['sessions']:,} sessions  |  "
             f"accuracy {kpis['avg_accuracy_pct']}%  |  usable {kpis['usable_sessions_pct']}%  |  "
             f"30-day retention {kpis['retention_d30_pct']}%   (simulated 2025 data)", fontsize=13, fontweight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.96))
fig.savefig(os.path.join(OUT_DIR, "dashboard_overview.png"), dpi=130)
if SHOW:
    plt.show()
plt.close(fig)
print("done")
