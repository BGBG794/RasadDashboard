"""
Ingest RASAD Nigeria Management Report (Excel) into Neon Postgres.
Loads: Income Statement (P&L + volumes), Balance Sheet, Cash Flow, Fixed Assets.

Excel source: RASAD 2025 Management Report.xlsx
Sheets: 'Income Statement', 'BS & CF', 'Fixed Assets'
"""
import os
import sys
from datetime import date, timedelta
from decimal import Decimal
import psycopg2
import psycopg2.extras
import openpyxl
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))

DB_URL = os.environ['DATABASE_URL']
EXCEL_PATH = "/Users/baptistegaultier/Desktop/AETS-CFO/RASAD/RASAD 2025 Management Report.xlsx (1).xlsx"

COMPANY_NAME = 'RASAD Nigeria'


def get_conn():
    return psycopg2.connect(DB_URL)


def safe_num(val):
    """Convert cell value to Decimal or 0. Handles None, '-', and strings."""
    if val is None:
        return Decimal('0')
    if isinstance(val, str):
        val = val.strip().replace(',', '').replace('₦', '').replace('$', '')
        if val in ('', '-', 'NIL', '#NAME?', '#REF!', '#DIV/0!', '—', '–'):
            return Decimal('0')
    try:
        return Decimal(str(val))
    except Exception:
        return Decimal('0')


def cell(ws, row, col):
    """Read cell value, return safe numeric."""
    return safe_num(ws.cell(row, col).value)


# ============================================================
# 1. Setup company
# ============================================================
def setup_company(cur):
    """Get or create RASAD Nigeria company, return company_id."""
    cur.execute("SELECT id FROM companies WHERE name = %s", (COMPANY_NAME,))
    row = cur.fetchone()
    if row:
        return row[0]
    cur.execute(
        "INSERT INTO companies (name, currency, fx_currency) "
        "VALUES (%s, 'NGN', 'USD') RETURNING id",
        (COMPANY_NAME,)
    )
    return cur.fetchone()[0]


