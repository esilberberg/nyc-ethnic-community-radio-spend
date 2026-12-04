import pandas as pd

base_path = 'data/Citywide_Marketing_Directories'
media_col = 'Type of Media'   
outlet_col = 'Media Outlet Name'         

dfs = {
    2023: pd.read_csv(f'{base_path}/2023_Citywide_Marketing_Directory.csv'),
    2024: pd.read_csv(f'{base_path}/2024_Citywide_Marketing_Directory.csv'),
    2025: pd.read_csv(f'{base_path}/2025_Citywide_Marketing_Directory.csv'),
}

def filter_radio(df, col=media_col):
    return df[df[col].str.contains('radio', case=False, na=False)].copy()

def get_stations(df, col=outlet_col):
    return set(df[col].dropna().str.strip())

def exploded_counts(df, col, label_name):
    return (
        df[col]
        .dropna()
        .str.split(r'\s*\|\s*', regex=True)
        .explode()
        .str.strip()
        .value_counts()
        .reset_index(name='Count')
        .rename(columns={'index': label_name, col: label_name})
    )

radio_stations = {
    year: get_stations(filter_radio(df))
    for year, df in dfs.items()
}
df_yearly_counts = pd.DataFrame([
    {'Year': year, 'Radio Stations': len(radio_stations[year])}
    for year in [2023, 2024, 2025]
])

radio_2025 = filter_radio(dfs[2025])
df_languages = exploded_counts(radio_2025, 'Languages Served', 'Language')
df_communities = exploded_counts(radio_2025, 'Community Served (General)', 'Community')

output_file = 'analysis_radio_stations.xlsx'

with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
    df_yearly_counts.to_excel(writer, sheet_name='Stations by Year', index=False)
    radio_2025.to_excel(writer, sheet_name='2025 Radio Stations', index=False)
    df_languages.to_excel(writer, sheet_name='2025 Languages Served', index=False)
    df_communities.to_excel(writer, sheet_name='2025 Community Served', index=False)

print(f"Analysis completed. Results saved to '{output_file}'.")