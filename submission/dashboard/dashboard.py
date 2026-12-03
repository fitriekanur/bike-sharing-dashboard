from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
import streamlit as st

# Konfigurasi halaman dashboard
st.set_page_config(
    page_title="Capital Bikeshare Analytics Dashboard (2011–2012)",
    page_icon="🚲",
    layout="wide",
)

sns.set_theme(style="whitegrid")


@st.cache_data
def load_data() -> pd.DataFrame:
  data_path = Path(__file__).resolve().parent / "main_data.csv"
  df = pd.read_csv(data_path)
  df["dteday"] = pd.to_datetime(df["dteday"])

  # Fallback jika kolom label belum ada di main_data.csv
  if "season_label" not in df.columns:
    season_map = {1: "Spring", 2: "Summer", 3: "Fall", 4: "Winter"}
    df["season_label"] = df["season"].map(season_map)

  if "weather_label" not in df.columns:
    weather_map = {
        1: "Clear / Partly Cloudy",
        2: "Mist / Cloudy",
        3: "Light Rain / Snow",
        4: "Heavy Rain / Snow",
    }
    df["weather_label"] = df["weathersit"].map(weather_map)

  if "daytype_label" not in df.columns:
    daytype_map = {1: "Workingday", 0: "Weekend / Holiday"}
    df["daytype_label"] = df["workingday"].map(daytype_map)

  return df


df = load_data()

# --- HEADER ---
st.title("🚲 Capital Bikeshare Analytics Dashboard (2011–2012)")
st.markdown(
    "Dashboard interaktif untuk mengeksplorasi pola penyewaan sepeda per jam"
    " (hari kerja vs akhir pekan/libur) serta dampak kondisi cuaca dan musim"
    " terhadap rata-rata penyewaan harian."
)

# --- SIDEBAR FILTER ---
st.sidebar.header("Filter Data")

min_date = df["dteday"].min().date()
max_date = df["dteday"].max().date()

date_range = st.sidebar.date_input(
    "Rentang Tanggal",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)

if isinstance(date_range, tuple) and len(date_range) == 2:
  start_dt, end_dt = pd.to_datetime(date_range[0]), pd.to_datetime(date_range[1])
else:
  start_dt, end_dt = pd.to_datetime(min_date), pd.to_datetime(max_date)

season_options = ["Spring", "Summer", "Fall", "Winter"]
selected_seasons = st.sidebar.multiselect(
    "Pilih Musim",
    options=season_options,
    default=season_options,
)

daytype_options = ["Workingday", "Weekend / Holiday"]
selected_daytypes = st.sidebar.multiselect(
    "Pilih Tipe Hari",
    options=daytype_options,
    default=daytype_options,
)

# Terapkan filter
filtered_df = df[
    (df["dteday"] >= start_dt)
    & (df["dteday"] <= end_dt)
    & (df["season_label"].isin(selected_seasons))
    & (df["daytype_label"].isin(selected_daytypes))
].copy()

if filtered_df.empty:
  st.warning("Tidak ada data untuk kombinasi filter yang dipilih. Silakan ubah filter di sidebar.")
  st.stop()

# --- KPI METRICS ---
daily_agg = (
    filtered_df.groupby(
        ["dteday", "season_label", "weather_label", "daytype_label"],
        as_index=False,
    )[["cnt", "registered", "casual"]]
    .sum()
)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Penyewaan (cnt)", f"{int(filtered_df['cnt'].sum()):,}")
col2.metric("Rata-Rata Penyewaan Harian", f"{daily_agg['cnt'].mean():,.1f}")
col3.metric("Total Registered", f"{int(filtered_df['registered'].sum()):,}")
col4.metric("Total Casual", f"{int(filtered_df['casual'].sum()):,}")

st.divider()

# ==============================================================================
# VISUALISASI 1: POLA PER JAM (WORKINGDAY VS WEEKEND / HOLIDAY)
# ==============================================================================
st.subheader("1. Pola Rata-Rata Penyewaan Sepeda per Jam: Hari Kerja vs Akhir Pekan/Libur")
st.caption(
    "Menjawab Pertanyaan 1: Perbandingan rata-rata penyewaan per jam dan"
    " jam puncak untuk tipe pengguna Registered vs Casual."
)

hourly_summary = (
    filtered_df.groupby(["daytype_label", "hr"], as_index=False)[
        ["cnt", "registered", "casual"]
    ]
    .mean()
)

active_daytypes = [dt for dt in daytype_options if dt in hourly_summary["daytype_label"].unique()]

