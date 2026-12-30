# Fleet DPF Performance Analytics

## Project Overview

This project analyzes changes in diesel particulate filter (DPF)
soot accumulation and regeneration behavior using synthetic
fleet telemetry.

The analysis compares three commercial vehicles across two
28-day periods, accounting for differences in driving distance
and engine operating hours.

The workflow covers data generation, preprocessing, data quality
validation, SQL analysis, event detection, sensitivity analysis,
and interactive reporting in Tableau.

Synthetic data is used to demonstrate the analytical methodology
without exposing confidential fleet data.

## Key Findings

### Soot Accumulation

| Metric                      |  Before |   After |  Change |
| --------------------------- | ------: | ------: | ------: |
| Soot accumulation (pp/mile) | 0.09778 | 0.08759 | -10.42% |
| Soot accumulation (pp/hour) |   2.970 |   2.565 | -13.65% |
| Valid accumulation events   |      81 |      73 |  -9.88% |

All three vehicles showed lower normalized soot accumulation
rates in the after period.

![Soot Accumulation Rate](docs/images/accumulation_rate_per_mile.png)

### Regeneration

- Four active regeneration events were observed, with two
  events in each period.
- Passive regeneration candidates decreased from 47 to 42
  using the 5 pp threshold.
- Regeneration results were mixed and were therefore treated
  as supporting indicators rather than primary performance KPIs.

### Sensitivity Analysis

Fleet-level soot accumulation rates decreased across all five
tested scenarios. However, including abnormal transitions
substantially increased the estimated reduction.

This highlights the importance of data quality validation
when interpreting before-and-after performance metrics.

![Sensitivity Analysis](docs/images/accumulation_sensitivity.png)

These findings are based on synthetic data and demonstrate
the analytical methodology rather than actual device effectiveness.

## Business Objective

Comparing DPF soot levels before and after an intervention can be
misleading when vehicles travel different distances or operate
under different conditions.

The main objective of this project is to develop a consistent
framework for evaluating DPF performance while accounting for
differences in vehicle utilization and data quality.

The analysis focuses on four key questions:

- How do soot accumulation rates change per mile and per engine hour?
- How does regeneration frequency change between the two periods?
- Are the observed trends consistent across individual vehicles?
- How sensitive are the results to different analytical assumptions
  and data quality issues?

## Dataset

The dataset consists of 48,608 synthetic telemetry records from
three commercial vehicles with different operating profiles:
urban delivery, regional haul, and long haul.

Each vehicle has two 28-day analysis periods.

The synthetic data was generated using predefined vehicle-specific
operating profiles and soot accumulation patterns. Differences
between the before and after periods were introduced through the
simulation settings.

The purpose of this dataset is to demonstrate how the analytical
workflow measures performance changes and handles data quality
issues. No confidential fleet data is included in this repository.

### Telemetry Signals

| Signal              | Description                              |
| ------------------- | ---------------------------------------- |
| Soot Load           | DPF soot load (%)                        |
| Active Regeneration | Regeneration status (0 or 1)             |
| Odometer            | Cumulative distance traveled             |
| Raw Odometer        | Reference signal for distance validation |
| Engine Hours        | Cumulative engine operating time         |

To reflect common challenges in vehicle telemetry, the synthetic
dataset includes irregular sampling intervals, missing observations,
duplicate records, and abnormal soot transitions.

After preprocessing, 47,193 records were retained for analysis.
All 68 data quality checks passed.

## Analytical Workflow

The project follows a structured workflow from raw telemetry
generation to final dashboard reporting.

```mermaid
flowchart TD
    A[Synthetic Telemetry Generation] --> B[Data Preprocessing]
    B --> C[Data Quality Validation]
    C --> D[SQL Exploratory Analysis]
    C --> E[Soot Accumulation Analysis]
    C --> F[Active Regeneration Analysis]
    E --> G[Passive Regeneration Analysis]
    F --> G
    E --> H[Integrated KPI Summary]
    F --> H
    G --> H
    H --> I[Tableau Dashboard]
```

Python is used for data processing, validation, event detection,
and KPI calculations. DuckDB SQL supports exploratory analysis
and vehicle-level reporting, while Tableau is used to communicate
the final results.

## Methodology

### Soot Accumulation Analysis

I identified sustained increases in soot load while excluding
abnormal transitions and extended observation gaps.

Each accumulation event was aligned with nearby odometer and
engine hour readings. Soot accumulation rates were then calculated
using total net soot increase divided by total valid event exposure.

### Active Regeneration Analysis

Active regeneration events were identified from changes in
regeneration status. Event frequency was normalized by total
distance traveled and engine operating hours.

Events with uncertain boundaries were excluded from duration
and soot reduction calculations.

### Passive Regeneration Analysis

