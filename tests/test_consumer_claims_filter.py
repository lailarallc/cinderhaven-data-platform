"""The filter seven projects use so promo trade is never counted twice (ruling 20261223-2316), run on Postgres.

channel-profitability-analysis, contract-to-cash, retailer-deduction-recovery, the-question-engine, trade-spend-leakage and
where-the-money-comes-from read `int_all_deductions.inside_trade_allowance` through to_jsonb, so one query is right before
the column exists (production today), with the claims off, and with them on. Their own tests check the query's text.
trade-spend-data-diagnostic leaves every billback out by type. A temporary table stands in for the model: no world is read.
"""
import pytest

pytestmark = pytest.mark.db

NOT_IN = """SELECT string_agg(d.deduction_id, ',' ORDER BY 1) FROM claims_filter d WHERE d.deduction_id NOT IN (
    SELECT a.deduction_id FROM claims_filter a WHERE (to_jsonb(a) ->> 'inside_trade_allowance') = 'true')"""
DISTINCT = """SELECT string_agg(a.deduction_id, ',' ORDER BY 1) FROM claims_filter a
    WHERE (to_jsonb(a) ->> 'inside_trade_allowance') IS DISTINCT FROM 'true'"""


@pytest.mark.parametrize("query", [NOT_IN, DISTINCT])
@pytest.mark.parametrize("column, billback, counted", [
    ("", "", "billback,short"),                                       # before the column: production today
    (", inside_trade_allowance boolean", ", false", "billback,short"),  # the claims off
    (", inside_trade_allowance boolean", ", true", "short"),            # the claims on
])
def test_a_billback_leaves_only_when_the_model_says_it_is_inside_the_allowance(db, query, column, billback, counted):
    with db.cursor() as cur:
        cur.execute(f"CREATE TEMP TABLE claims_filter (deduction_id text{column})")
        cur.execute(f"INSERT INTO claims_filter VALUES ('billback'{billback}), ('short'{billback and ', false'})")
        cur.execute(query)
        assert cur.fetchone()[0] == counted


@pytest.mark.parametrize("column, value, disputed", [("", "", 100), (", disputed_amount numeric", ", 40", 40)])
def test_disputed_dollars_are_the_whole_deduction_only_where_the_column_is_missing(db, column, value, disputed):
    with db.cursor() as cur:
        cur.execute(f"CREATE TEMP TABLE claims_disputes (deduction_id text{column})")
        cur.execute(f"INSERT INTO claims_disputes VALUES ('a'{value})")
        cur.execute("SELECT SUM(COALESCE(CAST(to_jsonb(disp) ->> 'disputed_amount' AS numeric), 100)) FROM claims_disputes disp")
        assert cur.fetchone()[0] == disputed
