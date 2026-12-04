from pathlib import Path
import pandas as pd

# Paths
input_path = Path("data/Census/ACSDT1Y2025.B16001-2026-11-25T184306.csv")
output_path = Path("acs_B16001_nyc_languages_2025.xlsx")

# Column names and population baseline
label_col = "Label (Grouping)"
est_col = "New York city, New York!!Estimate"
nyc_pop = 8_478_072

# Load ACS data
acs = pd.read_csv(input_path)

df = acs[[label_col, est_col]].copy()
df["Clean_Label"] = df[label_col].astype(str).str.strip()
df["Estimate"] = pd.to_numeric(
    df[est_col].astype(str).str.replace(",", "", regex=False).str.strip(),
    errors="coerce",
)

# Identify rows
is_child = df["Clean_Label"].str.startswith("Speak English")
is_total = df["Clean_Label"] == "Total:"

# Attach parent language name to each child proficiency row
df["Language"] = df["Clean_Label"].where(~is_child & ~is_total).ffill().str.rstrip(":")

# 1. Home speakers table
speakers_df = (
    df.loc[~is_child & ~is_total, ["Language", "Estimate"]]
    .rename(columns={"Estimate": "Speakers"})
    .dropna(subset=["Speakers"])
    .copy()
)
speakers_df["Speakers"] = speakers_df["Speakers"].astype(int)
speakers_df["Pct_of_NYC_Pop"] = (speakers_df["Speakers"] / nyc_pop) * 100
speakers_df["Pct_of_NYC_Pop_Rounded"] = speakers_df["Pct_of_NYC_Pop"].round(2)

speakers_total_row = pd.DataFrame(
    [
        {
            "Language": "Total (NYC Population)",
            "Speakers": nyc_pop,
            "Pct_of_NYC_Pop": 100.0,
            "Pct_of_NYC_Pop_Rounded": 100.0,
        }
    ]
)

speakers_final = pd.concat([speakers_df, speakers_total_row], ignore_index=True)

# 2. LEP breakdown table ("Speak English less than 'very well'")
lep_counts = (
    df.loc[
        df["Clean_Label"].str.contains("less than", case=False, na=False),
        ["Language", "Estimate"],
    ]
    .rename(columns={"Estimate": "LEP_Speakers"})
    .dropna(subset=["LEP_Speakers"])
)

lep_df = pd.merge(speakers_df, lep_counts, on="Language", how="left")
lep_df["LEP_Speakers"] = lep_df["LEP_Speakers"].fillna(0).astype(int)

total_lep = int(lep_df["LEP_Speakers"].sum())

lep_df["Share_of_Total_NYC_LEP_Pct"] = (
    (lep_df["LEP_Speakers"] / total_lep) * 100
).round(2)
lep_df["LEP_Rate_Within_Lang_Pct"] = (
    (lep_df["LEP_Speakers"] / lep_df["Speakers"])
    .where(lep_df["Speakers"] > 0, 0)
    * 100
).round(2)
lep_df["LEP_Pct_of_NYC_Pop"] = (
    (lep_df["LEP_Speakers"] / nyc_pop) * 100
).round(2)

lep_df = lep_df.sort_values(by="LEP_Speakers", ascending=False).reset_index(drop=True)

lep_total_row = pd.DataFrame(
    [
        {
            "Language": "Total (NYC Population)",
            "Speakers": nyc_pop,
            "Pct_of_NYC_Pop": 100.0,
            "Pct_of_NYC_Pop_Rounded": 100.0,
            "LEP_Speakers": total_lep,
            "Share_of_Total_NYC_LEP_Pct": 100.0,
            "LEP_Rate_Within_Lang_Pct": round((total_lep / nyc_pop) * 100, 2),
            "LEP_Pct_of_NYC_Pop": round((total_lep / nyc_pop) * 100, 2),
        }
    ]
)

lep_final = pd.concat([lep_df, lep_total_row], ignore_index=True)

# Export both tables to different tabs of the same Excel workbook
output_path.parent.mkdir(parents=True, exist_ok=True)
with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
    speakers_final.to_excel(writer, index=False, sheet_name="Home Languages")
    lep_final.to_excel(writer, index=False, sheet_name="LEP by Language")

print(f"Exported both sheets to {output_path}")
print("\nTop languages by LEP speakers:")
print(lep_final.head(10))