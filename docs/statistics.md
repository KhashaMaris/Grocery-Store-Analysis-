# Statistics reference

What each test in `scripts/insights.py` does, why it was chosen, and how to explain it. Everything
uses numpy and the standard library only, with a fixed random seed (42), so a rebuild shows the same numbers.

## Contents
1. Shared ideas: bulk days, halves, p-values
2. Inference tests
3. Descriptive statistics
4. Wording rules
5. Adding a card

## 1. Shared ideas

**Bulk-order days.** Daily totals above Q3 + 3 × IQR (the "far out" outlier fence) are treated as
wholesale-sized orders. Quartiles are used because outliers barely move them, unlike the mean. These
days are left out of the trend, halves and weekday tests, because one of them can be worth five normal
days and would dominate any average. They are still counted in totals, in descriptives and in the
bootstrap (as real possibilities). Always tell the user which days were flagged.

**Halves.** "Before and after" splits the calendar at its midpoint, then compares averages per day
(not totals), so halves with different numbers of bulk days removed stay comparable.

**p-values.** The chance of a pattern at least this strong if nothing were going on. Most tests use the
normal approximation `p = erfc(|z| / √2)`, which is fine at n ≥ 30 or so. The badges are Strong
(< 0.01), Moderate (< 0.05), Weak (< 0.20) and Not significant.

## 2. Inference tests

| Question | Test | Details |
|---|---|---|
| Do more products rise than fall? | Sign test | Non-fee products with sales ≥ about 0.13% of the total (rounded to a nice number). Rising count against a fair coin: z = (up − n/2) / √(n/4). Skipped if fewer than 8 products. It counts direction only, so a few big movers cannot swing it. |
| Did a category's daily sales change? | Welch z-test | (mean₂ − mean₁) / √(s₁²/n₁ + s₂²/n₂) on daily category totals, with days that had no sales counted as 0. The headline picks categories with at least 2% of sales, so tiny categories with huge percentage changes don't win. |
| Is the growth real? | OLS regression | Slope with standard error √(SSE/(n−2) / Σ(x−x̄)²), t = slope/SE, and a 95% CI of slope ± 1.96 SE. Shown as % per 30 days of an average day. Bulk days excluded. |
| Do weekdays differ? | Permutation test | Statistic: between-group sum of squares Σ nₖ(meanₖ − grand)². The weekday labels are shuffled 2,000 times, and p = (count ≥ observed + 1)/(2000 + 1). Needs at least 3 of each weekday. Whiskers are 95% bootstrap CIs (4,000 resamples per weekday). |
| Next 90 days? | Bootstrap | 10,000 sums of 90 days drawn with replacement from the last 30. Reported as the median, the 80% band (P10–P90) and the 90% band. The assumption to say aloud is that the future looks like the last 30 days, including their bulk-order rate. |

Why these tests: daily sales are skewed and lumpy, so tests that resample, shuffle or count directions
hold up better than textbook tests that assume a bell curve. They are also easy to explain to non-statisticians.

## 3. Descriptive statistics

For daily net sales (all days and without bulk days), items per day, sales per product and price per item:

- n, mean, SD (`ddof=1`), min, Q1, median, Q3, max: pandas' linear quantiles
- CV = SD / mean, for comparing variability across scales. Above 1 counts as very variable.
- Skew (pandas, bias-corrected): above 0.5 is moderately skewed, above 1 strongly, which means the median is the better "typical" value
- Kurtosis (excess, pandas): above 3 counts as heavy-tailed, meaning extreme days happen more often than a bell curve suggests
- 95% CI of the mean: mean ± 1.96 SD / √n

The per-type box plots use Tukey whiskers (1.5 × IQR). The axis stops at 1.3 × the longest whisker,
and days beyond it are counted as "+n off scale". This stops one bulk day from flattening every other box.

Other descriptive cards: everyday products (sold on 50% or more of days) against occasional ones
(under 15%); ABC classes (80/15/5 of revenue); the Gini coefficient of product revenue; revenue and
item shares by price band; and product revenue bands that scale with total sales.

## 4. Wording rules

- The title is the finding, with its number: "Saturday is the busiest day: 2.0× Sunday".
- "What it implies" gives one or two concrete actions (stock, staff, price, promote, check data) and is honest about strength.
- Never call a non-significant result "no change". Say the evidence isn't there yet.
- Fee and service lines get no stock advice.
- Use "about" for estimates and give ranges for forecasts.
- If something looks implausible, suspect the categorisation or cleaning before you suspect the business.

## 5. Adding a card

In `build_insights()`, append a dict like this:

```python
cards.append(dict(
    id='my-card', section='products',        # products | types | forecast | spread | descriptives
    title='Finding with its number', value='42%', valueLabel='what the number is',
    implies='What to do about it.', evidence=evidence(p),   # or 'Descriptive' / 'Estimate'
    method='How it was worked out, with the test statistics.',
    chart=dict(type='bars', rows=[dict(label='A', value=0.4, cat=0)]),  # see CHARTS in INSIGHTS_JS
    wide=False,                               # True = full-width card
))
```

Chart rows can carry `id` (product index) or `cat` (category index) to make them clickable. Guard the
card with an `if` whenever its test needs a minimum amount of data.
