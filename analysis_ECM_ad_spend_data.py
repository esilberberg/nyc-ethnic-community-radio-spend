import pandas as pd
from clean_ECM_ad_spend_data import clean_ECM_ad_spend_data

pd.options.display.float_format = '{:,.2f}'.format

CSV_FILE = 'data/Agency-Ad-Spends/2022-2025_City_Ad_Spend.csv'
TARGET_YEARS = [2022, 2023, 2024, 2025]
YEAR_SPAN_SUFFIX = f'{TARGET_YEARS[0]}_{TARGET_YEARS[-1]}'

AGENCY_COL = 'City Agency'
MEDIA_STD_COL = 'Media Type (Standardized)'
OUTLET_COL = 'Media Outlet Name (Standardized)'
LANG_COL = 'Language_List'
SPEND_COL = 'Net Spend Amount'
DATE_COL = 'Run Start Date'
YEAR_COL = 'Year'
MEDIA_GROUP_COL = 'Media_Group'


def add_share_pct(df, value_col, denom, out_col):
    """Add a percentage share column from a scalar denominator or Series."""
    return df.assign(**{out_col: lambda g: (g[value_col] / denom) * 100})


def summarize_spend(df, group_cols, total_col='total_spend', count_col='num_of_ads', avg_col='avg_spend_per_ad'):
    """Aggregate total spend, ad count, and average spend per ad."""
    return (
        df.groupby(group_cols, dropna=False)
        .agg(
            **{
                total_col: (SPEND_COL, 'sum'),
                count_col: (SPEND_COL, 'count'),
            }
        )
        .assign(**{avg_col: lambda g: g[total_col] / g[count_col]})
    )


def pivot_years_wide(long_df, index_cols, value_col, years=TARGET_YEARS, fill_value=0.0, as_int=False):
    """Pivot a long DataFrame across target years with missing years filled."""
    pivoted = long_df.pivot(index=index_cols, columns=YEAR_COL, values=value_col)
    year_keys = []
    for yr in years:
        if yr not in pivoted.columns:
            pivoted[yr] = fill_value
        year_keys.append(yr)

    wide = pivoted[year_keys].copy()
    wide.columns = [str(yr) for yr in years]
    for col in wide.columns:
        wide[col] = wide[col].fillna(fill_value)
        if as_int:
            wide[col] = wide[col].astype(int)
    return wide


ad_spends, ad_spends_exploded_languages = clean_ECM_ad_spend_data(CSV_FILE)

ad_spends[YEAR_COL] = ad_spends[DATE_COL].dt.year
ad_spends_filtered = ad_spends[ad_spends[YEAR_COL].isin(TARGET_YEARS)].copy()

exploded_filtered = ad_spends_exploded_languages.assign(
    **{YEAR_COL: lambda df: df[DATE_COL].dt.year}
)
exploded_filtered = exploded_filtered[exploded_filtered[YEAR_COL].isin(TARGET_YEARS)].copy()


# 1. ------------------ Analysis of Ad Spend by Media Type ------------------
online_ads = ['Digital', 'Search', 'Digital Publications', 'Social Media', 'digital', 'Programmatic']
out_of_home_ads = ['Out of Home', 'Digital Out of Home']

media_group_map = {
    **{val: 'Online' for val in online_ads},
    **{val: 'Out of Home' for val in out_of_home_ads},
}

ad_spends_filtered[MEDIA_GROUP_COL] = (
    ad_spends_filtered[MEDIA_STD_COL]
    .map(media_group_map)
    .fillna(ad_spends_filtered[MEDIA_STD_COL])
)


