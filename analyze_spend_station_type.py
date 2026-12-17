# Includes master_radio_stations_directory_2023_2025.csv
# Includes Table 2.2 from ad_spend_reports_2022_2025.xlsx
# Includes determining station ownership from FCC Inspection Files or station website.
# All this creates: station_spend_and_ownership.xlsx

import pandas as pd

excel_file = 'reports/station_spend_and_ownership.xlsx'
output_file = 'reports/station_spend_analysis_report.xlsx'

df = pd.read_excel(excel_file)

# Normalize key text columns once for clean, case-agnostic matching
ownership = df['Ownership'].str.strip().str.casefold()

# Remove rows where Ownership is not a radio station
df = df[ownership != 'not radio'].copy()

# Re-align normalized Series after filtering
ownership = df['Ownership'].str.strip().str.casefold()
in_directory = df['In MOECM Directory?'].str.strip().str.casefold()

# Total Radio Spend 2022-2025
total_spend = df['Total Spend'].sum()

# --- ECM Radio Spend (in directory = Y) ---
ecm_stations = df[in_directory == 'y']
ecm_spend = ecm_stations['Total Spend'].sum()
ecm_percent = (ecm_spend / total_spend) * 100

# ECM Commercial Radio Stations
ecm_commercial = ecm_stations[ecm_stations['Ownership'].str.strip().str.casefold() != 'independent']
ecm_commercial_spend = ecm_commercial['Total Spend'].sum()
ecm_commercial_pct = (ecm_commercial_spend / ecm_spend) * 100

# ECM Independent Radio Stations
ecm_indie = ecm_stations[ecm_stations['Ownership'].str.strip().str.casefold() == 'independent']
ecm_indie_spend = ecm_indie['Total Spend'].sum()
ecm_indie_pct = (ecm_indie_spend / ecm_spend) * 100

# --- Non-ECM Radio Spend (in directory = N) ---
non_ecm_stations = df[in_directory == 'n']
non_ecm_spend = non_ecm_stations['Total Spend'].sum()
non_ecm_percent = (non_ecm_spend / total_spend) * 100

# Non-ECM Commercial Radio Stations
non_ecm_commercial = non_ecm_stations[non_ecm_stations['Ownership'].str.strip().str.casefold() != 'independent']
non_ecm_commercial_spend = non_ecm_commercial['Total Spend'].sum()
non_ecm_commercial_pct = (non_ecm_commercial_spend / non_ecm_spend) * 100

# Non-ECM Independent Radio Stations
non_ecm_indie = non_ecm_stations[non_ecm_stations['Ownership'].str.strip().str.casefold() == 'independent']
non_ecm_indie_spend = non_ecm_indie['Total Spend'].sum()
non_ecm_indie_pct = (non_ecm_indie_spend / non_ecm_spend) * 100

# --- Overall Commercial vs. Indie Totals ---
total_commercial = df[ownership != 'independent']
total_commercial_spend = total_commercial['Total Spend'].sum()
total_commercial_percent = (total_commercial_spend / total_spend) * 100

total_indie = df[ownership == 'independent']
total_indie_spend = total_indie['Total Spend'].sum()
total_indie_percent = (total_indie_spend / total_spend) * 100

# --- Tab 1: Commercial Ownership Analysis ---
commercial_summary = (
    df.loc[ownership != 'independent']
    .groupby('Ownership', dropna=False, as_index=False)
    .agg(
        station_count=('Total Spend', 'size'),
        total_spend=('Total Spend', 'sum'),
    )
    .assign(pct_of_total_spend=lambda x: (x['total_spend'] / total_spend) * 100)
    .sort_values('total_spend', ascending=False)
)

total_row = pd.DataFrame({
    'Ownership': ['Total'],
    'station_count': [commercial_summary['station_count'].sum()],
    'total_spend': [commercial_summary['total_spend'].sum()],
    'pct_of_total_spend': [commercial_summary['pct_of_total_spend'].sum()],
})

commercial_summary = pd.concat([commercial_summary, total_row], ignore_index=True)

# --- Tab 2: ECM Ownership Analysis ---
ecm_summary = pd.DataFrame([
    {'Category': 'ECM Spend (In Directory = Y)', 'station_count': len(ecm_stations), 'total_spend': ecm_spend, 'pct_share': ecm_percent, 'pct_basis': 'of Total Radio Spend'},
    {'Category': '  Commercial ECM', 'station_count': len(ecm_commercial), 'total_spend': ecm_commercial_spend, 'pct_share': ecm_commercial_pct, 'pct_basis': 'of ECM Spend'},
    {'Category': '  Indie ECM', 'station_count': len(ecm_indie), 'total_spend': ecm_indie_spend, 'pct_share': ecm_indie_pct, 'pct_basis': 'of ECM Spend'},
    {'Category': 'Non-ECM Spend (In Directory = N)', 'station_count': len(non_ecm_stations), 'total_spend': non_ecm_spend, 'pct_share': non_ecm_percent, 'pct_basis': 'of Total Radio Spend'},
    {'Category': '  Commercial Non-ECM', 'station_count': len(non_ecm_commercial), 'total_spend': non_ecm_commercial_spend, 'pct_share': non_ecm_commercial_pct, 'pct_basis': 'of Non-ECM Spend'},
    {'Category': '  Indie Non-ECM', 'station_count': len(non_ecm_indie), 'total_spend': non_ecm_indie_spend, 'pct_share': non_ecm_indie_pct, 'pct_basis': 'of Non-ECM Spend'},
    {'Category': 'Total Commercial Spend', 'station_count': len(total_commercial), 'total_spend': total_commercial_spend, 'pct_share': total_commercial_percent, 'pct_basis': 'of Total Radio Spend'},
    {'Category': 'Total Indie Spend', 'station_count': len(total_indie), 'total_spend': total_indie_spend, 'pct_share': total_indie_percent, 'pct_basis': 'of Total Radio Spend'},
    {'Category': 'Total Radio Spend (2022-2025)', 'station_count': len(df), 'total_spend': total_spend, 'pct_share': 100.0, 'pct_basis': 'of Total Radio Spend'},
])

# --- Export to Excel ---
with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
    commercial_summary.to_excel(writer, sheet_name='1 Commercial Ownership Analysis', index=False)
    ecm_summary.to_excel(writer, sheet_name='2 ECM Ownership Analysis', index=False)

print(f'Saved workbook to {output_file}')