# ============================================================
# 2. Income Statement  (P&L + Volumes)
# ============================================================
def ingest_income_statement(cur, company_id, wb):
    """
    Sheet: 'Income Statement'
    Row 4 headers: c2=label, c3=FY'2024, c4=Jan, ..., c15=Dec, c16=Total
    FY2024 (c3) -> period_year=2024, period_month=0
    Monthly (c4-c15) -> period_year=2025, period_month=1-12
    """
    ws = wb['Income Statement']
    print("  Processing Income Statement...")

    # Build column -> (year, month) mapping
    # c3 = FY2024 annual, c4-c15 = Jan-Dec 2025
    col_periods = {3: (2024, 0)}
    for m in range(1, 13):
        col_periods[m + 3] = (2025, m)  # c4=Jan(1), c5=Feb(2), ..., c15=Dec(12)

    for col, (year, month) in col_periods.items():
        # -- Volumes --
        vol_cocoa = cell(ws, 6, col)
        vol_cashew = cell(ws, 7, col)
        rev_cocoa = cell(ws, 9, col)
        rev_cashew = cell(ws, 10, col)
        total_revenue = cell(ws, 12, col)
        cogs_cocoa = cell(ws, 15, col)
        cogs_cashew = cell(ws, 16, col)
        total_cogs = cell(ws, 18, col)
        gross_profit = cell(ws, 20, col)

        # -- SG&A (stored as negative in Excel) --
        transportation = cell(ws, 23, col)
        repair_maint = cell(ws, 24, col)
        staff_salaries = cell(ws, 25, col)
        office_supplies = cell(ws, 26, col)
        professional_fees = cell(ws, 27, col)
        insurance = cell(ws, 28, col)
        other_opex_line = cell(ws, 29, col)
        total_sga = cell(ws, 31, col)

        ebitda = cell(ws, 33, col)
        depreciation = cell(ws, 36, col)
        ebit = cell(ws, 38, col)
        other_income = cell(ws, 41, col)
        tax = cell(ws, 42, col)
        interest_expense = cell(ws, 43, col)
        net_income = cell(ws, 45, col)

        # --- Insert into rasad_monthly_volumes (cocoa) ---
        gp_cocoa = rev_cocoa + cogs_cocoa  # cogs is negative
        margin_cocoa = (gp_cocoa / rev_cocoa) if rev_cocoa != 0 else Decimal('0')
        price_per_kg_cocoa = (rev_cocoa / (vol_cocoa * 1000)) if vol_cocoa > 0 else Decimal('0')
        cogs_per_kg_cocoa = (abs(cogs_cocoa) / (vol_cocoa * 1000)) if vol_cocoa > 0 else Decimal('0')

        cur.execute("""
            INSERT INTO rasad_monthly_volumes
                (company_id, period_year, period_month, product,
                 volume_mt, revenue, cogs, gross_profit, margin_pct,
                 price_per_kg, cogs_per_kg)
            VALUES (%s, %s, %s, 'cocoa', %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (company_id, period_year, period_month, product)
            DO UPDATE SET
                volume_mt=EXCLUDED.volume_mt, revenue=EXCLUDED.revenue,
                cogs=EXCLUDED.cogs, gross_profit=EXCLUDED.gross_profit,
                margin_pct=EXCLUDED.margin_pct,
                price_per_kg=EXCLUDED.price_per_kg, cogs_per_kg=EXCLUDED.cogs_per_kg
        """, (company_id, year, month,
              vol_cocoa, rev_cocoa, cogs_cocoa, gp_cocoa, margin_cocoa,
              price_per_kg_cocoa, cogs_per_kg_cocoa))

        # --- Insert into rasad_monthly_volumes (cashew) ---
        gp_cashew = rev_cashew + cogs_cashew
        margin_cashew = (gp_cashew / rev_cashew) if rev_cashew != 0 else Decimal('0')
        price_per_kg_cashew = (rev_cashew / (vol_cashew * 1000)) if vol_cashew > 0 else Decimal('0')
        cogs_per_kg_cashew = (abs(cogs_cashew) / (vol_cashew * 1000)) if vol_cashew > 0 else Decimal('0')

        cur.execute("""
            INSERT INTO rasad_monthly_volumes
                (company_id, period_year, period_month, product,
                 volume_mt, revenue, cogs, gross_profit, margin_pct,
                 price_per_kg, cogs_per_kg)
            VALUES (%s, %s, %s, 'cashew', %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (company_id, period_year, period_month, product)
            DO UPDATE SET
                volume_mt=EXCLUDED.volume_mt, revenue=EXCLUDED.revenue,
                cogs=EXCLUDED.cogs, gross_profit=EXCLUDED.gross_profit,
                margin_pct=EXCLUDED.margin_pct,
                price_per_kg=EXCLUDED.price_per_kg, cogs_per_kg=EXCLUDED.cogs_per_kg
        """, (company_id, year, month,
              vol_cashew, rev_cashew, cogs_cashew, gp_cashew, margin_cashew,
              price_per_kg_cashew, cogs_per_kg_cashew))

        # --- Insert into pl_monthly ---
        # SG&A items are negative in Excel; we store absolute values for opex
        # salary_ops = Staff Salaries (absolute)
        # shipping = Transportation and Logistics (absolute)
        # other_opex = Repair + Office + Professional + Insurance + Other (absolute sum)
        # total_opex = Total SG&A (absolute)
        salary_ops = abs(staff_salaries)
        shipping = abs(transportation)
        other_opex = abs(repair_maint) + abs(office_supplies) + abs(professional_fees) + abs(insurance) + abs(other_opex_line)
        total_opex = abs(total_sga)

        # net_revenue = total_revenue (cocoa + cashew + any other)
        # cogs is negative in Excel, store as negative in DB to match base schema
        cur.execute("""
            INSERT INTO pl_monthly
                (company_id, city_id, period_year, period_month, currency,
                 revenue_b2c, revenue_b2b, revenue_other, delivery_income,
                 returns_refunds, net_revenue,
                 cogs, gross_profit,
                 salary_ops, salary_admin, marketing, shipping, packaging,
                 rent, utilities, tech_infra, other_opex, total_opex,
                 ebitda, depreciation, interest, tax, net_income,
                 source)
            VALUES (%s, NULL, %s, %s, 'NGN',
                    %s, %s, %s, 0,
                    0, %s,
                    %s, %s,
                    %s, 0, 0, %s, 0,
                    0, 0, 0, %s, %s,
                    %s, %s, %s, %s, %s,
                    'actual')
            ON CONFLICT (company_id, city_id, period_year, period_month, currency, source)
            DO UPDATE SET
                revenue_b2c=EXCLUDED.revenue_b2c, revenue_b2b=EXCLUDED.revenue_b2b,
                revenue_other=EXCLUDED.revenue_other,
                net_revenue=EXCLUDED.net_revenue,
                cogs=EXCLUDED.cogs, gross_profit=EXCLUDED.gross_profit,
                salary_ops=EXCLUDED.salary_ops, shipping=EXCLUDED.shipping,
                other_opex=EXCLUDED.other_opex, total_opex=EXCLUDED.total_opex,
                ebitda=EXCLUDED.ebitda, depreciation=EXCLUDED.depreciation,
                interest=EXCLUDED.interest, tax=EXCLUDED.tax, net_income=EXCLUDED.net_income
        """, (company_id, year, month,
              rev_cocoa, rev_cashew, other_income, total_revenue,
              total_cogs, gross_profit,
              salary_ops, shipping, other_opex, total_opex,
              ebitda, depreciation, interest_expense, tax, net_income))

    print(f"    Inserted {len(col_periods)} periods (P&L + volumes)")


