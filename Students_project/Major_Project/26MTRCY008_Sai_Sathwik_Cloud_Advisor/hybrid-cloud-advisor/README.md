# Hybrid Cloud Cost and Placement Advisor

A beginner-friendly **Python + Streamlit** web application built for a Distributed Computing assignment. It helps organisations decide where to deploy their workloads by comparing four cloud deployment models:

1. **Public Cloud** (On-Demand, 1-Year Reserved, 3-Year Reserved)
2. **Private Cloud** (CAPEX amortisation + OPEX)
3. **Hybrid Cloud** (Private base capacity + Public cloud bursting)
4. **Community Cloud** (Shared consortium cost across partner organisations)

---

## Features

- **Six Sample Workloads** covering all four cloud models (`data/sample_workloads.csv`).
- **Editable Pricing Configuration** (`config/pricing.json`) — zero hard-coded prices in Python code.
- **Weighted Rule-Based Scoring Engine** across 6 criteria (Security, Cost, Scalability, Control, Compliance, Latency) with weights totaling **100%**.
- **Mandatory Compliance & Security Eligibility Gates** (e.g., blocks unisolated Restricted regulated data on Public Cloud or solo Restricted data on Community Cloud).
- **Top 3 Recommendation Factors** with plain-English explanations and written justification.
- **Interactive Streamlit Dashboard** with 6 sections:
  1. Dashboard
  2. Workload Input (Manual Form + CSV Upload)
  3. Cloud Analysis
  4. Cost Comparison
  5. Sensitivity Analysis (Utilisation, Burst Share & Community Size sliders + Break-Even chart)
  6. Reports (Downloadable **Markdown `.md`** and **PDF `.pdf`** reports)
- **Sensitivity controls** that recalculate hybrid burst costs as burst share changes.
- **Automated Test Suite** covering data loading, scoring, costs, charts, reports, and UI rendering.
- **Real-World Case Study Validation** (Netflix & Dropbox) + rule-based limitations (`docs/case_studies.md`).
- **Sample reports and running-app screenshots** in [`reports/`](reports/README.md).

## Application Screenshots

These screenshots show the running app's dashboard, sensitivity controls, and report export page:

![Dashboard](reports/screenshots/dashboard.png)

![Sensitivity Analysis](reports/screenshots/sensitivity-analysis.png)

![Reports](reports/screenshots/reports.png)

---

## Project Structure

```text
hybrid-cloud-advisor/
├── app.py                   # Main 6-section Streamlit dashboard
├── requirements.txt         # Python dependencies
├── README.md                # Setup, usage, and documentation
├── config/
│   └── pricing.json         # Editable pricing assumptions & default weights
├── data/
│   └── sample_workloads.csv # 6 sample workloads covering all 4 cloud models
├── docs/
│   └── case_studies.md      # Netflix & Dropbox validation + limitations
├── src/
│   ├── __init__.py
│   ├── data_loader.py       # Module 1: CSV & JSON loader/validator
│   ├── scoring_engine.py    # Module 2: weighted scoring & eligibility checks
│   ├── cost_calculator.py   # Module 3: cost formulas & break-even sweep
│   ├── charts.py            # Module 5: interactive Plotly visualisations
│   └── report_generator.py  # Module 6: Markdown & PDF report exporter
├── tests/
│   ├── __init__.py
│   └── test_advisor.py      # Module 7: unit & UI integration tests
└── reports/                 # Saved output reports folder
```

---

## Installation

1. Ensure **Python 3.10+** is installed.
2. Open a terminal inside the project folder:
   ```powershell
   cd hybrid-cloud-advisor
   ```
3. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
   *(Required packages: `streamlit`, `pandas`, `plotly`, `matplotlib`, `fpdf2`.)*

---

## How to Run the Application

```powershell
streamlit run app.py
```

Open the local URL printed in the terminal (usually `http://localhost:8501`).

---

## How to Edit Pricing & Scoring Weights

- Edit `config/pricing.json` in any text editor to change hourly rates, reservation discounts, server CAPEX, amortisation months, hybrid interconnect fees, community member count, or default scoring weights.
- Click **"Reload pricing.json"** in the app sidebar to apply changes immediately — or adjust the **Scoring Weights** directly inside the sidebar (they must add up to `100%`).

---

## How to Run Automated Tests

Run individual module self-tests:
```powershell
python -m src.data_loader
python -m src.scoring_engine
python -m src.cost_calculator
python -m src.report_generator
```

Run the full automated test suite:
```powershell
python -m unittest discover -s tests -v
```

---

## CSV Upload Format

Custom CSV uploads must include these columns:

`workload_id`, `workload_name`, `organization_type`, `avg_load_vcpu`, `peak_load_vcpu`, `storage_gb`, `monthly_egress_gb`, `data_classification`, `regulatory_constraints`, `traffic_pattern`, `monthly_budget_usd`, `max_latency_ms`, `expected_lifetime_months`, `data_residency_required`, `shared_community_need` (optional: `notes`).

Allowed categories:
- `data_classification`: `Public`, `Internal`, `Confidential`, `Restricted`
- `traffic_pattern`: `Steady`, `Variable`, `Bursty`, `Spiky`, `Seasonal`
- `data_residency_required` / `shared_community_need`: `Yes`, `No`

You can download a ready-made template from the **Workload Input → CSV Upload** tab.

---

## Real-World Case Studies & Limitations

See [docs/case_studies.md](docs/case_studies.md) for a full comparison against **Netflix (AWS + Open Connect)** and **Dropbox (Magic Pocket)** and a discussion of key limitations of rule-based cloud advisors.
