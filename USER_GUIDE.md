# TraceWatt — User Guide

Welcome to **TraceWatt**, an electricity loss analytics and field-inspection intelligence platform built for utility teams, energy auditors, supervisors, and field inspectors.

This guide walks you through everything you can see and do on the website—no technical background required.

---

## 1. Welcome & Quick Overview

**What TraceWatt is for:**
Distribution utilities lose significant energy and revenue through technical losses, billing gaps, unpaid bills, and unauthorized usage. TraceWatt brings feeder energy accounting, geographic inspection history, and explainable predictions together in one place so teams can:
- Track **AT&C (Aggregate Technical & Commercial) loss**, **Billing Efficiency**, and **Collection Efficiency** across feeders and months.
- Spot high-loss feeders ranked by expected financial loss (₹).
- Drill down into geographic hotspots (**Circle → Division → Sub-division → Section**) to see where enforcement inspections find the most issues.
- Manage a **Section-grouped Inspection Queue** with a strict **Human Verification Gate**—ensuring no automatic penalties are ever issued without human approval.
- Run **explainable predictions** and review honest **Model Evaluation** metrics.

---

## 2. Navigating the Site

### Home Page Top Bar
At the top of the home page, you will find:
- **TraceWatt Logo** (top left) — returns you to the home page from anywhere.
- **How it works** — smoothly scrolls down to the 5-step investigation workflow.
- **Insights** — smoothly scrolls down to the *Why It Matters* comparison section.
- **Mission Console ↗** — opens the main **Mission Console** workspace.
- **Lineman Dashboard ↗** — opens the dedicated **Field Inspector Queue** view.

### Inside the Mission Console
- **Left Sidebar Navigation:** Switch between two groups of pages:
  - **Analytics:** *AT&C Overview*, *Feeder Audit & Ranking*, *Geo Hotspots*, and *Inspection Queue*.
  - **ML & Governance:** *ML Predictions*, *Model Evaluation*, and *Data Quality*.
- **Mobile Menu (`☰`):** On smaller screens, tap the menu button in the top-left corner to open or close the sidebar.
- **Role Switcher (`Role:` dropdown in top right):** Switch between **`inspector`** and **`supervisor`** to see how permissions work in the Inspection Queue.
- **Theme Toggle (`☀` / `◐` in top right):** Switch between **Dark** and **Light** appearance. Your choice is remembered automatically.
- **Skip to content:** A keyboard shortcut link at the top of the console lets keyboard users jump straight to the main workspace.

---

## 3. Section-by-Section Walkthrough

### A. Home Page
1. **Hero Section:** Introduces TraceWatt with **Explore TraceWatt ↓** (scrolls to the workflow) and **Open Mission Console ↗** (opens the main console), alongside a live-style summary card showing a sample priority alert.
2. **The Problem:** Explains why unusual electricity readings do not automatically mean theft—they can also come from meter faults, communication issues, seasonal shifts, or normal usage changes.
3. **The Idea:** Summarizes the 3-step approach: **01 Detect**, **02 Understand**, **03 Act**.
4. **How It Works:** Walks through the 5-step path: **Watch → Compare → Understand → Explain → Prioritize**.
5. **What You See:** Highlights the four core investigation lenses: *Why Was This Flagged?*, *Why Not Theft?*, *Estimated Impact*, and *Where Is the Problem?*.
6. **Why It Matters:** Compares the old manual workflow (*Before TraceWatt*) with the structured workflow (*With TraceWatt*).
7. **Live Simulation / Scenario Cards:** Four clickable cards that take you directly to the live console tools:
   - **AT&C Overview**
   - **Feeder Audit & Ranking**
   - **Geo Hotspots**
   - **SHAP ML Predictions**
8. **Ready to Investigate & Footer:** Final call-to-action buttons plus a footer link to **Model evaluation ↗**.

### B. AT&C Overview
- **Filters:** Filter the entire view by **Month** and **Circle**.
- **Summary Cards:** Displays **Active Feeders**, **Billing Efficiency (%)**, **Collection Efficiency (%)** (capped at 100%), and **AT&C Loss (%)** with total expected rupee loss.
- **Top Feeders Ranked Table:** Lists the highest-loss feeders sorted by expected rupee loss, showing their loss band badge (*Low*, *Moderate*, *High*, *Critical*).
- **Export Audit CSV:** Click **Export Audit CSV** in the top right to download the filtered feeder audit as a spreadsheet.

### C. Feeder Audit & Ranking
- **Filters:** Filter by **Month**, **Circle**, and **Loss Band**.
- **Monthly AT&C Chart:** Click any **Feeder ID** in the table to open an interactive line chart comparing **Input kWh**, **Billed kWh**, and **AT&C Loss %** over time. Click **Close** to hide the chart.
- **Download Audit CSV:** Downloads the current filtered table as a CSV file.

### D. Geo Hotspots
- **4-Level Drill-Down:** Starts at the **Circle** level with a bar chart of total assessment amounts and a summary table showing inspection counts, average assessment, top irregularity category, and category share.
- **Click to Drill Deeper:** Click any Circle name to view its **Divisions**, then click a Division to view **Sub-divisions**, and then **Sections**. Use the breadcrumb buttons at the top (e.g., *All Circles → Circle → Division*) to step back up at any time.

