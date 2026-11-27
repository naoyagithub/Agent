import csv
from pathlib import Path
import re

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parent
CSV_PATH = ROOT / "inputs" / "SSDSE-A-2026.csv"
OUT_DIR = ROOT / "outputs"
OUT_DIR.mkdir(parents=True, exist_ok=True)


# Read as text first to verify encoding and then load with the original three header rows.
raw_bytes = CSV_PATH.read_bytes()
text = raw_bytes.decode("cp932")
with (ROOT / "inputs" / "SSDSE-A-2026.csv").open("r", encoding="cp932", newline="") as f:
    reader_rows = list(csv.reader(f))

raw = pd.read_csv(CSV_PATH, encoding="cp932", header=None)
codes = raw.iloc[0].fillna("").astype(str).tolist()
years = raw.iloc[1].fillna("")
labels = raw.iloc[2].fillna("")

df = raw.iloc[3:].copy()
df.columns = codes
df = df.reset_index(drop=True)


def ja(code):
    i = codes.index(code)
    return labels.iloc[i], str(years.iloc[i])


def numeric(column):
    return pd.to_numeric(df[column], errors="coerce")


def frame_ascii(frame):
    return "\n".join(
        [
            ",".join(
                str(value).encode("unicode_escape").decode("ascii")
                if isinstance(value, str)
                else str(value)
                for value in row
            )
            for row in frame.itertuples(index=False, name=None)
        ]
    )


print("ANALYSIS PURPOSE")
print("日本の人口構成、年齢構造、および都道府県間の人口・自然変動差を、同一CSV内の2020年・2023年データから定量的に確認する。")

print("\nENCODING / STRUCTURE")
print("encoding=Shift_JIS compatible (CP932), decoded_bytes={}".format(len(raw_bytes)))
print("csv_shape={} rows={} cols={}".format((len(reader_rows), len(reader_rows[0])), len(reader_rows), len(reader_rows[0])))
print("data_rows={} data_columns={} header_rows=3".format(len(df), len(df.columns)))

print("\nDATA QUALITY")
for col in df.columns[:3]:
    print("{} duplicate_count={}".format(col, df[col].duplicated().sum()))
print("duplicate_full_rows={}".format(df.duplicated().sum()))
print("blank_cells_in_whole_dataframe={}".format(df.isna().sum().sum()))

for code in ["A1101", "A1301", "A1302", "A1303", "A1419", "A1700", "A4101", "A4200"]:
    df[code] = pd.to_numeric(df[code], errors="coerce")

pref = df.groupby("Prefecture", as_index=False)[
    ["A1101", "A1301", "A1302", "A1303", "A1419", "A1700", "A4101", "A4200"]
].sum()
pref = pref.rename(columns={"Prefecture": "Municipality"})
print("prefecture_aggregate_rows={} (target=47)".format(len(pref)))

relevant = ["A1101", "A110101", "A110102", "A1301", "A1302", "A1303", "A1419",
            "A1700", "A4101", "A4200", "A7101"]
for code in relevant:
    label, year = ja(code)
    s = numeric(code)
    print("{} {} {} dtype_after_coercion numeric_missing={} min={} max={}".format(
        code, year, label, int(s.isna().sum()),
        "NA" if s.dropna().empty else int(s.dropna().min()),
        "NA" if s.dropna().empty else int(s.dropna().max())))

# Restrict to prefecture aggregate fields and derive population shares.
pref["0-14"] = pref["A1301"]
pref["working_share"] = pref["A1302"] / pref["A1101"] * 100
pref["old_share"] = pref["A1303"] / pref["A1101"] * 100
pref["75plus_share"] = pref["A1419"] / pref["A1101"] * 100
pref["foreign_share"] = pref["A1700"] / pref["A1101"] * 100
pref["natural_change"] = pref["A4101"] - pref["A4200"]

print("\nVERIFIED FACTUAL FINDINGS")
total = pref["A1101"].sum()
age0_14 = pref["0-14"].sum()
working = pref["A1302"].sum()
old = pref["A1303"].sum()
foreign = pref["A1700"].sum()
print("prefecture_sums_total_population_2020={:,}".format(int(total)))
print("0-14_population={:,} share={:.2f}%".format(int(age0_14), age0_14 / total * 100))
print("15-64_population={:,} share={:.2f}%".format(int(working), working / total * 100))
print("65plus_population={:,} share={:.2f}%".format(int(old), old / total * 100))
print("foreign_population_2020={:,} share={:.3f}%".format(int(foreign), foreign / total * 100))

largest = pref.nlargest(5, "A1101")[["Municipality", "A1101", "old_share"]]
print("largest_pop_prefectures=\n" + frame_ascii(largest))

old_top = pref.nlargest(5, "old_share")[["Municipality", "old_share", "A1101"]]
old_bottom = pref.nsmallest(5, "old_share")[["Municipality", "old_share", "A1101"]]
print("old_share_top5=\n" + frame_ascii(old_top))
print("old_share_bottom5=\n" + frame_ascii(old_bottom))

