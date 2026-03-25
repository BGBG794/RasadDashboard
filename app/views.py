"""
RASAD Nigeria Limited — CFO Dashboard views.
Queries pl_monthly, rasad_monthly_volumes, balance_sheet, rasad_cash_flow, rasad_fixed_assets.
"""
from app.db import query_df


COMPANY_ID = 3  # RASAD Nigeria


# ============================================================
# V1 — Executive Pulse
# ============================================================
def v1_executive_pulse(company_id=COMPANY_ID):
    latest = query_df("""
        SELECT period_year, period_month
        FROM pl_monthly
        WHERE company_id=%s AND period_month > 0 AND net_revenue > 0
        ORDER BY period_year DESC, period_month DESC LIMIT 1
    """, (company_id,))

    if not latest:
        return {}

    yr, mo = latest[0]['period_year'], latest[0]['period_month']

    kpis = query_df("""
        SELECT net_revenue, ebitda,
            CASE WHEN net_revenue > 0 THEN ebitda / net_revenue ELSE 0 END AS ebitda_margin,
            net_income, gross_profit,
            CASE WHEN net_revenue > 0 THEN gross_profit / net_revenue ELSE 0 END AS gross_margin_pct
        FROM pl_monthly
        WHERE company_id=%s AND period_year=%s AND period_month=%s
    """, (company_id, yr, mo))

    volume = query_df("""
        SELECT COALESCE(SUM(volume_mt), 0) AS total_volume_mt
        FROM rasad_monthly_volumes
        WHERE company_id=%s AND period_year=%s AND period_month=%s
    """, (company_id, yr, mo))

    trend = query_df("""
        SELECT pl.period_year, pl.period_month,
            pl.net_revenue, pl.ebitda,
            COALESCE(v.vol, 0) AS volume_mt
        FROM pl_monthly pl
        LEFT JOIN (
            SELECT company_id, period_year, period_month, SUM(volume_mt) AS vol
            FROM rasad_monthly_volumes WHERE company_id=%s
            GROUP BY company_id, period_year, period_month
        ) v ON pl.period_year = v.period_year AND pl.period_month = v.period_month AND pl.company_id = v.company_id
        WHERE pl.company_id=%s AND pl.period_month > 0
        ORDER BY pl.period_year DESC, pl.period_month DESC LIMIT 12
    """, (company_id, company_id))

    mom = query_df("""
        WITH m AS (
            SELECT period_year, period_month, net_revenue
            FROM pl_monthly WHERE company_id=%s AND period_month > 0
        )
        SELECT c.period_year, c.period_month, c.net_revenue,
            CASE WHEN p.net_revenue > 0
                THEN (c.net_revenue - p.net_revenue) / p.net_revenue * 100
                ELSE NULL END AS mom_pct
        FROM m c LEFT JOIN m p
            ON (c.period_year * 12 + c.period_month) = (p.period_year * 12 + p.period_month) + 1
        ORDER BY c.period_year DESC, c.period_month DESC LIMIT 12
    """, (company_id,))

    kpi_data = kpis[0] if kpis else {}
    if volume:
        kpi_data['total_volume_mt'] = volume[0]['total_volume_mt']

    return {
        'period': {'year': yr, 'month': mo},
        'kpis': kpi_data,
        'trend': list(reversed(trend)),
        'revenue_mom_growth': list(reversed(mom)),
    }


# ============================================================
# V2 — Income Statement
# ============================================================
def v2_financial(company_id=COMPANY_ID, year=None):
    annual = query_df("""
        SELECT period_year,
            net_revenue, cogs, gross_profit,
            CASE WHEN net_revenue > 0 THEN gross_profit / net_revenue ELSE 0 END AS gross_margin_pct,
            salary_ops, shipping, other_opex, total_opex,
            ebitda,
            CASE WHEN net_revenue > 0 THEN ebitda / net_revenue ELSE 0 END AS ebitda_margin,
            depreciation, interest, tax, net_income
        FROM pl_monthly
        WHERE company_id=%s AND period_month = 0
        ORDER BY period_year
    """, (company_id,))

    monthly = []
    if year:
        monthly = query_df("""
            SELECT period_month,
                net_revenue, cogs, gross_profit,
                CASE WHEN net_revenue > 0 THEN gross_profit / net_revenue ELSE 0 END AS gross_margin_pct,
                salary_ops, shipping, other_opex, total_opex,
                ebitda,
                CASE WHEN net_revenue > 0 THEN ebitda / net_revenue ELSE 0 END AS ebitda_margin,
                depreciation, interest, tax, net_income
            FROM pl_monthly
            WHERE company_id=%s AND period_year=%s AND period_month > 0
                AND (net_revenue != 0 OR total_opex != 0)
            ORDER BY period_month
        """, (company_id, year))

    return {'annual': annual, 'monthly': monthly}


