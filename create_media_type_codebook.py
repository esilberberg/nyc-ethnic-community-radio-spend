"""Analyze agency-submitted media type variety within standardized media categories.
    Required to create a code book for agency-submitted media types Ad Spend dataset.
"""

import pandas as pd

ad_spend_csv_path = 'data/Agency-Ad-Spends/2022-2025_City_Ad_Spend.csv'

ad_spends = pd.read_csv(ad_spend_csv_path)

agency_media_variety = (
    ad_spends.groupby('Media Type (Standardized)', dropna=False)[
        'Media Type (Agency submission)'
    ]
    .value_counts(dropna=False)
    .reset_index(name='Number of Ads')
)

agency_media_variety.to_excel("codebook_media_types.xlsx", index=False)

