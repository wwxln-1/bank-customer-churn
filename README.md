# Banking Customer Churn Analysis

**Which customers should the bank invite to a guided introduction?** Inactive customers with one product accounted for 924 of 2,037 departures (45.36%). The proposed pilot targets current customers in this segment. [Read the one-page pilot proposal in Uzbek](reports/summary.md).

| Customers | Departures | Retained | Churn | Inactive minus active |
|---:|---:|---:|---:|---:|
| 10,000 | 2,037 | 7,963 | 20.37% | 12.58 pp |

## Explore the report

Open [churn.pbix](dashboard/churn.pbix) in Power BI Desktop for the preloaded dashboard. Choose Germany to reproduce 814 departures out of 2,509 and a 17.36 pp activity gap. Ctrl-click **Clear all slicers** in edit mode to return to all customers. To edit the source, open [the Power BI project](dashboard/Banking/churn.pbip) from a local copy of the entire repository and select **Refresh now** on first open. The embedded Power Query snapshot contains no original identifiers. To explore without Power BI, open [the executed notebook](notebooks/churn.ipynb) or download [the HTML analysis](reports/churn.html).

![Overview of regional departures](screenshots/overview.jpg)

Germany has the highest rate at 32.44%, with only four more departures than France. Compare [regional counts](reports/Geography.csv) and check that departures plus retained customers equal the selected population.

![Product and activity comparison](screenshots/activity.jpg)

Inactivity is associated with higher churn across all three regions and every tenure year. Check [regional gaps](reports/Geography_Activity_gap.csv) and [tenure gaps](reports/Tenure_Activity_gap.csv). The matrix flags groups below 30 as **Kichik guruh**.

![30-day pilot proposal](screenshots/retention.jpg)

All 60 four-product customers left. For a volume comparison, filter [the segment table](reports/NumOfProducts_Activity.csv) to one product and inactive status. The 924 departures there leave 1,597 potential candidates to recheck before recruitment.

## Reproduce on Windows

Tested with Python 3.12.16 and Power BI Desktop 2.148.1477.0. Versions are pinned in [requirements.txt](requirements.txt). Run from the repository root in PowerShell with Python 3.12 installed.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src/analyze.py --sample
```

The independent [fixture](data/sample/expected.csv) produces 14 departures among 100 customers. The two groups have rates of 10% and 30%. Their difference is 20 percentage points. Results stay in [reports/sample](reports/sample).

For the full run, extract the [Kaggle file](data/source.md) to `data/raw/churn.csv`. The checks target that exact snapshot. The Power BI generator rewrites project definitions, so save any manual edits separately first.

```powershell
.\.venv\Scripts\python.exe src/analyze.py
.\.venv\Scripts\python.exe src/powerbi.py
$env:Path = "$(Resolve-Path .venv/Scripts);$env:Path"
.\.venv\Scripts\python.exe -m nbconvert --execute --to notebook --inplace notebooks/churn.ipynb
.\.venv\Scripts\python.exe -m nbconvert --to html --no-input --output-dir reports notebooks/churn.ipynb
```

## Definitions and limits

- The [cleaner](src/clean.py) excludes unknown outcomes and quarantines conflicting IDs. See the [quality log](reports/quality.csv) and [31 checks](reports/checks.csv).
- Churn divides departures by unique customers within each filter. Contribution divides segment departures by all selected departures. The activity gap compares both statuses while retaining region, product and tenure filters. [DAX query](dashboard/measures.dax).
- There is no exit date or observation period. These rates describe the extract. They cannot establish causality or monthly churn.
- The proposed 30-day experiment requires new event data and consent. No individual decisions are automated.

