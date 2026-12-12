"""Cleaning Mayor's Office of Ethnic and Community Media (MOECM) Local Law 83 - City Agency Advertising Spend data.

Provides functions to load the ad-spend CSV, parse start dates (with a
Fiscal Year fallback when years are omitted or multiple run dates are listed),
clean net spend amounts, standardize agency and media outlet names, map media
types via an Excel codebook, and normalize/explode language labels into
standardized and catch-all categories.

Calling clean_ECM_ad_spend_data() produces two DataFrames:
ad_spends and ad_spends_exploded_languages
"""

from pathlib import Path
import re
import pandas as pd

CODEBOOK_PATH = 'data/codebook_media_types.xlsx'

AGENCY_MAP = {
    'nycps': 'NYC Public Schools',
    'nyc public schools': 'NYC Public Schools',
}

OUTLET_MAP = {
    'audacy (1010 wins)': '1010 WINS',
    'hot97': 'Hot 97',
    'hot 97': 'Hot 97',
    'k-radio am 1660': 'K-Radio AM 1660',
    'rusa radio, inc.': 'RUSA Radio, Inc.',
    'sunuafrik': 'Sunuafrik Radio',
    'sunuafrik radio': 'Sunuafrik Radio',
    'aktina': 'Aktina FM Radio',
    'aktina fm radio': 'Aktina FM Radio',
    'radio rampa': 'Radio Rampa LLC',
    'radio rampa llc': 'Radio Rampa LLC',
    'radio zindagi': 'WBWD - Radio Zindagi',
    'wbwd - radio zindagi': 'WBWD - Radio Zindagi',
    '711 wor': 'WOR-AM 711 - The Voice of New York',
    'wor-am - the voice of new york': 'WOR-AM 711 - The Voice of New York',
    'whqht': 'Hot 105 (WHQT)',
    'hot 105 (whqt)': 'Hot 105 (WHQT)',
    'fm87.7 voice of ny radio korea': 'Voice of NY Radio Korea FM 87.7',
    'voice of ny radio korea': 'Voice of NY Radio Korea',
}

LANGUAGE_MAP = {
    'chinese mandarin': 'Mandarin',
    'mandarin': 'Mandarin',
    'chinese cantonese': 'Cantonese',
    'chinese/cantonese': 'Cantonese',
    'cantonese': 'Cantonese',
    'chinese traditional': 'Chinese',
    'traditional chinese': 'Chinese',
    'bengali bangla': 'Bengali',
    'bangledash/bengali': 'Bengali',
    'bangledash': 'Bengali',
    'bangla': 'Bengali',
    'traditional bengali': 'Bengali',
    'haitian': 'Haitian Creole',
    'haitian creole': 'Haitian Creole',
    'haitian creolw': 'Haitian Creole',
    'haitian/creole': 'Haitian Creole',
    'creole': 'Haitian Creole',
    'french hatian': 'Haitian Creole',
    'jewish/yiddish': 'Yiddish',
    'jewish': 'Yiddish',
    'south asian/urdu': 'Urdu',
}

# Catch-all categories to align with American Community Survey and historical reporting
CHINESE_CATCHALL = 'Chinese (incl. Mandarin and Cantonese)'
WEST_AFRICAN_CATCHALL = 'West African Languages (incl. Fulani, Bambara, Wolof)'

CATCHALL_MAP = {
    'Chinese': CHINESE_CATCHALL,
    'Mandarin': CHINESE_CATCHALL,
    'Cantonese': CHINESE_CATCHALL,
    'Yoruba': WEST_AFRICAN_CATCHALL,
    'Twi': WEST_AFRICAN_CATCHALL,
    'Igbo': WEST_AFRICAN_CATCHALL,
    'Fulani': WEST_AFRICAN_CATCHALL,
    'Bambara': WEST_AFRICAN_CATCHALL,
    'Wolof': WEST_AFRICAN_CATCHALL,
    'African': WEST_AFRICAN_CATCHALL,
    'West African': WEST_AFRICAN_CATCHALL,
}


def extract_fiscal_year(fy_val):
    """Extract a 4-digit year from a fiscal year string such as 'FY 2025'."""
    if pd.isna(fy_val):
        return None
    match = re.search(r'\bFY\s*(\d{4})\b', str(fy_val).strip(), flags=re.IGNORECASE)
    return match.group(1) if match else None


def parse_run_start_date(row):
    """Uses first run date in a row, falling back to Fiscal Year if needed."""
    val = row['Run Start Date']
    if pd.isna(val):
        return pd.NaT

    first_token = str(val).split(',')[0].strip()
    if not first_token:
        return pd.NaT

    if first_token.count('/') == 1:
        fy_year = extract_fiscal_year(row.get('Fiscal Year'))
        if fy_year:
            first_token = f'{first_token}/{fy_year}'

    parsed = pd.to_datetime(first_token, format='mixed', errors='coerce')

    if pd.isna(parsed) and not re.search(r'\b\d{2,4}\b', first_token):
        fy_year = extract_fiscal_year(row.get('Fiscal Year'))
        if fy_year:
            parsed = pd.to_datetime(f'{first_token} {fy_year}', format='mixed', errors='coerce')

    return parsed


def clean_agency_name(val):
    """Normalize whitespace and standard variants in city agency names."""
    if pd.isna(val):
        return 'Unknown'
    cleaned = re.sub(r'\s+', ' ', str(val).strip())
    if not cleaned:
        return 'Unknown'
    return AGENCY_MAP.get(cleaned.lower(), cleaned)


