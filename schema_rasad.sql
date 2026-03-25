-- RASAD Nigeria Limited — Custom tables for cocoa/cashew aggregation & export
-- Extends the base schema (companies, pl_monthly, balance_sheet, etc.)

BEGIN;

-- Ensure RASAD company exists
INSERT INTO companies (name, currency, fx_currency)
VALUES ('RASAD Nigeria', 'NGN', 'USD')
ON CONFLICT DO NOTHING;

-- ============================================================
-- Volume tracking (core to cocoa & cashew business)
-- ============================================================
CREATE TABLE IF NOT EXISTS rasad_monthly_volumes (
    id SERIAL PRIMARY KEY,
    company_id INT REFERENCES companies(id),
    period_year INT NOT NULL,
    period_month INT NOT NULL,
    product TEXT NOT NULL,               -- 'cocoa' or 'cashew'
    volume_mt NUMERIC(12,2) DEFAULT 0,   -- metric tonnes
    revenue NUMERIC(18,2) DEFAULT 0,
    cogs NUMERIC(18,2) DEFAULT 0,
    gross_profit NUMERIC(18,2) DEFAULT 0,
    margin_pct NUMERIC(8,4) DEFAULT 0,
    price_per_kg NUMERIC(12,2) DEFAULT 0,
    cogs_per_kg NUMERIC(12,2) DEFAULT 0,
    UNIQUE(company_id, period_year, period_month, product)
);

-- ============================================================
-- Fixed assets register
-- ============================================================
CREATE TABLE IF NOT EXISTS rasad_fixed_assets (
    id SERIAL PRIMARY KEY,
    company_id INT REFERENCES companies(id),
    asset_name TEXT NOT NULL,
    category TEXT,                        -- Vehicle, Building, Equipment, Furniture, Land
    purchase_cost NUMERIC(18,2) DEFAULT 0,
    purchase_year INT,
    purchase_month INT,
    useful_life_years INT DEFAULT 10,
    notes TEXT
);

-- ============================================================
-- Cash flow monthly
-- ============================================================
CREATE TABLE IF NOT EXISTS rasad_cash_flow (
    id SERIAL PRIMARY KEY,
    company_id INT REFERENCES companies(id),
    period_year INT NOT NULL,
    period_month INT NOT NULL,
    net_income NUMERIC(18,2) DEFAULT 0,
    depreciation NUMERIC(18,2) DEFAULT 0,
    change_receivables NUMERIC(18,2) DEFAULT 0,
    change_inventory NUMERIC(18,2) DEFAULT 0,
    change_prepaid_inventory NUMERIC(18,2) DEFAULT 0,
    change_prepaid NUMERIC(18,2) DEFAULT 0,
    cash_from_ops NUMERIC(18,2) DEFAULT 0,
    capex NUMERIC(18,2) DEFAULT 0,
    proceeds_disposal NUMERIC(18,2) DEFAULT 0,
    cash_from_investing NUMERIC(18,2) DEFAULT 0,
    debt_proceeds NUMERIC(18,2) DEFAULT 0,
    debt_repayment NUMERIC(18,2) DEFAULT 0,
    cash_from_financing NUMERIC(18,2) DEFAULT 0,
    net_change_cash NUMERIC(18,2) DEFAULT 0,
    closing_cash NUMERIC(18,2) DEFAULT 0,
    UNIQUE(company_id, period_year, period_month)
);

-- ============================================================
-- Indexes
-- ============================================================
CREATE INDEX IF NOT EXISTS idx_rasad_volumes_lookup
    ON rasad_monthly_volumes(company_id, period_year, period_month);
CREATE INDEX IF NOT EXISTS idx_rasad_volumes_product
    ON rasad_monthly_volumes(company_id, product, period_year);
CREATE INDEX IF NOT EXISTS idx_rasad_assets_company
    ON rasad_fixed_assets(company_id, category);
CREATE INDEX IF NOT EXISTS idx_rasad_cashflow_lookup
    ON rasad_cash_flow(company_id, period_year, period_month);

COMMIT;