def summarize_media(df, group_cols, yearly=False):
    """Build media summary overall or within each year."""
    summary = summarize_spend(df, group_cols).reset_index()
    if not yearly:
        denom = df[SPEND_COL].sum()
        return (
            add_share_pct(summary, 'total_spend', denom, 'pct_of_spend')
            .sort_values('total_spend', ascending=False)
            .reset_index(drop=True)
        )

    summary['year_total_spend'] = summary.groupby(YEAR_COL)['total_spend'].transform('sum')
    return (
        add_share_pct(summary, 'total_spend', summary['year_total_spend'], 'pct_of_year_spend')
        .sort_values([YEAR_COL, 'total_spend'], ascending=[True, False])
        .reset_index(drop=True)
    )


# 1.1 *** Total ad spend per media type ***
total_media_summary = summarize_media(ad_spends_filtered, [MEDIA_GROUP_COL], yearly=False)

# 1.2 *** Per-year (2022-2025) ad spend by media type ***
yearly_media_summary = summarize_media(ad_spends_filtered, [YEAR_COL, MEDIA_GROUP_COL], yearly=True)

# 1.3 *** Agency spend per media type ***
agency_total_col = f'Agency_Total_{YEAR_SPAN_SUFFIX}'
long_agency_media = (
    ad_spends_filtered.groupby([AGENCY_COL, MEDIA_GROUP_COL], dropna=False)[SPEND_COL]
    .sum()
    .reset_index(name='spend')
)
media_col_order = (
    long_agency_media.groupby(MEDIA_GROUP_COL, dropna=False)['spend']
    .sum()
    .sort_values(ascending=False)
    .index.tolist()
)
agency_media_summary = (
    long_agency_media.pivot(index=AGENCY_COL, columns=MEDIA_GROUP_COL, values='spend')
    .reindex(columns=media_col_order, fill_value=0.0)
    .fillna(0.0)
)
agency_media_summary[agency_total_col] = agency_media_summary[media_col_order].sum(axis=1)
agency_media_summary = (
    agency_media_summary.reset_index()
    .rename(columns={AGENCY_COL: 'Agency'})[['Agency', agency_total_col] + media_col_order]
    .sort_values(agency_total_col, ascending=False)
    .reset_index(drop=True)
)

# 1.4 *** Total Agency spend per media type ***
agency_media_long_summary = (
    ad_spends_filtered.groupby([AGENCY_COL, MEDIA_GROUP_COL], dropna=False)[SPEND_COL]
    .sum()
    .reset_index(name=f'Spend_{YEAR_SPAN_SUFFIX}')
)
agency_media_long_summary[agency_total_col] = (
    agency_media_long_summary.groupby(AGENCY_COL, dropna=False)[f'Spend_{YEAR_SPAN_SUFFIX}'].transform('sum')
)
agency_media_long_summary = (
    add_share_pct(
        agency_media_long_summary,
        f'Spend_{YEAR_SPAN_SUFFIX}',
        agency_media_long_summary[agency_total_col],
        'Pct_of_Agency_Spend',
    )
    .rename(columns={AGENCY_COL: 'Agency', MEDIA_GROUP_COL: 'Media Type'})[[
        'Agency',
        'Media Type',
        f'Spend_{YEAR_SPAN_SUFFIX}',
        agency_total_col,
        'Pct_of_Agency_Spend',
    ]]
    .sort_values([agency_total_col, 'Agency', f'Spend_{YEAR_SPAN_SUFFIX}'], ascending=[False, True, False])
    .reset_index(drop=True)
)


# 2. ------------------ Analysis of Ad Spend for Radio ------------------
ad_spends_radio = ad_spends[ad_spends[MEDIA_STD_COL].str.contains('radio', case=False, na=False)].copy()
total_radio_spend = ad_spends_radio[SPEND_COL].sum()

# 2.1 *** Total ad spend per year ***
radio_spend_per_year = (
    ad_spends_radio.groupby(YEAR_COL, dropna=False)[SPEND_COL]
    .sum()
    .sort_index()
    .reset_index(name='Total Spend')
)
radio_spend_per_year = add_share_pct(radio_spend_per_year, 'Total Spend', total_radio_spend, 'pct_of_radio_spend')