# ============================================================
# 3. Balance Sheet
# ============================================================
def ingest_balance_sheet(cur, company_id, wb):
    """
    Sheet: 'BS & CF'
    Balance Sheet rows 3-33, c3=FY2024, c4-c15=Jan-Dec 2025
    """
    ws = wb['BS & CF']
    print("  Processing Balance Sheet...")

    col_periods = {3: (2024, 0)}
    for m in range(1, 13):
        col_periods[m + 3] = (2025, m)

    # Clear existing balance sheet rows for this company
    cur.execute("DELETE FROM balance_sheet WHERE company_id = %s", (company_id,))

    count = 0
    for col, (year, month) in col_periods.items():
        cash = cell(ws, 5, col)
        receivables = cell(ws, 6, col)
        prepaid = cell(ws, 7, col)
        inventory = cell(ws, 8, col)
        prepaid_inventory = cell(ws, 9, col)
        total_current_assets = cell(ws, 11, col)

        ppe = cell(ws, 14, col)
        other_non_current = cell(ws, 15, col)
        total_assets = cell(ws, 17, col)

        current_portion_lt_debt = cell(ws, 21, col)
        total_current_liabilities = cell(ws, 22, col)
        long_term_debt = cell(ws, 25, col)
        total_non_current_liab = cell(ws, 26, col)
        total_liabilities = cell(ws, 27, col)

        retained_earnings = cell(ws, 29, col)
        common_stock = cell(ws, 30, col)
        total_equity = cell(ws, 31, col)

        # Map to base schema balance_sheet table
        # as_of_date: for FY2024 use 2024-12-31, for monthly use last day of month
        if month == 0:
            as_of = date(year, 12, 31)
        else:
            if month == 12:
                as_of = date(year, 12, 31)
            else:
                as_of = date(year, month + 1, 1) - timedelta(days=1)

        # other_current = prepaid + prepaid_inventory
        other_current = prepaid + prepaid_inventory

        cur.execute("""
            INSERT INTO balance_sheet
                (company_id, as_of_date, currency,
                 cash, receivables, inventory, other_current,
                 ppe, intangible, other_non_current, total_assets,
                 payables, short_term_debt, long_term_debt,
                 other_liabilities, total_liabilities,
                 equity, retained_earnings, total_equity,
                 source)
            VALUES (%s, %s, 'NGN',
                    %s, %s, %s, %s,
                    %s, 0, %s, %s,
                    0, %s, %s,
                    %s, %s,
                    %s, %s, %s,
                    'actual')
        """, (company_id, as_of,
              cash, receivables, inventory, other_current,
              ppe, other_non_current, total_assets,
              current_portion_lt_debt, long_term_debt,
              total_non_current_liab, total_liabilities,
              common_stock, retained_earnings, total_equity))
        count += 1

    print(f"    Inserted {count} balance sheet snapshots")


