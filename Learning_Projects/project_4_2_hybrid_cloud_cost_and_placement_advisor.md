# Project 4.2: Hybrid Cloud Cost and Placement Advisor

> **Module 4 — Cloud Service and Deployment Models**

**Level:** Beginner | **Time:** 8 hours | **Stack:** Python with Streamlit (or a CLI), `pandas`

**Problem Statement**
An organisation must decide where to run each of its workloads: a **public**, **private**, **hybrid** or **community** cloud. Build an advisor that takes workload profiles (data sensitivity, compliance, traffic pattern, budget, latency needs) and recommends a deployment model with a cost comparison and a written justification.

**Features**
- A workload input form, or a CSV upload: name, average and peak load, data classification, regulatory constraints, and expected lifetime.
- A rule-based scoring engine for each deployment model (security, cost, scalability, control, compliance).
- A cost model: private cloud (CAPEX amortised plus OPEX) against public cloud (on-demand vs. reserved pricing), with a break-even chart.
- Hybrid recommendation: keep the base load private and burst the peak to public.
- A community cloud option for workloads shared between organisations, such as hospitals or universities.
- An exportable report (PDF or Markdown) with the recommendation and its reasons.

**Requirements**
- At least 6 sample workloads covering every deployment model.
- Pricing assumptions stored in a configuration file that can be edited (not hard-coded).
- Each recommendation lists the 3 factors that weighed most.
- A sensitivity view: how the recommendation changes when the utilisation level changes.

**Steps**
1. List the decision criteria and their weights, taken from the Module 4 theory.
2. Define the workload schema and write the sample data.
3. Implement the scoring engine.
4. Implement the cost and break-even calculations.
5. Build the user interface (Streamlit or CLI) with charts.
6. Add report export.
7. Validate the advisor against 2 real-world case studies and discuss where it disagrees with what those organisations chose.

**Deliverables:** Source code, the sample workloads, the generated reports, and a reflection on the limits of rule-based advice.

**Concepts:** [06 Public](../module_4/theory/06_public_cloud.md), [07 Private](../module_4/theory/07_private_cloud.md), [08 Hybrid & Community](../module_4/theory/08_hybrid_and_community_cloud.md)
