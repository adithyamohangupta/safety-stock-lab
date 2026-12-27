# Use the results in Power BI

There is no finished report file here, only clean tables and measures to build one.

1. **Get data > Text/CSV**: load `dim_product.csv` and `fact_results.csv`.
2. **Model view**: connect `dim_product[product_id]` to `fact_results[product_id]` (one to many).
3. Add these measures:

```dax
Thrown away per week = SUMX(fact_results, fact_results[waste_week] * RELATED(dim_product[cost]))
Missed profit per week = SUMX(fact_results, fact_results[missed_week] * (RELATED(dim_product[price]) - RELATED(dim_product[cost])))
Lost per week = [Thrown away per week] + [Missed profit per week]
Customers served = 1 - DIVIDE(SUM(fact_results[missed_week]), SUM(fact_results[wanted_week]))
Stock value = SUM(fact_results[stock_value])
```

4. Put `method` in a slicer or on an axis. Without it, the measures add the three methods together.

`fact_results.csv` has one row per product and method. All values are averages over 40 test runs.