# ============================================================
# 4. Cash Flow
# ============================================================
def ingest_cash_flow(cur, company_id, wb):
    """
    Sheet: 'BS & CF'
    Cash Flow rows 38-49+, c3=FY2024, c4-c15=Jan-Dec 2025
    """
    ws = wb['BS & CF']
    print("  Processing Cash Flow...")

    col_periods = {3: (2024, 0)}
    for m in range(1, 13):
        col_periods[m + 3] = (2025, m)

    count = 0
    for col, (year, month) in col_periods.items():
        cf_net_income = cell(ws, 40, col)
        cf_depreciation = cell(ws, 41, col)
        cf_change_receivables = cell(ws, 42, col)
        cf_change_inventory = cell(ws, 43, col)
        cf_prepaid_inventory = cell(ws, 44, col)
        cf_change_prepaid = cell(ws, 45, col)
        cf_cash_from_ops = cell(ws, 46, col)

        cf_capex = cell(ws, 48, col)
        cf_proceeds_disposal = cell(ws, 49, col)

        # Compute investing total
        cf_cash_from_investing = cf_capex + cf_proceeds_disposal

        # Financing: look for rows 51-55 if they exist, otherwise 0
        # We'll try to read them safely
        cf_debt_proceeds = cell(ws, 51, col)
        cf_debt_repayment = cell(ws, 52, col)
        cf_cash_from_financing = cell(ws, 53, col)

        cf_net_change = cell(ws, 55, col)
        cf_closing_cash = cell(ws, 56, col)

        # If net_change or closing_cash are 0, try to compute
        if cf_net_change == 0 and (cf_cash_from_ops != 0 or cf_cash_from_investing != 0):
            cf_net_change = cf_cash_from_ops + cf_cash_from_investing + cf_cash_from_financing

        cur.execute("""
            INSERT INTO rasad_cash_flow
                (company_id, period_year, period_month,
                 net_income, depreciation,
                 change_receivables, change_inventory,
                 change_prepaid_inventory, change_prepaid,
                 cash_from_ops,
                 capex, proceeds_disposal, cash_from_investing,
                 debt_proceeds, debt_repayment, cash_from_financing,
                 net_change_cash, closing_cash)
            VALUES (%s, %s, %s,
                    %s, %s,
                    %s, %s,
                    %s, %s,
                    %s,
                    %s, %s, %s,
                    %s, %s, %s,
                    %s, %s)
            ON CONFLICT (company_id, period_year, period_month)
            DO UPDATE SET
                net_income=EXCLUDED.net_income, depreciation=EXCLUDED.depreciation,
                change_receivables=EXCLUDED.change_receivables,
                change_inventory=EXCLUDED.change_inventory,
                change_prepaid_inventory=EXCLUDED.change_prepaid_inventory,
                change_prepaid=EXCLUDED.change_prepaid,
                cash_from_ops=EXCLUDED.cash_from_ops,
                capex=EXCLUDED.capex, proceeds_disposal=EXCLUDED.proceeds_disposal,
                cash_from_investing=EXCLUDED.cash_from_investing,
                debt_proceeds=EXCLUDED.debt_proceeds, debt_repayment=EXCLUDED.debt_repayment,
                cash_from_financing=EXCLUDED.cash_from_financing,
                net_change_cash=EXCLUDED.net_change_cash, closing_cash=EXCLUDED.closing_cash
        """, (company_id, year, month,
              cf_net_income, cf_depreciation,
              cf_change_receivables, cf_change_inventory,
              cf_prepaid_inventory, cf_change_prepaid,
              cf_cash_from_ops,
              cf_capex, cf_proceeds_disposal, cf_cash_from_investing,
              cf_debt_proceeds, cf_debt_repayment, cf_cash_from_financing,
              cf_net_change, cf_closing_cash))
        count += 1

    print(f"    Inserted {count} cash flow periods")