fig1, axes = plt.subplots(
    1,
    len(active_daytypes),
    figsize=(7 * len(active_daytypes), 4.5),
    sharey=True,
    squeeze=False,
)

for idx, dt in enumerate(active_daytypes):
  ax = axes[0][idx]
  sub = hourly_summary[hourly_summary["daytype_label"] == dt]
  ax.plot(sub["hr"], sub["cnt"], marker="o", linewidth=2.5, label="Total (cnt)")
  ax.plot(sub["hr"], sub["registered"], marker="s", linestyle="--", label="Registered")
  ax.plot(sub["hr"], sub["casual"], marker="^", linestyle=":", label="Casual")
  ax.set_title(f"{dt}")
  ax.set_xlabel("Jam (0–23)")
  ax.set_xticks(range(0, 24, 2))
  ax.legend()

axes[0][0].set_ylabel("Rata-Rata Penyewaan per Jam")
plt.tight_layout()
st.pyplot(fig1)

with st.expander("Lihat Ringkasan Jam Puncak per Tipe Hari"):
  peak_rows = []
  for dt, grp in hourly_summary.groupby("daytype_label"):
    peak_tot = grp.loc[grp["cnt"].idxmax()]
    peak_reg = grp.loc[grp["registered"].idxmax()]
    peak_cas = grp.loc[grp["casual"].idxmax()]
    peak_rows.append({
        "Tipe Hari": dt,
        "Jam Puncak Total": f"{int(peak_tot['hr']):02d}:00 ({peak_tot['cnt']:.1f})",
        "Jam Puncak Registered": f"{int(peak_reg['hr']):02d}:00 ({peak_reg['registered']:.1f})",
        "Jam Puncak Casual": f"{int(peak_cas['hr']):02d}:00 ({peak_cas['casual']:.1f})",
    })
  st.dataframe(pd.DataFrame(peak_rows), hide_index=True, width="stretch")

st.divider()

# ==============================================================================
# VISUALISASI 2: DAMPAK CUACA & MUSIM TERHADAP RATA-RATA HARIAN
# ==============================================================================
st.subheader("2. Rata-Rata Penyewaan Harian Berdasarkan Musim dan Kondisi Cuaca")
st.caption(
    "Menjawab Pertanyaan 2: Perbandingan rata-rata penyewaan harian (cnt)"
    " saat cuaca memburuk dibanding cuaca cerah di tiap musim."
)

# Agregasi harian berdasarkan dteday, musim, dan cuaca dominan pada hari tersebut
daily_weather_df = (
    filtered_df.groupby("dteday", as_index=False)
    .agg(
        cnt=("cnt", "sum"),
        season_label=("season_label", "first"),
        weather_label=("weather_label", lambda x: x.mode().iloc[0]),
    )
)

weather_order = ["Clear / Partly Cloudy", "Mist / Cloudy", "Light Rain / Snow"]
plot_weather = daily_weather_df[daily_weather_df["weather_label"].isin(weather_order)]

fig2, ax2 = plt.subplots(figsize=(11, 5))
sns.barplot(
    data=plot_weather,
    x="season_label",
    y="cnt",
    hue="weather_label",
    order=[s for s in season_options if s in plot_weather["season_label"].unique()],
    hue_order=weather_order,
    estimator="mean",
    errorbar=None,
    ax=ax2,
)
ax2.set_ylim(0, None)
ax2.set_xlabel("Musim")
ax2.set_ylabel("Rata-Rata Penyewaan Harian (cnt)")
ax2.legend(title="Kondisi Cuaca")
plt.tight_layout()
st.pyplot(fig2)

with st.expander("Lihat Tabel Rata-Rata & Persentase Perubahan vs Cuaca Cerah"):
  summary_ws = (
      plot_weather.groupby(["season_label", "weather_label"], as_index=False)
      .agg(avg_daily_cnt=("cnt", "mean"), total_days=("cnt", "count"))
  )
  pivot_ws = summary_ws.pivot(
      index="season_label", columns="weather_label", values="avg_daily_cnt"
  )
  if "Clear / Partly Cloudy" in pivot_ws.columns:
    for col in ["Mist / Cloudy", "Light Rain / Snow"]:
      if col in pivot_ws.columns:
        pivot_ws[f"Perubahan {col} (%)"] = (
            (pivot_ws[col] - pivot_ws["Clear / Partly Cloudy"])
            / pivot_ws["Clear / Partly Cloudy"]
            * 100
        ).round(2)
  st.dataframe(pivot_ws.round(1), width="stretch")