# 2.2 *** Total ad spend per radio station ***
total_spend_per_station = (
    ad_spends_radio.groupby(OUTLET_COL, dropna=False)[SPEND_COL]
    .sum()
    .sort_values(ascending=False)
    .reset_index(name='Total Spend')
)
total_spend_per_station = add_share_pct(
    total_spend_per_station, 'Total Spend', total_radio_spend, 'pct_of_radio_spend'
)

# 2.3 *** Spend by radio station per year 2022-2025 ***
ad_spends_radio_yr = ad_spends_radio[ad_spends_radio[YEAR_COL].isin(TARGET_YEARS)]
long_station_year = summarize_spend(
    ad_spends_radio_yr, [YEAR_COL, OUTLET_COL], total_col='total'
).reset_index()
long_station_year['year_radio_spend'] = long_station_year.groupby(YEAR_COL)['total'].transform('sum')
long_station_year = add_share_pct(
    long_station_year, 'total', long_station_year['year_radio_spend'], 'pct_of_year_radio_spend'
)

metric_defs = [
    ('total', 'total', 0.0, False),
    ('pct_of_year_radio_spend', 'pct of year radio spend', 0.0, False),
    ('num_of_ads', 'num of ads', 0, True),
    ('avg_spend_per_ad', 'avg spend per ad', 0.0, False),
]

station_blocks = []
for raw_key, suffix, fill_val, is_int in metric_defs:
    block = pivot_years_wide(
        long_station_year, [OUTLET_COL], raw_key, fill_value=fill_val, as_int=is_int
    )
    block.columns = [f'{yr} {suffix}' for yr in TARGET_YEARS]
    station_blocks.append(block)

station_spend_by_year = pd.concat(station_blocks, axis=1).reset_index()
year_total_cols = [f'{yr} total' for yr in TARGET_YEARS]
station_spend_by_year = (
    station_spend_by_year.assign(_sort_total=lambda df: df[year_total_cols].sum(axis=1))
    .sort_values('_sort_total', ascending=False)
    .drop(columns=['_sort_total'])
    .reset_index(drop=True)
)


# 2.4 *** Total spend per language ***
exploded_radio_all = ad_spends_exploded_languages[
    ad_spends_exploded_languages[MEDIA_STD_COL].str.contains('radio', case=False, na=False)
]
radio_spend_per_language = (
    summarize_spend(exploded_radio_all, [LANG_COL])
    .sort_values('total_spend', ascending=False)
    .reset_index()
    .rename(columns={LANG_COL: 'Language'})
)
radio_spend_per_language = add_share_pct(
    radio_spend_per_language, 'total_spend', total_radio_spend, 'pct_of_radio_spend'
)


# 2.5 *** Spend per language per year ***
exploded_radio_yr = exploded_filtered[
    exploded_filtered[MEDIA_STD_COL].str.contains('radio', case=False, na=False)
]
long_lang_year = (
    exploded_radio_yr.groupby([YEAR_COL, LANG_COL], dropna=False)[SPEND_COL]
    .sum()
    .reset_index(name='spend')
)
long_lang_year['year_lang_total'] = long_lang_year.groupby(YEAR_COL)['spend'].transform('sum')
long_lang_year = add_share_pct(long_lang_year, 'spend', long_lang_year['year_lang_total'], 'pct')

lang_spend_wide = pivot_years_wide(long_lang_year, [LANG_COL], 'spend', fill_value=0.0)
lang_pct_wide = pivot_years_wide(long_lang_year, [LANG_COL], 'pct', fill_value=0.0)
lang_pct_wide.columns = [f'{yr}_pct' for yr in TARGET_YEARS]

lang_cols_order = []
for yr in TARGET_YEARS:
    lang_cols_order.extend([str(yr), f'{yr}_pct'])