Passive regeneration candidates were identified using soot reductions
of at least 5 percentage points.

Abnormal transitions, active regeneration overlaps, and uncertain
regeneration periods were excluded. Adjacent qualifying transitions
were consolidated to avoid double counting.

### Sensitivity Analysis

The analysis was repeated using different accumulation thresholds,
timestamp alignment tolerances, and anomaly exclusion rules to
evaluate whether the overall results remained consistent.

## Tableau Dashboard

I built an interactive Tableau dashboard to bring the main
analysis results together in one view.

The dashboard includes:

- Fleet-level soot accumulation KPIs
- Before-and-after comparisons across vehicles
- Sensitivity analysis under different analytical conditions
- Active regeneration frequency
- Passive regeneration candidates

Users can select a vehicle, switch between distance-based
and engine-hour-based normalization, and adjust the passive
regeneration threshold.

The vehicle comparison and sensitivity analysis provide
fleet-wide context alongside the selected vehicle's results.

[View Interactive Tableau Dashboard](https://public.tableau.com/app/profile/haneul.jang/viz/DPFSootAccumulationRegenerationAnalysisSyntheticData/DPFSootPerformanceAnalysis_1)

![DPF Soot Performance Dashboard](docs/images/tableau_dashboard.png)

## Limitations

- The dataset is synthetic, so the results demonstrate the analytical methodology rather than actual vehicle performance.
- The analysis covers only three vehicles and two 28-day periods, limiting the generalizability of the findings.
- Differences in driving conditions, engine load, and operating patterns may still affect the results after normalization.
- Active regeneration events were limited, making it difficult to draw reliable conclusions about changes in regeneration frequency.
- Passive regeneration candidates were identified from soot load reductions rather than directly confirmed through sensor measurements.
- The before-and-after comparison does not establish a causal relationship.

## Technology Stack

| Category              | Tools               | Purpose                                           |
| --------------------- | ------------------- | ------------------------------------------------- |
| Programming           | Python              | Data generation and analytical processing         |
| Data Processing       | Pandas, NumPy       | Data cleaning, validation, and metric calculation |
| SQL Analytics         | DuckDB, SQL         | Exploratory analysis and KPI reporting            |
| Data Visualization    | Matplotlib, Seaborn | Analytical charts and sensitivity analysis        |
| Business Intelligence | Tableau             | Interactive performance dashboard                 |
| Analysis Environment  | Jupyter Notebook    | Exploratory analysis and result validation        |
| Version Control       | Git, GitHub         | Source code and project documentation             |

## Repository Structure

```text
fleet-dpf-performance-analytics/
│
├── config/                     # Configuration and analysis settings
├── data/
│   └── synthetic/              # Synthetic telemetry data and mappings
│
├── src/
│   ├── generate_synthetic_data.py
│   ├── inject_data_quality_issues.py
│   ├── export_synthetic_data.py
│   ├── preprocess.py
│   ├── validate.py
│   └── analyze.py
│
├── sql/
│   ├── exploratory_analysis.sql
│   └── kpi_calculation.sql
│
├── notebooks/
│   ├── accumulation_rate_analysis.ipynb
│   ├── active_regeneration_analysis.ipynb
│   ├── passive_regeneration_analysis.ipynb
│   └── final_summary_analysis.ipynb
│
├── docs/
│   └── images/                  # Figures and dashboard preview
│
├── .gitignore
├── requirements.txt
└── README.md
```

## How to Reproduce

### Environment Setup

Clone the repository and create a virtual environment.

```bash
git clone https://github.com/skyyyyyy0/fleet-dpf-performance-analytics.git
cd fleet-dpf-performance-analytics

python -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
```

### Data Preparation and SQL Analysis

Run the following commands from the project root.

```bash
python -m src.export_synthetic_data
python -m src.preprocess
python -m src.validate
python -m src.analyze
```

The synthetic dataset is generated using a fixed random seed
to support reproducibility. No external API credentials or
private fleet data are required.

### Jupyter Notebook Analysis

Open and run the notebooks in the following order:

- `notebooks/accumulation_rate_analysis.ipynb`
- `notebooks/active_regeneration_analysis.ipynb`
- `notebooks/passive_regeneration_analysis.ipynb`
- `notebooks/final_summary_analysis.ipynb`

### Analysis Outputs

The analysis generates summary tables and figures in the
`outputs/` directory.

The final datasets used for Tableau are saved in:

```text
outputs/tables/final_summary/
├── integrated_kpi_summary.csv
├── integrated_kpi_comparison.csv
└── sensitivity_summary.csv
```

The workflow was tested in a clean Python 3.12.7 environment.
All 68 data quality checks passed, and the three final summary
datasets matched the original analysis results within numerical
tolerance.