# ============================================================
# V3 — Product Performance (Cocoa vs Cashew)
# ============================================================
def v3_product_performance(company_id=COMPANY_ID):
    monthly = query_df("""
        SELECT period_year, period_month, product,
            volume_mt, revenue, cogs, gross_profit, margin_pct,
            price_per_kg, cogs_per_kg
        FROM rasad_monthly_volumes
        WHERE company_id=%s AND period_month > 0
        ORDER BY period_year, period_month, product
    """, (company_id,))

    product_mix = query_df("""
        SELECT product,
            SUM(revenue) AS total_revenue,
            SUM(volume_mt) AS total_volume_mt,
            SUM(gross_profit) AS total_gross_profit,
            CASE WHEN SUM(revenue) > 0 THEN SUM(gross_profit) / SUM(revenue) ELSE 0 END AS avg_margin_pct,
            CASE WHEN SUM(volume_mt) > 0 THEN SUM(revenue) / (SUM(volume_mt) * 1000) ELSE 0 END AS avg_price_per_kg
        FROM rasad_monthly_volumes
        WHERE company_id=%s AND period_month > 0
        GROUP BY product ORDER BY total_revenue DESC
    """, (company_id,))

    return {'monthly': monthly, 'product_mix': product_mix}


# ============================================================
# V4 — Balance Sheet
# ============================================================
def v4_balance_sheet(company_id=COMPANY_ID):
    latest = query_df("""
        SELECT as_of_date, cash, receivables, inventory, other_current, ppe,
            other_non_current, total_assets, payables, short_term_debt,
            long_term_debt, total_liabilities, retained_earnings, total_equity
        FROM balance_sheet
        WHERE company_id=%s
        ORDER BY as_of_date DESC LIMIT 1
    """, (company_id,))

    kpis = {}
    if latest:
        r = latest[0]
        total_current = (r['cash'] or 0) + (r['receivables'] or 0) + (r['inventory'] or 0) + (r['other_current'] or 0)
        current_liab = (r['short_term_debt'] or 0) + (r['payables'] or 0)
        kpis = {
            'total_assets': r['total_assets'],
            'total_liabilities': r['total_liabilities'],
            'total_equity': r['total_equity'],
            'cash': r['cash'],
            'receivables': r['receivables'],
            'inventory': r['inventory'],
            'current_ratio': total_current / current_liab if current_liab else None,
            'debt_to_equity': float(r['total_liabilities'] or 0) / float(r['total_equity']) if r['total_equity'] else None,
            'as_of_date': r['as_of_date'],
        }

    trend = query_df("""
        SELECT as_of_date, cash, receivables, inventory, other_current, ppe,
            total_assets, total_liabilities, total_equity,
            short_term_debt, long_term_debt, payables
        FROM balance_sheet
        WHERE company_id=%s
        ORDER BY as_of_date
    """, (company_id,))

    return {'kpis': kpis, 'trend': trend}


# ============================================================
# V5 — Cash Flow
# ============================================================
def v5_cash_flow(company_id=COMPANY_ID):
    monthly = query_df("""
        SELECT period_year, period_month,
            cash_from_ops, capex, proceeds_disposal,
            cash_from_investing, debt_proceeds, debt_repayment,
            cash_from_financing, net_change_cash, closing_cash,
            change_receivables, change_inventory, change_prepaid_inventory
        FROM rasad_cash_flow
        WHERE company_id=%s AND period_month > 0
        ORDER BY period_year, period_month
    """, (company_id,))

    return {'monthly': monthly}


# ============================================================
# V6 — Fixed Assets
# ============================================================
def v6_fixed_assets(company_id=COMPANY_ID):
    assets = query_df("""
        SELECT asset_name, category, purchase_cost, purchase_year,
            purchase_month, useful_life_years, notes
        FROM rasad_fixed_assets
        WHERE company_id=%s
        ORDER BY category, purchase_cost DESC
    """, (company_id,))

    by_category = query_df("""
        SELECT category,
            COUNT(*) AS asset_count,
            SUM(purchase_cost) AS total_cost
        FROM rasad_fixed_assets
        WHERE company_id=%s
        GROUP BY category
        ORDER BY total_cost DESC
    """, (company_id,))

    capex = query_df("""
        SELECT period_year, SUM(ABS(capex)) AS total_capex
        FROM rasad_cash_flow
        WHERE company_id=%s AND period_month > 0
        GROUP BY period_year
        ORDER BY period_year
    """, (company_id,))

    return {'assets': assets, 'by_category': by_category, 'capex': capex}