def clean_outlet_name(val):
    """Normalize whitespace, encoding artifacts, and known duplicates in outlet names."""
    if pd.isna(val):
        return val
    cleaned = re.sub(r'\s+', ' ', str(val).strip())
    if not cleaned:
        return val
    if cleaned.startswith('WQBU'):
        return 'WQBU - Qué Buena Nueva York'
    spaced = re.sub(r'(?<=[A-Za-z])(?=\d)', ' ', cleaned)
    return OUTLET_MAP.get(spaced.lower(), OUTLET_MAP.get(cleaned.lower(), cleaned))


def build_media_type_lookup(codebook_path=CODEBOOK_PATH, sheet_name='Data'):
    """Build a (Media Type (Standardized), Media Type (Agency submission)) -> Code dict."""
    if not codebook_path or not Path(codebook_path).exists():
        return {}
    codebook_df = pd.read_excel(codebook_path, sheet_name=sheet_name)
    return {
        (
            '' if pd.isna(row['Media Type (Standardized)']) else str(row['Media Type (Standardized)']).strip(),
            '' if pd.isna(row['Media Type (Agency submission)']) else str(row['Media Type (Agency submission)']).strip(),
        ): row['Code']
        for _, row in codebook_df.iterrows()
    }


def map_media_type(val, lookup=None):
    """Map a (Media Type (Standardized), Media Type (Agency submission)) tuple to a codebook Code."""
    if not lookup or not isinstance(val, tuple) or len(val) != 2:
        return None
    std_val, agency_val = val
    key = (
        '' if pd.isna(std_val) else str(std_val).strip(),
        '' if pd.isna(agency_val) else str(agency_val).strip(),
    )
    return lookup.get(key)


def clean_language_cell(val):
    """Split and normalize raw language strings into deduplicated language names."""
    if pd.isna(val):
        return []
    text = re.sub(r'[()]', ' ', str(val))
    normalized = re.sub(r'\s*[,/|]\s*|\s+-\s+|(?<=[A-Za-z])-(?=[A-Za-z])', '|', text.strip())
    tokens = []
    for part in normalized.split('|'):
        token = re.sub(r'\s+', ' ', part.strip(' ,/|()-')).strip()
        if not token:
            continue
        key = token.lower()
        mapped = LANGUAGE_MAP.get(key, token.title())
        if mapped not in tokens:
            tokens.append(mapped)
    return tokens


def map_to_catchall_languages(lang_list):
    """Map standardized language names to catch-all names."""
    mapped_list = []
    for lang in lang_list:
        target = CATCHALL_MAP.get(lang, lang)
        if target not in mapped_list:
            mapped_list.append(target)
    return mapped_list


def clean_ECM_ad_spend_data(csv_path, codebook_path=CODEBOOK_PATH):
    """Clean Mayor's Office of Ethnic and Community Media (MOECM) Local Law 83
    City Agency Advertising Spend data.

    Args:
        csv_path: Path or file-like object for the raw ad-spend CSV file.
        codebook_path: Optional path to the Excel media-type codebook workbook.

    Returns:
        tuple[pd.DataFrame, pd.DataFrame]: A tuple of ``(ad_spends, ad_spends_exploded_languages)``:
            1. ad_spends: One row per ad purchase with clean dates, net spend
               amounts over $0, standardized agency/outlet names, and a
               ``Media Type (Codebook)`` column when a codebook is available.
               Use this for overall totals.
            2. ad_spends_exploded_languages: The same ad purchases, but if a
               row lists more than one language group, that row repeats once
               for each language in ``Language_List``. Use this to group or
               count spending by language.
    """
    ad_spends = pd.read_csv(csv_path)

    # 1.1 Clean Dates
    ad_spends['Run Start Date'] = ad_spends.apply(parse_run_start_date, axis=1)

    # 1.2 Clean Spend Amounts and remove $0 spends
    ad_spends['Net Spend Amount'] = pd.to_numeric(
        ad_spends['Net Spend Amount'].astype(str).str.replace(r'[$,]', '', regex=True),
        errors='coerce',
    )
    ad_spends = ad_spends[ad_spends['Net Spend Amount'] > 0].copy()

    # 1.3 Standardize Agency, Outlet names, and Media Type codebook mapping
    ad_spends['City Agency'] = ad_spends['City Agency'].apply(clean_agency_name)
    if 'Media Outlet Name (Standardized)' in ad_spends.columns:
        ad_spends['Media Outlet Name (Standardized)'] = ad_spends[
            'Media Outlet Name (Standardized)'
        ].apply(clean_outlet_name)

    media_lookup = build_media_type_lookup(codebook_path)
    if media_lookup and {'Media Type (Standardized)', 'Media Type (Agency submission)'}.issubset(
        ad_spends.columns
    ):
        pair_series = pd.Series(
            zip(ad_spends['Media Type (Standardized)'], ad_spends['Media Type (Agency submission)']),
            index=ad_spends.index,
        )
        ad_spends['Media Type (Codebook)'] = pair_series.apply(
            lambda pair: map_media_type(pair, media_lookup)
        )

    # 1.4 Standardize messy Language strings and explode into one row per language
    ad_spends_exploded_languages = (
        ad_spends.assign(
            Language_List=ad_spends['Language']
            .apply(clean_language_cell)
            .apply(map_to_catchall_languages)
        )
        .explode('Language_List')
        .dropna(subset=['Language_List'])
    )

    return ad_spends, ad_spends_exploded_languages