"""Compute and check filtered rates. Run from any working directory."""
import math
import sys
import pandas as pd
from clean import ROOT, clean


def summarize(df, keys):
    g = df.groupby(keys, dropna=False).Exited.agg(Customers='size', Departures='sum')
    g['Retained'] = g.Customers - g.Departures
    g['Rate'] = g.Departures / g.Customers
    g['Contribution'] = g.Departures / g.Departures.sum()
    g['Small'] = g.Customers < 30
    return g


def run(sample=False):
    out = ROOT / ('reports/sample' if sample else 'reports')
    df = clean(ROOT / ('data/sample/customers.csv' if sample else 'data/raw/churn.csv'), out)
    if not sample:
        path = ROOT/'data/processed'
        path.mkdir(parents=True, exist_ok=True)
        df.to_csv(path/'customers.csv', index=False)
    checks = []

    def check(label, expected, actual):
        checks.append((label, expected, actual, math.isclose(expected, actual, abs_tol=1e-10)))

    check('Unique keys', len(df), df.CustomerKey.nunique())
    groups = {}
    for keys in [['Activity'], ['Geography'], ['NumOfProducts'], ['NumOfProducts','Activity'],
                 ['Geography','Activity'], ['Tenure','Activity'], ['Geography','Tenure','Activity']]:
        key = '_'.join(keys)
        g = groups[key] = summarize(df, keys)
        g.to_csv(out/(key+'.csv'))
        check(key+' count', len(df), g.Customers.sum())
        check(key+' exits', df.Exited.sum(), g.Departures.sum())
        if df.Exited.sum():
            check(key+' contribution', 1, g.Contribution.sum())
        if len(keys) > 1:
            rates = g.Rate.unstack('Activity').reindex(columns=['Inactive','Active'])
            rates['Gap_pp'] = 100*(rates.Inactive-rates.Active)
            rates.to_csv(out/(key+'_gap.csv'))
    activity = groups['Activity']
    gap = (activity.loc['Inactive','Rate']-activity.loc['Active','Rate'])*100
    total = summarize(df.assign(Group='Total'), ['Group'])
    total['Gap_pp'] = gap
    total.to_csv(out/'overview.csv')
    if sample:
        expected = pd.read_csv(ROOT/'data/sample/expected.csv', index_col=0)
        actual = pd.concat([activity,total])
        for group in expected.index:
            for col in expected:
                check(group+' '+col, expected.loc[group,col], actual.loc[group,col])
        check('Gap pp',20,gap)
    else:
        for region, n, exits in [('France',5014,810),('Germany',2509,814),('Spain',2477,413)]:
            row = groups['Geography'].loc[region]
            check(region+' exits',exits,row.Departures)
            check(region+' reconciliation',n,row.Departures+row.Retained)
        check('Extract rate',.2037,df.Exited.mean())
        check('Pilot exits',924,groups['NumOfProducts_Activity'].loc[(1,'Inactive'),'Departures'])
        check('Small active group',True,groups['NumOfProducts_Activity'].loc[(4,'Active'),'Small'])
    result = pd.DataFrame(checks, columns=['Check','Expected','Actual','Passed'])
    result.to_csv(out/'checks.csv',index=False)
    if not result.Passed.all():
        raise ValueError(result[~result.Passed])
    print(out.name,len(result),'checks passed')


if __name__ == '__main__':
    run('--sample' in sys.argv)