# ============================================================
# 5. Fixed Assets
# ============================================================
def ingest_fixed_assets(cur, company_id, wb):
    """
    Sheet: 'Fixed Assets'
    Rows 4-49: c2=name, c5=cost, c6=year, c7=month, c8=category, c9=notes
    """
    ws = wb['Fixed Assets']
    print("  Processing Fixed Assets...")

    # Clear existing assets for this company
    cur.execute("DELETE FROM rasad_fixed_assets WHERE company_id = %s", (company_id,))

    count = 0
    for r in range(4, min(ws.max_row + 1, 100)):
        asset_name = ws.cell(r, 2).value
        if not asset_name or str(asset_name).strip() in ('', '-', 'Total', 'TOTAL'):
            continue

        asset_name = str(asset_name).strip()
        purchase_cost = safe_num(ws.cell(r, 5).value)
        purchase_year_val = ws.cell(r, 6).value
        purchase_month_val = ws.cell(r, 7).value
        category = ws.cell(r, 8).value
        notes = ws.cell(r, 9).value

        # Parse year/month
        purchase_year = None
        if purchase_year_val is not None:
            try:
                purchase_year = int(purchase_year_val)
            except (ValueError, TypeError):
                pass

        purchase_month = None
        if purchase_month_val is not None:
            try:
                purchase_month = int(purchase_month_val)
            except (ValueError, TypeError):
                pass

        category_str = str(category).strip() if category else None
        notes_str = str(notes).strip() if notes else None

        if purchase_cost == 0 and not purchase_year:
            continue  # Skip empty rows

        cur.execute("""
            INSERT INTO rasad_fixed_assets
                (company_id, asset_name, category, purchase_cost,
                 purchase_year, purchase_month, notes)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (company_id, asset_name, category_str, purchase_cost,
              purchase_year, purchase_month, notes_str))
        count += 1

    print(f"    Inserted {count} fixed assets")


# ============================================================
# MAIN
# ============================================================
def main():
    print("RASAD Nigeria — Excel → Neon Postgres Ingestion")
    print("=" * 60)
    print(f"Source: {EXCEL_PATH}")

    if not os.path.exists(EXCEL_PATH):
        print(f"\nERROR: Excel file not found at:\n  {EXCEL_PATH}")
        sys.exit(1)

    print("\nLoading workbook (data_only=True)...")
    wb = openpyxl.load_workbook(EXCEL_PATH, data_only=True)
    print(f"  Sheets found: {wb.sheetnames}")

    conn = get_conn()
    cur = conn.cursor()

    try:
        # 1. Setup company
        print("\n1. Setting up company...")
        company_id = setup_company(cur)
        print(f"   Company: {COMPANY_NAME} (id={company_id})")
        conn.commit()

        # 2. Income Statement (P&L + Volumes)
        print("\n2. Ingesting Income Statement (P&L + Volumes)...")
        ingest_income_statement(cur, company_id, wb)
        conn.commit()

        # 3. Balance Sheet
        print("\n3. Ingesting Balance Sheet...")
        ingest_balance_sheet(cur, company_id, wb)
        conn.commit()

        # 4. Cash Flow
        print("\n4. Ingesting Cash Flow...")
        ingest_cash_flow(cur, company_id, wb)
        conn.commit()

        # 5. Fixed Assets
        print("\n5. Ingesting Fixed Assets...")
        ingest_fixed_assets(cur, company_id, wb)
        conn.commit()

        # Summary
        print("\n" + "=" * 60)
        print("INGESTION COMPLETE — Summary:")
        print("=" * 60)
        tables = [
            ('pl_monthly', True),
            ('rasad_monthly_volumes', True),
            ('balance_sheet', True),
            ('rasad_cash_flow', True),
            ('rasad_fixed_assets', True),
        ]
        for table_name, filter_company in tables:
            if filter_company:
                cur.execute(f"SELECT COUNT(*) FROM {table_name} WHERE company_id = %s",
                            (company_id,))
            else:
                cur.execute(f"SELECT COUNT(*) FROM {table_name}")
            print(f"  {table_name}: {cur.fetchone()[0]} rows")

    except Exception as e:
        conn.rollback()
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()
        raise
    finally:
        wb.close()
        cur.close()
        conn.close()


if __name__ == '__main__':
    main()