nc_top = pref.nlargest(5, "natural_change")[["Municipality", "natural_change", "A4101", "A4200"]]
nc_bottom = pref.nsmallest(5, "natural_change")[["Municipality", "natural_change", "A4101", "A4200"]]
print("natural_change_top5=\n" + frame_ascii(nc_top))
print("natural_change_bottom5=\n" + frame_ascii(nc_bottom))

# Charts
font_candidates = [
    "C:/Windows/Fonts/msgothic.ttc",
    "C:/Windows/Fonts/meiryo.ttc",
    "C:/Windows/Fonts/YUGOTHM.TTC",
]
font_path = next((p for p in font_candidates if Path(p).exists()), None)
if font_path:
    from matplotlib import font_manager
    font_manager.fontManager.addfont(font_path)
    prop = font_manager.FontProperties(fname=font_path)
    plt.rcParams["font.family"] = prop.get_name()
else:
    plt.rcParams["font.family"] = "DejaVu Sans"

# 1: National 2020 age composition.
fig, ax = plt.subplots(figsize=(9, 3.2))
shares = [age0_14 / total * 100, working / total * 100, old / total * 100]
gap_share = 100 - sum(shares)
shares = shares + [gap_share]
labels_age = ["0-14歳", "15-64歳", "65歳以上", "年齢区分の差異"]
left = 0
colors = ["#8fd3c8", "#4c78a8", "#f28e2b", "#bdbdbd"]
for value, label, color in zip(shares, labels_age, colors):
    ax.barh(["都道府県合計"], [value], left=left, color=color, label=f"{label} {value:.1f}%")
    ax.text(left + value / 2, 0, f"{value:.1f}%", ha="center", va="center", fontsize=10, color="white")
    left += value
ax.set_xlim(0, 100)
ax.set_xlabel("人口構成比（%）")
ax.set_title("2020年 人口年齢構成（都道府県集計）")
ax.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.18), frameon=False)
fig.tight_layout()
chart1 = OUT_DIR / "japan_population_age_composition_2020.png"
fig.savefig(chart1, dpi=180, bbox_inches="tight")
plt.close(fig)

# 2: Oldest and youngest prefectures by 65+ share.
ranked = pd.concat([pref.nlargest(10, "old_share"), pref.nsmallest(10, "old_share")])
ranked = ranked.drop_duplicates(subset=["Municipality"]).sort_values("old_share")
fig, ax = plt.subplots(figsize=(9, 8))
ax.barh(ranked["Municipality"], ranked["old_share"], color="#f28e2b")
ax.set_xlabel("65歳以上人口割合（%）")
ax.set_ylabel("都道府県")
ax.set_title("2020年 65歳以上人口割合：上位・下位10都道府県")
ax.grid(axis="x", alpha=0.25)
for y, value in enumerate(ranked["old_share"]):
    ax.text(value + 0.2, y, f"{value:.1f}", va="center", fontsize=8)
fig.tight_layout()
chart2 = OUT_DIR / "japan_65plus_share_prefectures_2020.png"
fig.savefig(chart2, dpi=180, bbox_inches="tight")
plt.close(fig)

# 3: 2023 natural change births minus deaths.
ranked_nc = pd.concat([pref.nlargest(10, "natural_change"), pref.nsmallest(10, "natural_change")])
ranked_nc = ranked_nc.drop_duplicates(subset=["Municipality"]).sort_values("natural_change")
fig, ax = plt.subplots(figsize=(9, 8))
colors_nc = ["#c44e52" if value < 0 else "#55a868" for value in ranked_nc["natural_change"]]
ax.barh(ranked_nc["Municipality"], ranked_nc["natural_change"], color=colors_nc)
ax.axvline(0, color="#333333", linewidth=0.8)
ax.set_xlabel("出生－死亡（人）")
ax.set_ylabel("都道府県")
ax.set_title("2023年 自然増減（出生－死亡）上位・下位10都道府県")
ax.grid(axis="x", alpha=0.25)
for y, value in enumerate(ranked_nc["natural_change"]):
    ax.text(value + (300 if value >= 0 else -300), y, f"{int(value):,}",
            va="center", ha="left" if value >= 0 else "right", fontsize=8)
fig.tight_layout()
chart3 = OUT_DIR / "japan_natural_change_prefectures_2023.png"
fig.savefig(chart3, dpi=180, bbox_inches="tight")
plt.close(fig)

print("\nKEY INTERPRETATION")
print("事実：都道府県集計で、2020年の65歳以上人口は人口全体の約{:.1f}%、15-64歳は約{:.1f}%、0-14歳は約{:.1f}%である。".format(
    old / total * 100, working / total * 100, age0_14 / total * 100))
print("事実：都道府県間の65歳以上人口割合にはばらつきがあり、上位・下位の差は実数データから上記の上位5・下位5に示す。")
print("解釈：高齢化は全国的な人口構造の特徴として確認できるが、地域別の順位は同一基準年の単純比較であり、将来予測や因果関係は示さない。")
print("解釈：2023年の出生－死亡差は自然人口増減の指標であり、移動や都市域の人口増加を含まないため、総人口の変化とは区別する。")

print("\nCHARTS_GENERATED")
for chart in (chart1, chart2, chart3):
    print(chart)
