-- CFO Dashboard — Multi-tenant Schema
-- Designed for: V1 Executive Pulse, V2 Financial, V3 City Scorecard,
-- V4 Customer Economics, V5 Supply & Ops, V6 B2B Pipeline

BEGIN;

-- ============================================================
-- CORE: Multi-tenant & Dimensions
-- ============================================================

CREATE TABLE companies (
    id              SERIAL PRIMARY KEY,
    name            TEXT NOT NULL,
    currency        TEXT NOT NULL DEFAULT 'NGN',
    fx_currency     TEXT DEFAULT 'USD',
    created_at      TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE cities (
    id              SERIAL PRIMARY KEY,
    company_id      INT NOT NULL REFERENCES companies(id),
    name            TEXT NOT NULL,
    country         TEXT DEFAULT 'Nigeria',
    is_active       BOOLEAN DEFAULT true,
    UNIQUE(company_id, name)
);

CREATE TABLE hubs (
    id              SERIAL PRIMARY KEY,
    company_id      INT NOT NULL REFERENCES companies(id),
    city_id         INT NOT NULL REFERENCES cities(id),
    name            TEXT NOT NULL,
    hub_type        TEXT CHECK (hub_type IN ('online','phygital','mid_mile')),
    go_live_date    DATE,
    sqm             INT,
    headcount       INT,
    is_active       BOOLEAN DEFAULT true
);

-- ============================================================
-- V2 FINANCIAL: Monthly P&L, Balance Sheet, Cashflow
-- ============================================================

CREATE TABLE pl_monthly (
    id              SERIAL PRIMARY KEY,
    company_id      INT NOT NULL REFERENCES companies(id),
    city_id         INT REFERENCES cities(id),          -- NULL = consolidated
    period_year     INT NOT NULL,
    period_month    INT NOT NULL,
    currency        TEXT NOT NULL DEFAULT 'NGN',
    -- Revenue
    revenue_b2c     NUMERIC(18,2) DEFAULT 0,
    revenue_b2b     NUMERIC(18,2) DEFAULT 0,
    revenue_other   NUMERIC(18,2) DEFAULT 0,
    delivery_income NUMERIC(18,2) DEFAULT 0,
    returns_refunds NUMERIC(18,2) DEFAULT 0,            -- negative
    net_revenue     NUMERIC(18,2) DEFAULT 0,
    -- Cost of Sales
    cogs            NUMERIC(18,2) DEFAULT 0,            -- negative
    gross_profit    NUMERIC(18,2) DEFAULT 0,
    -- Operating Expenses
    salary_ops      NUMERIC(18,2) DEFAULT 0,
    salary_admin    NUMERIC(18,2) DEFAULT 0,
    marketing       NUMERIC(18,2) DEFAULT 0,
    shipping        NUMERIC(18,2) DEFAULT 0,
    packaging       NUMERIC(18,2) DEFAULT 0,
    rent            NUMERIC(18,2) DEFAULT 0,
    utilities       NUMERIC(18,2) DEFAULT 0,
    tech_infra      NUMERIC(18,2) DEFAULT 0,
    other_opex      NUMERIC(18,2) DEFAULT 0,
    total_opex      NUMERIC(18,2) DEFAULT 0,
    -- Bottom line
    ebitda          NUMERIC(18,2) DEFAULT 0,
    depreciation    NUMERIC(18,2) DEFAULT 0,
    interest        NUMERIC(18,2) DEFAULT 0,
    tax             NUMERIC(18,2) DEFAULT 0,
    net_income      NUMERIC(18,2) DEFAULT 0,
    -- Source tracking
    source          TEXT DEFAULT 'actual',               -- 'actual' or 'forecast'
    UNIQUE(company_id, city_id, period_year, period_month, currency, source)
);

CREATE TABLE balance_sheet (
    id              SERIAL PRIMARY KEY,
    company_id      INT NOT NULL REFERENCES companies(id),
    as_of_date      DATE NOT NULL,
    currency        TEXT NOT NULL DEFAULT 'NGN',
    -- Assets
    cash            NUMERIC(18,2) DEFAULT 0,
    receivables     NUMERIC(18,2) DEFAULT 0,
    inventory       NUMERIC(18,2) DEFAULT 0,
    other_current   NUMERIC(18,2) DEFAULT 0,
    ppe             NUMERIC(18,2) DEFAULT 0,
    intangible      NUMERIC(18,2) DEFAULT 0,
    other_non_current NUMERIC(18,2) DEFAULT 0,
    total_assets    NUMERIC(18,2) DEFAULT 0,
    -- Liabilities
    payables        NUMERIC(18,2) DEFAULT 0,
    short_term_debt NUMERIC(18,2) DEFAULT 0,
    long_term_debt  NUMERIC(18,2) DEFAULT 0,
    other_liabilities NUMERIC(18,2) DEFAULT 0,
    total_liabilities NUMERIC(18,2) DEFAULT 0,
    -- Equity
    equity          NUMERIC(18,2) DEFAULT 0,
    retained_earnings NUMERIC(18,2) DEFAULT 0,
    total_equity    NUMERIC(18,2) DEFAULT 0,
    source          TEXT DEFAULT 'actual'
);

-- ============================================================
-- V1/V3: Monthly operational metrics per city
-- ============================================================

CREATE TABLE monthly_metrics (
    id              SERIAL PRIMARY KEY,
    company_id      INT NOT NULL REFERENCES companies(id),
    city_id         INT REFERENCES cities(id),
    period_year     INT NOT NULL,
    period_month    INT NOT NULL,
    -- Volume
    orders_b2c      INT DEFAULT 0,
    orders_b2b      INT DEFAULT 0,
    orders_total    INT DEFAULT 0,
    -- Customers
    active_customers_b2c INT DEFAULT 0,
    active_customers_b2b INT DEFAULT 0,
    new_customers   INT DEFAULT 0,
    churned_customers INT DEFAULT 0,
    -- Unit economics
    aov_b2c         NUMERIC(14,2) DEFAULT 0,
    aov_b2b         NUMERIC(14,2) DEFAULT 0,
    aov_blended     NUMERIC(14,2) DEFAULT 0,
    gross_margin_pct NUMERIC(6,4) DEFAULT 0,
    -- Ops (V5 — fill as data becomes available)
    fill_rate_pct   NUMERIC(6,4),
    spoilage_pct    NUMERIC(6,4),
    avg_delivery_hours NUMERIC(6,2),
    delivery_cost_per_order NUMERIC(14,2),
    -- Source
    source          TEXT DEFAULT 'actual',
    UNIQUE(company_id, city_id, period_year, period_month, source)
);

-- ============================================================
-- V4 CUSTOMER ECONOMICS: Quarterly cohort data
-- ============================================================

CREATE TABLE customer_cohorts (
    id              SERIAL PRIMARY KEY,
    company_id      INT NOT NULL REFERENCES companies(id),
    city_id         INT REFERENCES cities(id),
    segment         TEXT CHECK (segment IN ('B2C','B2B')),
    cohort_start    DATE NOT NULL,                       -- quarter start
    period_start    DATE NOT NULL,                       -- observation quarter
    customers_count INT DEFAULT 0,
    orders_count    INT DEFAULT 0,
    revenue         NUMERIC(18,2) DEFAULT 0,
    UNIQUE(company_id, city_id, segment, cohort_start, period_start)
);

-- ============================================================
-- V5 SUPPLY & OPS: Products & Sales records
-- ============================================================

CREATE TABLE products (
    id              SERIAL PRIMARY KEY,
    company_id      INT NOT NULL REFERENCES companies(id),
    name            TEXT NOT NULL,
    unit            TEXT,
    category        TEXT,
    is_active       BOOLEAN DEFAULT true,
    UNIQUE(company_id, name, unit)
);

CREATE TABLE sales_records (
    id              SERIAL PRIMARY KEY,
    company_id      INT NOT NULL REFERENCES companies(id),
    sale_date       DATE NOT NULL,
    product_id      INT REFERENCES products(id),
    product_name    TEXT,
    cost_price      NUMERIC(14,2),
    selling_price   NUMERIC(14,2),
    margin          NUMERIC(14,2),
    quantity        NUMERIC(10,2) DEFAULT 1,
    city_id         INT REFERENCES cities(id)
);

CREATE TABLE inventory_snapshots (
    id              SERIAL PRIMARY KEY,
    company_id      INT NOT NULL REFERENCES companies(id),
    snapshot_date   DATE NOT NULL,
    product_id      INT REFERENCES products(id),
    product_name    TEXT,
    unit            TEXT,
    unit_price      NUMERIC(14,2),
    quantity        NUMERIC(10,2),
    total_value     NUMERIC(18,2)
);

-- ============================================================
-- V6 B2B PIPELINE: Receivables
-- ============================================================

CREATE TABLE receivables (
    id              SERIAL PRIMARY KEY,
    company_id      INT NOT NULL REFERENCES companies(id),
    city_id         INT REFERENCES cities(id),
    client_name     TEXT NOT NULL,
    invoice_date    DATE,
    amount          NUMERIC(18,2) NOT NULL,
    officer         TEXT,
    status          TEXT DEFAULT 'outstanding',          -- outstanding, paid, overdue
    paid_date       DATE
);

-- ============================================================
-- FORECASTS: BP targets for comparison
-- ============================================================

CREATE TABLE forecasts (
    id              SERIAL PRIMARY KEY,
    company_id      INT NOT NULL REFERENCES companies(id),
    city_id         INT REFERENCES cities(id),
    period_year     INT NOT NULL,
    period_quarter  INT,                                 -- 1-4, NULL if annual
    period_month    INT,                                 -- NULL if quarterly
    metric_name     TEXT NOT NULL,                       -- 'revenue_total', 'orders_total', etc.
    metric_value    NUMERIC(18,2) NOT NULL,
    segment         TEXT,                                -- 'B2C', 'B2B', NULL if total
    scenario        TEXT DEFAULT 'base',                 -- 'base', 'optimistic', 'pessimistic'
    UNIQUE(company_id, city_id, period_year, period_quarter, period_month, metric_name, segment, scenario)
);

-- ============================================================
-- FX RATES
-- ============================================================

CREATE TABLE fx_rates (
    id              SERIAL PRIMARY KEY,
    company_id      INT NOT NULL REFERENCES companies(id),
    rate_date       DATE NOT NULL,
    from_currency   TEXT NOT NULL DEFAULT 'USD',
    to_currency     TEXT NOT NULL DEFAULT 'NGN',
    rate_open       NUMERIC(12,4),
    rate_close      NUMERIC(12,4),
    UNIQUE(company_id, rate_date, from_currency, to_currency)
);

-- ============================================================
-- INDEXES for performance
-- ============================================================

CREATE INDEX idx_pl_monthly_lookup ON pl_monthly(company_id, period_year, period_month);
CREATE INDEX idx_pl_monthly_city ON pl_monthly(company_id, city_id, period_year);
CREATE INDEX idx_monthly_metrics_lookup ON monthly_metrics(company_id, period_year, period_month);
CREATE INDEX idx_monthly_metrics_city ON monthly_metrics(company_id, city_id, period_year);
CREATE INDEX idx_sales_records_date ON sales_records(company_id, sale_date);
CREATE INDEX idx_receivables_client ON receivables(company_id, client_name);
CREATE INDEX idx_forecasts_lookup ON forecasts(company_id, period_year, metric_name);
CREATE INDEX idx_fx_rates_date ON fx_rates(company_id, rate_date);

COMMIT;
