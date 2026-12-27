# Safety Stock Lab

**Two shops with the same customers and the same money in stock. One rule is different, and one shop loses 43% less money.**

**[Open the live page](https://adithyamohangupta.github.io/safety-stock-lab/)**

[![Two shops side by side after 26 weeks](docs/preview.png)](https://adithyamohangupta.github.io/safety-stock-lab/)

Many shops give every product the same number of days of safety stock. This project tests what happens when each product gets its own.

## The result

60 made-up grocery products, 26 weeks, 40 test runs. All three rules hold the same average stock value, about €3,600.

| Rule | Customers served | Thrown away a week | Missed profit a week | Lost a week |
| :-- | --: | --: | --: | --: |
| Same days for all | 98.0% | €200 | €246 | €446 |
| Standard formula | 97.8% | €63 | €237 | €300 |
| **Set for each product** | **98.0%** | **€24** | **€229** | **€253** |

What to know before you quote the 43%:

- **Shelves are not fuller.** Slightly more products run empty each day: 4.2% instead of 3.7%. The gain comes from throwing away less.
- **Bakery is about three quarters of it.** Bread that keeps for 2 to 4 days should not get the same safety stock as detergent.
- **The size depends on the shop.** In eight other made-up shops the saving was 17% to 50%.

## Try it

[Open the live page](https://adithyamohangupta.github.io/safety-stock-lab/), or download `index.html`. It is one file and also works without an internet connection. Play the 26 weeks, click a product to see its numbers, or change customer swings and supplier delays.

## The three rules

1. **Same days for all:** safety stock = average daily sales × a fixed number of days.
2. **Standard formula:** safety stock = z × √(L × σ² + d² × σ<sub>L</sub>²), where L is the delivery time, σ the daily forecast error, d the daily sales and σ<sub>L</sub> the swing in delivery time. Here with 95% service.
3. **Set for each product:** the computer rehearses the past. It shuffles past weeks, tries 41 levels of safety stock for each product, and keeps the one that loses the least money through missed sales, thrown-away goods and money tied up in stock.

Every rule uses the same forecast. The rules learn from 26 weeks and are tested on 26 weeks they have never seen.

## In SAP MM terms

`results/sap_mm_values.csv` lists the values per product: `DISMM` VB (reorder point planning), `PLIFZ` (delivery days), `EISBE` (safety stock), `MINBE` (reorder point) and `BSTRF` (case size). `MINBE` is an average. The simulation uses a separate reorder point for each weekday.

## Rebuild every number

```bash
pip install -r requirements.txt
python -m stocklab.study     # about 2 minutes
python app/build.py          # puts everything into index.html
python -m pytest             # tests the model
node tests/engine.test.js    # checks that the page and Python agree
```

| Folder | What is in it |
| :-- | :-- |
| `stocklab/` | The made-up shop, the model and the study |
| `app/` | The page and its JavaScript engine |
| `results/` | All results as CSV and JSON |
| `powerbi/` | Clean tables and DAX measures for a Power BI report |
| `tests/` | Tests for the formulas and for both engines |

## What the model leaves out

Customers who buy something else instead, price cuts before the expiry date, shelf space, minimum order values and staff time. Past sales are treated as true demand, which real shops can't see on days they ran out.

## About

All products, prices and customers are made up. There is no company data.

This is a new project from December 2026 on the subject of my M.Sc. work. It is not the original university project, and its numbers are separate. I built it with AI coding tools.

Font: Barlow (SIL Open Font License).
