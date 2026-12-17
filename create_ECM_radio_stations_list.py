from pathlib import Path
import pandas as pd

script_dir = Path(__file__).resolve().parent
base_path = Path('data/Citywide_Marketing_Directories')
years = [2023, 2024, 2025]

dfs = {
    yr: pd.read_csv(base_path / f'{yr}_Citywide_Marketing_Directory.csv')
    for yr in years
}


def resolve_col(df: pd.DataFrame, candidates: list[str]) -> str | None:
    """Return the first matching column name (case-insensitive fallback)."""
    lower_map = {c.strip().lower(): c for c in df.columns}
    for cand in candidates:
        if cand in df.columns:
            return cand
        hit = lower_map.get(cand.strip().lower())
        if hit:
            return hit
    return None


def clean_str(val) -> str | None:
    if pd.isna(val):
        return None
    s = str(val).strip()
    return s if s and s.lower() not in {'nan', 'none', 'n/a', 'na'} else None


def join_unique(series: pd.Series, sep: str = '; ') -> str:
    seen = {}
    for item in series:
        val = clean_str(item)
        if not val:
            continue
        # Split multi-value cells if delimited by semicolons or pipes
        for part in val.replace('|', ';').split(';'):
            part_clean = part.strip()
            if part_clean and part_clean.lower() not in seen:
                seen[part_clean.lower()] = part_clean
    return sep.join(seen.values()) if seen else 'Not available'


radio_frames = []

for yr, df in dfs.items():
    df = df.copy()
    df.columns = [c.strip() for c in df.columns]

    media_col = resolve_col(df, ['Type of Media', 'Media Type'])
    outlet_col = resolve_col(df, ['Media Outlet Name', 'Outlet Name', 'Media Outlet'])
    lang_col = resolve_col(df, ['Languages Served', 'Language Served', 'Languages'])
    comm_gen_col = resolve_col(df, ['Community Served (General)', 'Community (Standard)'])
    comm_spec_col = resolve_col(df, ['Community Served (Specific)', 'Community (Submission)'])
    web_col = resolve_col(df, ['Outlet Website', 'Website', 'URL'])

    if not media_col or not outlet_col:
        raise KeyError(f'Missing required columns in {yr}. Found: {list(df.columns)}')

    mask = df[media_col].astype(str).str.contains('Radio', case=False, na=False)
    sub = df.loc[mask].copy()

    sub['_year'] = yr
    sub['_outlet'] = sub[outlet_col].apply(clean_str)
    sub['_language'] = sub[lang_col] if lang_col else pd.NA
    sub['_comm_general'] = sub[comm_gen_col] if comm_gen_col else pd.NA
    sub['_comm_specific'] = sub[comm_spec_col] if comm_spec_col else pd.NA
    sub['_website'] = sub[web_col] if web_col else pd.NA

    sub = sub.dropna(subset=['_outlet'])
    radio_frames.append(
        sub[['_year', '_outlet', '_language', '_comm_general', '_comm_specific', '_website']]
    )

all_radio = pd.concat(radio_frames, ignore_index=True)

# Normalize outlet name key for deduplication while preserving display name
all_radio['_outlet_key'] = all_radio['_outlet'].str.lower().str.replace(r'\s+', ' ', regex=True)

rows = []
for key, grp in all_radio.groupby('_outlet_key', sort=True):
    present_years = ', '.join(str(y) for y in sorted(grp['_year'].unique()))
    display_name = grp['_outlet'].iloc[0]

    # Combine general and specific community served if both exist
    comm_gen = join_unique(grp['_comm_general'])
    comm_spec = join_unique(grp['_comm_specific'])
    if comm_gen != 'Not available' and comm_spec != 'Not available':
        community_combined = f'{comm_gen} (Specific: {comm_spec})'
    elif comm_spec != 'Not available':
        community_combined = comm_spec
    else:
        community_combined = comm_gen

    rows.append({
        'Radio Station': display_name,
        'Years Listed': present_years,
        'Languages Served': join_unique(grp['_language']),
        'Community Served': community_combined,
        'Website': join_unique(grp['_website'], sep=', '),
    })

report_df = pd.DataFrame(rows).sort_values('Radio Station').reset_index(drop=True)
report_df.to_csv(script_dir / 'master_radio_stations_directory_2023_2025.csv', index=False)
