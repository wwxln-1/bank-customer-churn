"""Validate before reducing the extract to a non-identifying analytic table."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def clean(path, out):
    df = pd.read_csv(path, dtype={'CustomerId': 'string'})
    required = set('CustomerId Exited IsActiveMember Geography Tenure NumOfProducts Balance Surname'.split())
    if required - set(df):
        raise ValueError(f'Missing columns: {sorted(required - set(df))}')
    df.CustomerId = df.CustomerId.str.strip().replace('', pd.NA)
    df.Geography = df.Geography.str.strip().replace('', pd.NA)
    for col in ['Tenure', 'NumOfProducts', 'Exited', 'Balance', 'IsActiveMember']:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    valid = df.Exited.isin([0, 1])
    conflict = df[valid].groupby('CustomerId').Exited.nunique()
    conflicts = conflict[conflict > 1].index
    # Quarantine contradictory records, including disagreements on grouping fields.
    fields = ['Geography', 'Tenure', 'NumOfProducts', 'IsActiveMember']
    ambiguous = df[valid].groupby('CustomerId')[fields].nunique(dropna=False).gt(1).any(axis=1)
    quarantine = conflicts.union(ambiguous[ambiguous].index)
    audit = dict(rows=len(df), missing_id=df.CustomerId.isna().sum(),
                 duplicate_rows=df.CustomerId.duplicated().sum(), conflicting_outcomes=len(conflicts),
                 quarantined_ids=len(quarantine), unknown_outcomes=(~valid).sum(),
                 zero_balance=df.Balance.eq(0).sum(), missing_balance=df.Balance.isna().sum())
    for name, good in {
        'IsActiveMember': df.IsActiveMember.isin([0, 1]),
        'Tenure': df.Tenure.ge(0) & df.Tenure.mod(1).eq(0),
        'NumOfProducts': df.NumOfProducts.ge(1) & df.NumOfProducts.mod(1).eq(0),
    }.items():
        audit['invalid_' + name] = (~good).sum()
        df[name] = df[name].where(good).astype('Int64')
    audit['missing_region'] = df.Geography.isna().sum()
    keep = valid & df.CustomerId.notna() & ~df.CustomerId.isin(quarantine)
    x = df[keep].drop_duplicates('CustomerId')[fields + ['Exited']].copy()
    x['Activity'] = x.pop('IsActiveMember').map({0: 'Inactive', 1: 'Active'}).fillna('Unknown')
    x.Geography = x.Geography.fillna('Unknown')
    x.Exited = x.Exited.astype(int)
    x = x.sort_values(list(x)).reset_index(drop=True)
    x.insert(0, 'CustomerKey', x.index + 1)
    audit['included'] = len(x)
    out.mkdir(parents=True, exist_ok=True)
    pd.Series(audit, name='Count').rename_axis('Check').to_csv(out/'quality.csv')
    return x


if __name__ == '__main__':
    result = clean(ROOT/'data/raw/churn.csv', ROOT/'reports')
    folder = ROOT/'data/processed'
    folder.mkdir(exist_ok=True)
    result.to_csv(folder/'customers.csv', index=False)
