"""Cleaning Mayor's Office of Ethnic and Community Media (MOECM) Local Law 83 - City Agency Advertising Spend data.

Provides functions to load the ad-spend CSV, parse start dates (with a
Fiscal Year fallback when years are omitted or multiple run dates are listed),
clean net spend amounts, standardize agency names, and normalize/explode
language labels into standardized and catch-all categories.

Calling clean_ECM_ad_spend_data() produces two DataFrames:
ad_spends and ad_spends_exploded_languages
"""

import re
import pandas as pd

AGENCY_MAP = {
    'nycps': 'NYC Public Schools',
    'nyc public schools': 'NYC Public Schools',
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


def clean_ECM_ad_spend_data(csv_path):
    """Clean Mayor's Office of Ethnic and Community Media (MOECM) Local Law 83
    City Agency Advertising Spend data.

    Args:
        csv_path: Path or file-like object for the raw ad-spend CSV file.

    Returns:
        tuple[pd.DataFrame, pd.DataFrame]: A tuple of ``(ad_spends, ad_spends_exploded_languages)``:
            1. ad_spends: One row per ad purchase with clean dates, net spend
               amounts over $0, and standardized agency names. Use this for
               overall totals.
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

    # 1.3 Standardize Agency names
    ad_spends['City Agency'] = ad_spends['City Agency'].apply(clean_agency_name)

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