# Real-World Case Study Validation & Limitations

This document validates the **Hybrid Cloud Cost and Placement Advisor** against two widely documented industry cloud-placement decisions and explains the practical limitations of rule-based advisors.

> **Note on scale:** The workload inputs below are *scaled representative profiles* (so numbers fit cleanly alongside our sample `pricing.json` rates), preserving each organisation's real traffic pattern, sensitivity, residency, lifetime, and storage-vs-compute ratio.

---

## Case Study 1: Netflix (Global Video Streaming)

- **Documented Real-World Decision:** **Public Cloud (AWS)** for control plane, recommendations, billing, and encoding — paired with Netflix's own **Open Connect CDN** appliances placed inside ISPs for bulk video delivery.
- **Scaled Input Profile Tested in Advisor:**
  - `avg_load_vcpu`: 250 | `peak_load_vcpu`: 900 (`Spiky`)
  - `storage_gb`: 50,000 | `monthly_egress_gb`: 80,000
  - `data_classification`: `Internal` | `regulatory_constraints`: `None`
  - `max_latency_ms`: 80 | `expected_lifetime_months`: 60 | `data_residency_required`: `No`
- **Advisor Output (Default Weights & `pricing.json`):**
  - **Recommended Model:** **Hybrid Cloud** (`84.9 / 100`)
  - **Runner-Up:** **Public Cloud** (`84.1 / 100` — only **0.8 points** behind!)
  - **Other Scores:** Private Cloud `78.3`, Community Cloud `69.9`
  - **Lowest-Cost Option:** **Public Cloud (3-Yr Reserved)** at **\$23,339.92/month** (vs. Hybrid `\$29,329.75/mo`, Private `\$29,725.00/mo`, Public On-Demand `\$33,879.30/mo`).
  - **Private vs. Public On-Demand Break-Even:** `22.3%` utilisation.
- **Why Actual Decision Differed Slightly from Advisor Top Score:**
  1. **Historical outage & engineering agility:** After a major 2008 data-centre database corruption outage, Netflix made a strategic choice to exit on-premise data centres entirely so engineers could focus on streaming innovation rather than rack operations.
  2. **Enterprise volume discounts & custom CDN:** At hyperscale, Netflix negotiates steep multi-year AWS discounts far deeper than our default 50% 3-year rate, and its **Open Connect CDN** handles video egress independently — eliminating the public egress penalty that slightly favored Hybrid in our model.
  3. **Close margin validates the tool:** Public Cloud scored just **0.8 points** below Hybrid while ranking **#1 on cost**, demonstrating that a slight shift toward the `cost` or `scalability` weight immediately flips the advisor to Public Cloud!

---

## Case Study 2: Dropbox ("Magic Pocket" Storage Migration)

- **Documented Real-World Decision:** **Hybrid / Private-Led Infrastructure** — Dropbox moved the vast majority of its persistent block storage off AWS S3 into custom-built on-premise data centres ("Magic Pocket") while continuing to use Public Cloud (AWS) selectively for regional edge presence, bursts, and new products.
- **Scaled Input Profile Tested in Advisor:**
  - `avg_load_vcpu`: 300 | `peak_load_vcpu`: 420 (`Steady`)
  - `storage_gb`: 200,000 | `monthly_egress_gb`: 40,000
  - `data_classification`: `Confidential` | `regulatory_constraints`: `GDPR;SOC2`
  - `max_latency_ms`: 30 | `expected_lifetime_months`: 60 | `data_residency_required`: `Yes`
- **Advisor Output (Default Weights & `pricing.json`):**
  - **Recommended Model:** **Private Cloud** (`94.0 / 100`)
  - **Runner-Up:** **Hybrid Cloud** (`84.5 / 100`)
  - **Other Scores:** Community Cloud `78.5`, Public Cloud `60.9`
  - **Lowest-Cost Option:** **Private Cloud** at **\$22,675.00/month** (vs. Hybrid `\$26,665.00/mo`, Public 3-Yr Reserved `\$37,417.80/mo`, Public On-Demand `\$50,065.05/mo`).
  - **Private vs. Public On-Demand Break-Even:** `10.0%` utilisation (Private is dramatically cheaper across almost all utilisation levels for storage-heavy steady workloads!).
- **Why Actual Decision Partially Differed (Private vs. Hybrid):**
  1. **Matches economics strongly:** Our advisor correctly captured Dropbox's core economic driver — at steady, storage-heavy, long-lifetime scale, owning dedicated capacity is dramatically cheaper than renting Public Cloud storage + compute.
  2. **Multi-workload reality:** Real organisations rarely deploy *everything* on one model. Dropbox kept AWS for smaller regions, experimental features, and traffic bursts, effectively creating a **Private-heavy Hybrid Cloud** rather than 100% Private.

---

## Limitations of Rule-Based Cloud Placement Advisors

1. **Static Pricing Assumptions:** Costs rely on simplified average rates in `config/pricing.json`. Real provider bills include tiered volume discounts, Spot/Preemptible instances, region-specific pricing, software licensing (Oracle/Windows/SQL Server), and cross-AZ traffic fees.
2. **Coarse-Grained Workloads:** Each CSV row describes one monolithic workload. In practice, modern microservices split into databases, stateless APIs, static CDNs, and batch AI jobs that may each belong on a different cloud model.
3. **Subjective Scoring Weights:** Changing weights (for example, `cost` from 20% to 45%) can change the winning model whenever two options are close (as seen in Case Study 1 and `WL-004`).
4. **Simplified Compliance Rules:** Real legal compliance (GDPR, HIPAA, PCI-DSS, SOX) depends on encryption, BAAs, audit processes, and provider certifications — not just deployment model names. Major public clouds *can* legally host HIPAA/PCI workloads when properly architected.
5. **Hidden Transition & People Costs:** Rule-based models do not quantify migration downtime, refactoring effort, recruiting specialised cloud/on-prem engineers, vendor lock-in exit costs, or sustainability/carbon goals.
6. **Linear Break-Even Model:** Our sensitivity sweep holds Private capacity fixed at peak + buffer and treats Public load linearly; real auto-scaling incurs lag, warm-standby overhead, and step-function hardware purchasing.