### E. Inspection Queue
- **Grouped by Section:** Cases are organized by **Section** so field teams can plan route-friendly visits. Consumer IDs are always **masked** to protect privacy.
- **Status Filter:** Filter cases by status: *All*, *Recommended*, *Supervisor Approved*, *Scheduled*, *Findings*, *Verified*, or *Dismissed*.
- **Human Verification Gate:** Every case follows a strict step-by-step workflow:
  - `Recommended` → `Supervisor Approved` → `Scheduled` → `Findings` → `Verified` or `Dismissed`
  - Only the **`supervisor`** role can approve, verify, or dismiss a case. When your role is set to **`inspector`**, supervisor-only buttons are disabled with a helpful tooltip explaining why.
- **Export Inspections CSV:** Download the inspection queue as a CSV file (with consumer IDs masked).

### F. Field Inspector Queue
- A clean, light-mode view built for field teams.
- Shows summary counters (*Recommended*, *High Priority*, *Scheduled*, *Findings / Verified*), **Active / Resolved / All** filter tabs, and an **Inspect →** button on each row.
- Clicking **Inspect →** opens a side drawer showing the full administrative location (*Circle → Division → Sub-division → Section*) and recommended action. If a case is **Scheduled**, an inspector can enter field notes and submit **Field Findings** for supervisor review.

### G. ML Predictions
- **1. Unseen Feeder Prediction:** Enter *Input Energy (kWh)*, *Month*, *Circle*, and *Division*, then click **Predict Feeder** to see predicted *Billed Energy*, *Billed Amount*, *Collected Amount*, derived *AT&C Loss %*, and the **Top-5 SHAP Drivers** explaining what influenced the prediction.
- **2. Irregularity & Assessment Prediction:** Enter *Circle*, *Division*, *Sub-division*, *Section*, and *Date*, then click **Predict Inspection** to view the most likely irregularity category (conditional on an inspection occurring), top category probabilities, **P10 / P50 / P90** assessment amount estimates (₹), and **Top-5 SHAP Drivers**.

### H. Model Evaluation
- Shows the real evaluation results from the 70/15/15 group-split models—including comparisons against simple baselines, per-class metrics, and **Low Support** flags for rare categories. If models haven't been trained yet, it honestly displays an **"in progress"** status instead of placeholder numbers.

### I. Data Quality
- Displays nulls, negative numbers, and duplicate records flagged during data ingestion—so nothing is silently hidden.

---

## 4. Key Features & Interactions

- **Interactive Charts:** Hover over any point on the Feeder Monthly chart or Geo Hotspot bar chart to see exact numbers in a tooltip.
- **One-Click CSV Downloads:** Export filtered feeder audits or masked inspection queues directly from the top of the Overview, Feeder Audit, and Inspection Queue pages.
- **Role-Based Action Guard:** Switching the **Role** dropdown in the top bar immediately updates which workflow buttons are enabled in the Inspection Queue.
- **Theme Switcher:** Toggle between Dark and Light mode anytime from the top-right button in the console.

---

## 5. Key Terms & Glossary

- **Input Energy (kWh):** Total electricity supplied into a feeder during a billing month.
- **Billed Energy (kWh):** Electricity metered and billed to consumers on that feeder.
- **Billing Efficiency (BE):** `Billed Energy ÷ Input Energy` (how much supplied energy is actually billed).
- **Collection Efficiency (CE):** `Collected Amount ÷ Billed Amount`, capped at **100%** (how much billed revenue is actually collected).
- **AT&C Loss (%):** Aggregate Technical & Commercial Loss, calculated as `(1 − (Billing Efficiency × Collection Efficiency)) × 100`.
- **Irregularity Categories:** Findings recorded during field inspections, such as **DT** (Direct Tapping), **DAE**, **UUE** (Unauthorized Use of Electricity), **FSMTR** (Faulty/Stopped Meter), and **NOIRR** (No Irregularity).
- **Assessment Quantiles (P10 / P50 / P90):** Conservative (10th percentile), median (50th percentile), and upper (90th percentile) estimates of the rupee assessment amount.
- **SHAP Drivers:** The top factors that pushed a prediction higher or lower, shown so every forecast is explainable.
- **Masked Consumer ID:** A privacy-protected identifier (for example, `108****493`) used everywhere in the app and exports so personal consumer details are never exposed.

---

## 6. Quick Tips & Accessibility

- **Mobile Friendly:** On phones and tablets, tables scroll horizontally inside their containers so nothing gets cut off, and the sidebar collapses into a slide-out drawer (`☰`).
- **Keyboard Navigation:** You can `Tab` through all links, filters, feeder IDs, hotspot drill-down names, and workflow buttons, and press `Enter` to activate them. Use **Skip to content** at the top of the console to jump past the sidebar.
- **Reduced Motion:** If your device or browser has *Reduce Motion* enabled, TraceWatt automatically disables animations and smooth-scrolling transitions.

---

## 7. Need Help / Contact

- TraceWatt does not currently include an in-app contact form or external social links.
- For operational questions, dataset updates, or hackathon support, please reach out to your **DISCOM / Odisha Energy Innovation Hackathon 2027** team coordinator or repository maintainer.