year_str_cols = [str(yr) for yr in TARGET_YEARS]
lang_spend_by_year = (
    pd.concat([lang_spend_wide, lang_pct_wide], axis=1)[lang_cols_order]
    .assign(_sort_total=lambda df: df[year_str_cols].sum(axis=1))
    .sort_values('_sort_total', ascending=False)
    .drop(columns=['_sort_total'])
    .reset_index()
)


# 2.6 *** Spend per City Agency per language per year ***
lang_span_total_col = f'Total_{YEAR_SPAN_SUFFIX}'
long_agency_lang_year = (
    exploded_radio_yr.groupby([YEAR_COL, AGENCY_COL, LANG_COL], dropna=False)[SPEND_COL]
    .sum()
    .reset_index(name='spend')
)
agency_lang_by_year = (
    pivot_years_wide(long_agency_lang_year, [AGENCY_COL, LANG_COL], 'spend', fill_value=0.0)
    .reset_index()
    .rename(columns={AGENCY_COL: 'Agency', LANG_COL: 'Language'})
)
agency_lang_by_year[lang_span_total_col] = agency_lang_by_year[year_str_cols].sum(axis=1)
agency_lang_by_year = (
    agency_lang_by_year.sort_values(lang_span_total_col, ascending=False)
    .reset_index(drop=True)
)


# 2.7 *** Languages per agency ***
distinct_langs = (
    exploded_radio_yr.dropna(subset=[LANG_COL])
    .groupby(AGENCY_COL, dropna=False)[LANG_COL]
    .nunique()
    .rename('Distinct Languages')
)
long_agency_27 = (
    exploded_radio_yr.groupby([YEAR_COL, AGENCY_COL], dropna=False)[SPEND_COL]
    .sum()
    .reset_index(name='spend')
)
agency_langs_summary = (
    pivot_years_wide(long_agency_27, [AGENCY_COL], 'spend', fill_value=0.0)
    .join(distinct_langs)
    .assign(**{'Distinct Languages': lambda df: df['Distinct Languages'].fillna(0).astype(int)})
    .reset_index()
    .rename(columns={AGENCY_COL: 'Agency'})
)
agency_langs_summary['Total Spend'] = agency_langs_summary[year_str_cols].sum(axis=1)
grand_total_27 = agency_langs_summary['Total Spend'].sum()
agency_langs_summary = add_share_pct(
    agency_langs_summary, 'Total Spend', grand_total_27, 'Pct of total'
)
final_cols_27 = ['Agency', 'Distinct Languages'] + year_str_cols + ['Total Spend', 'Pct of total']
agency_langs_summary = (
    agency_langs_summary[final_cols_27]
    .sort_values('Total Spend', ascending=False)
    .reset_index(drop=True)
)

# 3. ------------------ Export All Reports to Excel ------------------
output_excel = 'ad_spend_reports_2022_2025.xlsx'

reports_to_export = {
    '1.1 Total Spend x Media Type': total_media_summary,
    '1.2 Yearly Spend x Media Type': yearly_media_summary,
    '1.3 Agency Media x Type': agency_media_summary,
    '1.4 Agency Media Share + Tot': agency_media_long_summary,
    '2.1 Yearly Radio Spend': radio_spend_per_year,
    '2.2 Total Spend x Station': total_spend_per_station,
    '2.3 Yearly Station Spend': station_spend_by_year,
    '2.4 Total Spend x Radio Lang': radio_spend_per_language,
    '2.5 Yearly Radio Spend x Lang': lang_spend_by_year,
    '2.6 Yearly Agency Lang Spend': agency_lang_by_year,
    '2.7 Agency Lang Count + Tot': agency_langs_summary,
}

with pd.ExcelWriter(output_excel, engine='openpyxl') as writer:
    for sheet_name, df in reports_to_export.items():
        df.to_excel(writer, sheet_name=sheet_name, index=False)

print(f'Saved {len(reports_to_export)} reports to {output_excel}')