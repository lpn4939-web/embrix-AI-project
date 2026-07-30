from embrix.adapters.database.postgres import is_read_only_sql


def test_allows_single_select_and_read_only_cte():
    assert is_read_only_sql("SELECT * FROM sales.orders")
    assert is_read_only_sql("WITH recent AS (SELECT * FROM sales.orders) SELECT * FROM recent")


def test_blocks_mutations_and_multiple_statements():
    assert not is_read_only_sql("DELETE FROM sales.orders")
    assert not is_read_only_sql(
        "WITH gone AS (DELETE FROM sales.orders RETURNING *) SELECT * FROM gone"
    )
    assert not is_read_only_sql("SELECT 1; SELECT 2")
