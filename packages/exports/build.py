from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, cast

import duckdb
from openpyxl import Workbook, load_workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.chart.axis import TextAxis
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils.cell import get_column_letter
from openpyxl.worksheet.properties import PageSetupProperties
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.worksheet.worksheet import Worksheet

from packages.metrics.registry import read_metrics

AGGREGATES = """
COUNT(*) AS orders,
SUM(delivered_gmv) AS delivered_gmv,
COUNT(*) FILTER (WHERE delivered_order) AS delivered_orders,
COUNT(*) FILTER (WHERE delivered_order AND NOT is_late) AS on_time_orders,
COUNT(*) FILTER (WHERE delivered_order AND is_late IS NOT NULL) AS timed_orders,
SUM(review_score) FILTER (WHERE review_observed) AS review_sum,
COUNT(review_score) FILTER (WHERE review_observed) AS reviews,
SUM(freight_value) FILTER (WHERE delivered_order) AS delivered_freight,
COUNT(*) FILTER (WHERE eligible_order) AS eligible_orders,
COUNT(*) FILTER (WHERE eligible_order AND order_status='canceled') AS canceled_orders
"""


def build(root: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    output = root / "exports"
    output.mkdir(exist_ok=True)
    powerbi = root / "powerbi"
    powerbi.mkdir(exist_ok=True)
    book = Workbook()
    summary = cast(Worksheet, book.active)
    summary.title = "Summary"
    tables: dict[str, list[tuple[Any, ...]]] = {}
    with duckdb.connect(str(root / "data/warehouse.duckdb"), read_only=True) as con:
        for name, dimension in [("Monthly", "strftime(purchase_date, '%Y-%m')"),
                                ("Categories", "category"), ("States", "customer_state")]:
            cursor = con.execute(f"SELECT {dimension} AS period, {AGGREGATES} FROM metric_orders GROUP BY 1 ORDER BY 1")
            headers = [item[0] for item in cursor.description]
            rows = cursor.fetchall()
            tables[name] = rows
            sheet = book.create_sheet(name)
            sheet.append(headers)
            for row in rows:
                sheet.append(row)
            table = Table(displayName=name + "Data", ref=f"A1:K{len(rows) + 1}")
            table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
            sheet.add_table(table)
            sheet.freeze_panes = "B2"
        long = book.create_sheet("Order data")
        cursor = con.execute("""SELECT purchase_date,customer_state,category,order_status,
        item_value,freight_value,payment_value,delivered_gmv,delivered_order,eligible_order,
        review_score,review_observed,is_late FROM metric_orders ORDER BY purchase_date,order_id""")
        long.append([item[0] for item in cursor.description])
        for row in cursor.fetchall():
            long.append(row)
        long.auto_filter.ref = long.dimensions
        long.freeze_panes = "D2"
        for row in long.iter_rows(min_row=2, min_col=1, max_col=1):
            row[0].number_format = "yyyy-mm-dd"
        for name in ["fact_orders", "fact_order_items", "fact_payments", "fact_reviews", "dim_customer",
                     "dim_seller", "dim_product", "dim_geo", "dim_date", "metric_orders"]:
            for extension, fmt in [("parquet", "PARQUET"), ("csv", "CSV, HEADER TRUE")]:
                dest = (powerbi / f"{name}.{extension}").as_posix().replace("'", "''")
                con.execute(f"COPY (SELECT * FROM {name}) TO '{dest}' (FORMAT {fmt})")
        totals = con.execute(f"SELECT {AGGREGATES} FROM metric_orders").fetchone()
    assert totals is not None
    end = len(tables["Monthly"]) + 1
    summaries = [
        ("Delivered GMV (BRL)", f"=SUM(Monthly!C2:C{end})", '"R$ "#,##0', totals[1]),
        ("Orders placed", f"=SUM(Monthly!B2:B{end})", "#,##0", totals[0]),
        ("Mature delivered orders", f"=SUM(Monthly!D2:D{end})", "#,##0", totals[2]),
        ("Average delivered order (BRL)", f'=IF(SUM(Monthly!D2:D{end})=0,"n.a.",SUM(Monthly!C2:C{end})/SUM(Monthly!D2:D{end}))', '"R$ "#,##0.00', totals[1] / totals[2]),
        ("On-time rate", f'=IF(SUM(Monthly!F2:F{end})=0,"n.a.",SUM(Monthly!E2:E{end})/SUM(Monthly!F2:F{end}))', "0.0%", totals[3] / totals[4]),
        ("Average review score", f'=IF(SUM(Monthly!H2:H{end})=0,"n.a.",SUM(Monthly!G2:G{end})/SUM(Monthly!H2:H{end}))', "0.00", totals[5] / totals[6]),
        ("Freight / delivered GMV", f'=IF(SUM(Monthly!C2:C{end})=0,"n.a.",SUM(Monthly!I2:I{end})/SUM(Monthly!C2:C{end}))', "0.0%", totals[7] / totals[1]),
        ("Mature cancellation rate", f'=IF(SUM(Monthly!J2:J{end})=0,"n.a.",SUM(Monthly!K2:K{end})/SUM(Monthly!J2:J{end}))', "0.0%", totals[9] / totals[8]),
    ]
    summary["A2"] = "Northstar | Executive review"
    summary["A3"] = f"{manifest['metadata']['backend']} | Snapshot {manifest['metadata']['as_of']} | BRL"
    summary["A5"], summary["B5"] = "Metric", "Observed result"
    expectations = {}
    for index, (label, formula, fmt, expected) in enumerate(summaries, 6):
        summary.cell(index, 1, label)
        summary.cell(index, 2, formula).number_format = fmt
        expectations[f"B{index}"] = float(expected)
    summary["A16"] = "Delivery metrics include only mature purchases. See Notes for the calendar."
    summary["A17"] = "GMV measures item value. It does not measure marketplace revenue or profit."
    summary["A18"] = "Edit the monthly source values to recalculate the summary. Raw order data remains available."
    summary.column_dimensions["A"].width = 36
    summary.column_dimensions["B"].width = 24
    for column in "CDEFGHIJKLM":
        summary.column_dimensions[column].width = 12
    chart = LineChart()
    chart.title = "Comparable monthly delivered GMV"
    chart.y_axis.title = "BRL"
    chart.x_axis.title = "Purchase month"
    comparison = next(t for t in manifest["questions"]["business"]["tables"] if t["title"] == "Monthly comparisons")
    comparable_months = {row["month"][:7] for row in comparison["rows"] if row.get("comparable", not row.get("censored"))}
    monthly_sheet = book["Monthly"]
    monthly_sheet["M1"], monthly_sheet["N1"] = "Comparable month", "Comparable GMV"
    plot_row = 2
    for source_row, row in enumerate(tables["Monthly"], 2):
        if str(row[0])[:7] in comparable_months:
            monthly_sheet.cell(plot_row, 13, f'=TEXT(DATE(LEFT(A{source_row},4),RIGHT(A{source_row},2),1),"mmm yy")')
            monthly_sheet.cell(plot_row, 14, f"=C{source_row}").number_format = '"R$ "#,##0'
            plot_row += 1
    chart.add_data(Reference(monthly_sheet, min_col=14, min_row=1, max_row=plot_row - 1), titles_from_data=True)
    chart.set_categories(Reference(monthly_sheet, min_col=13, min_row=2, max_row=plot_row - 1))
    chart.display_blanks = "gap"
    cast(TextAxis, chart.x_axis).tickLblSkip = 2
    chart.series[0].smooth = False
    chart.height, chart.width = 9, 19
    chart.legend = None
    chart.series[0].graphicalProperties.line.solidFill = "2457A6"
    summary.add_chart(chart, "D5")
    warning = PatternFill("solid", fgColor="FBE2D5")
    summary.conditional_formatting.add("B10", CellIsRule(operator="lessThan", formula=["0.9"], fill=warning))  # type: ignore[no-untyped-call]
    summary.conditional_formatting.add("B11", CellIsRule(operator="lessThan", formula=["4"], fill=warning))  # type: ignore[no-untyped-call]
    notes = book.create_sheet("Notes")
    notes.append(["Source", "Brazilian E-Commerce Public Dataset by Olist"])
    notes.append(["URL", "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce"])
    notes.append(["Backend", manifest["metadata"]["backend"]])
    notes.append(["As of", manifest["metadata"]["as_of"]])
    notes.append(["License", "CC BY-NC-SA 4.0 with Olist attribution; code Apache 2.0"])
    notes.append(["Delivery maturity (days)", manifest["metadata"]["censoring_days"]["delivery"]])
    notes.append(["Review maturity (days)", manifest["metadata"]["censoring_days"]["review"]])
    notes.append(["Definition", "Delivered GMV includes item value only on mature delivered orders."])
    notes.append(["Grain", "One accepted order in Order data; items, payments and reviews are aggregated before joining."])
    notes.append(["Censored tail", "Monthly delivered totals are partial when purchases have not reached the maturity window."])
    notes.append(["Comparison chart", "Source-sparse and outcome-immature months are excluded by the governed comparability rule; all monthly totals remain visible."])
    notes.append(["Guardrail cues", "Amber means on-time rate below 90% or average review below 4; these are review assumptions."])
    for sheet in book:
        sheet.sheet_view.showGridLines = False
        for row in sheet:
            for cell in row:
                cell.font = Font(name="Arial", size=10, color="1C1E22")
                cell.alignment = Alignment(vertical="center")
        if sheet.title != "Summary":
            for cell in sheet[1]:
                cell.font = Font(name="Arial", size=10, color="FFFFFF", bold=True)
                cell.fill = PatternFill("solid", fgColor="2457A6")
            for column_index, col in enumerate(sheet.columns, 1):
                values = [str(c.value or "") for c in list(col)[:35]]
                sheet.column_dimensions[get_column_letter(column_index)].width = min(34, max(16, max(map(len, values)) + 2))
        sheet.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
    summary["A2"].font = Font(name="Arial", size=16, color="1C1E22", bold=True)
    for cell in summary[5][:2]:
        cell.font = Font(name="Arial", size=10, bold=True)
        cell.border = Border(bottom=Side(style="thin", color="2457A6"))
    summary.sheet_properties.tabColor = "2457A6"
    summary.print_area = "A1:M21"
    notes.column_dimensions["A"].width = 30
    notes.column_dimensions["B"].width = 100
    for row in notes:
        row[1].alignment = Alignment(wrap_text=True, vertical="center")
        notes.row_dimensions[row[0].row].height = 30
    for sheet in [book["Monthly"], book["Categories"], book["States"]]:
        for row in sheet.iter_rows(min_row=2):
            for cell in row[1:]:
                cell.number_format = "#,##0.00" if cell.column in {3, 7, 9} else "#,##0"
    destination = output / "northstar-executive.xlsx"
    book.save(destination)
    verified = load_workbook(destination)
    if not all(verified["Summary"][cell].data_type == "f" for cell in expectations):
        raise AssertionError("The executive summary contains a pasted KPI")
    (output / "workbook_expected.json").write_text(json.dumps(expectations, indent=2) + "\n", encoding="utf-8")
    (powerbi / "theme.json").write_text(json.dumps({"name": "Northstar", "background": "#F7F4EE", "foreground": "#1C1E22",
        "tableAccent": "#2457A6", "dataColors": ["#2457A6", "#C8552B", "#1F8A5B", "#7B4FB5", "#B8267A", "#9A7300"]}, indent=2) + "\n", encoding="utf-8")
    dax = dax_measures()
    metrics = read_metrics(root)
    lines = ["# Power BI measures", "", "Import the governed metric_orders extract. Amounts are in BRL.", ""]
    for name, metric in metrics.items():
        if name in dax:
            lines += [f"## {name}", "", metric["description"], "", "```dax", f"{name} = {dax[name]}", "```", ""]
        else:
            lines += [f"## {name}", "", metric["description"], "", "Use the governed SQL definition for this non-additive metric:", "", "```sql", metric["sql"], "```", ""]
    (powerbi / "measures.md").write_text("\n".join(lines), encoding="utf-8")
    (powerbi / "model.md").write_text("""# Power BI model

Import the star schema CSV or Parquet extracts. Mark dim_date[date] as the date table.
Use one-to-many, single-direction relationships from dim_customer[customer_id],
dim_seller[seller_id], dim_product[product_id], and dim_date[date] to their matching
fact keys. Date joins fact_orders[purchase_date]; do not activate a second delivery-date
relationship without a USERELATIONSHIP measure. fact_orders[order_id] joins items,
payments and reviews. metric_orders is an alternate order-grain reporting table;
relate dimensions to it and do not join it to fact_orders.

Apply theme.json. Build overview, growth, logistics and customers pages from these
extracts, then save the native project in this folder from Power BI Desktop.
The native report project is not generated or claimed as verified by the pipeline.
""", encoding="utf-8")
    (output / "tableau").mkdir(exist_ok=True)
    shutil.copyfile(powerbi / "metric_orders.csv", output / "tableau/metric_orders.csv")
    return {"workbook": "exports/northstar-executive.xlsx", "summary_formulas": len(expectations),
            "powerbi_extracts": True, "powerbi_native_report": False, "tableau": "CSV"}


def dax_measures() -> dict[str, str]:
    mature = "metric_orders[delivered_order] = TRUE()"
    return {
        "delivered_gmv": "SUM(metric_orders[delivered_gmv])",
        "orders": "COUNTROWS(metric_orders)",
        "eligible_orders": "CALCULATE(COUNTROWS(metric_orders), metric_orders[delivery_observed] = TRUE())",
        "delivered_orders": f"CALCULATE(COUNTROWS(metric_orders), {mature})",
        "average_order_value": "DIVIDE([delivered_gmv], [delivered_orders])",
        "customers": "DISTINCTCOUNT(metric_orders[customer_unique_id])",
        "delivered_customers": f"CALCULATE(DISTINCTCOUNT(metric_orders[customer_unique_id]), {mature})",
        "orders_per_customer": "DIVIDE([delivered_orders], [delivered_customers])",
        "item_value": "SUM(metric_orders[item_value])",
        "freight_value": "SUM(metric_orders[freight_value])",
        "payment_value": "SUM(metric_orders[payment_value])",
        "freight_ratio": f"DIVIDE(CALCULATE(SUM(metric_orders[freight_value]), {mature}), [delivered_gmv])",
        "cancellation_rate": 'DIVIDE(CALCULATE(COUNTROWS(metric_orders), metric_orders[delivery_observed] = TRUE(), metric_orders[order_status] = "canceled"), [eligible_orders])',
        "late_rate": f"DIVIDE(CALCULATE(COUNTROWS(metric_orders), {mature}, metric_orders[is_late] = TRUE()), CALCULATE(COUNTROWS(metric_orders), {mature}, NOT ISBLANK(metric_orders[is_late])))",
        "on_time_rate": "1 - [late_rate]",
        "average_review_score": "CALCULATE(AVERAGE(metric_orders[review_score]), metric_orders[review_observed] = TRUE())",
        "review_count": "CALCULATE(COUNT(metric_orders[review_score]), metric_orders[review_observed] = TRUE())",
        "reviewed_orders": "CALCULATE(COUNT(metric_orders[review_score]), metric_orders[review_observed] = TRUE())",
        "low_review_rate": "DIVIDE(CALCULATE(COUNTROWS(metric_orders), metric_orders[review_observed] = TRUE(), metric_orders[review_score] <= 2, NOT ISBLANK(metric_orders[review_score])), [reviewed_orders])",
        "canceled_orders": 'CALCULATE(COUNTROWS(metric_orders), metric_orders[delivery_observed] = TRUE(), metric_orders[order_status] = "canceled")',
        "late_orders": f"CALCULATE(COUNTROWS(metric_orders), {mature}, metric_orders[is_late] = TRUE())",
        "review_coverage": "DIVIDE([reviewed_orders], CALCULATE(COUNTROWS(metric_orders), metric_orders[review_observed] = TRUE()))",
        "credit_card_share": 'DIVIDE(CALCULATE(COUNTROWS(metric_orders), metric_orders[payment_type] = "credit_card"), [orders])',
        "average_installments": "AVERAGE(metric_orders[installments])",
        "delivery_days": f"CALCULATE(AVERAGE(metric_orders[delivery_days]), {mature})",
        "average_delivery_days": f"CALCULATE(AVERAGE(metric_orders[delivery_days]), {mature})",
        "active_sellers": "DISTINCTCOUNT(metric_orders[seller_id])",
        "repeat_rate": "VAR CustomerOrders = SUMMARIZE(FILTER(metric_orders, metric_orders[repeat_observed]), metric_orders[customer_unique_id], \"Orders\", COUNTROWS(metric_orders)) RETURN DIVIDE(COUNTROWS(FILTER(CustomerOrders, [Orders] > 1)), COUNTROWS(CustomerOrders))",
    }
