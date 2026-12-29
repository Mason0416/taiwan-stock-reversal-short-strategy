# Taiwan Strong-Stock Next-Day Reversal Short Strategy: Research Report

> **Version note:** this document keeps the factor research and the history of how the strategy evolved. The cost model was updated on 2026-06-12, and the Sharpe calculation was corrected on 2026-12-29. **The Sharpe ratios in this report (for example 4.62 and 4.72) were computed on days with positions only and annualized as if the strategy traded every day, so they are overstated.** Using every trading day (flat days count as 0 return), the current full-sample Sharpe is 2.14 (base) and 2.20 (branch-weighted). Current results are in the root [`README.md`](../README.md) and `data/processed/backtest_summary.csv`.

**Author:** Mason

**Data period:** 2020-01-01 to 2024-12-31

**Data source:** FinMind

**Completed:** 2026-05

---

## Contents

1. [Background and research question](#1-background-and-research-question)
2. [Research framework](#2-research-framework)
3. [Data](#3-data)
4. [Topic 1: market regime](#4-topic-1-market-regime)
5. [Topic 2: next-day behavior of strong stocks](#5-topic-2-next-day-behavior-of-strong-stocks)
6. [Topic 3: market cap and turnover](#6-topic-3-market-cap-and-turnover)
7. [Topic 4: combined conditions](#7-topic-4-combined-conditions)
8. [Topic 5: broker-branch analysis](#8-topic-5-broker-branch-analysis)
9. [Topic 6: margin offset trading](#9-topic-6-margin-offset-trading)
10. [Strategy design](#10-strategy-design)
11. [Backtest results](#11-backtest-results)
12. [Robustness tests](#12-robustness-tests)
13. [Limitations and risks](#13-limitations-and-risks)
14. [Conclusion](#14-conclusion)
15. [References](#15-references)

---

## 1. Background and research question

### Core question

> Do stocks that rise sharply today tend to fall tomorrow? After transaction costs, slippage and stop-losses, can this become a backtestable strategy?

The Taiwan market shows both short-term momentum and reversal, and which one dominates depends on the market environment and stock characteristics. This study does not assume that strong stocks always reverse the next day. Instead, it tests groups to find the conditions under which reversal is strongest, and builds a tradable short strategy on them.

### Hypotheses

The next day of a strong stock can go two ways:

- **Momentum continuation:** the stock keeps rising, and the short loses
- **Short-term reversal:** selling pressure corrects the stock, and the short wins

The goal is to find the combination of conditions that makes reversal more likely.

---

## 2. Research framework

```
Topic 1: market regime (regime filter)
       ↓
Topic 2: next-day behavior of strong stocks (grouped by regime)
       ↓
Topic 3: market cap and turnover (stock-characteristic filters)
       ↓
Topic 4: combined conditions
       ↓
Topic 5: broker-branch analysis (auxiliary factor)
       ↓
Topic 6: margin offset trading (main condition)
       ↓
Phase D: strategy construction
       ↓
Phase E: backtest, stop-loss, performance evaluation
```

---

## 3. Data

### Sources

| Data | Source | Notes |
|---|---|---|
| Daily stock bars | FinMind `taiwan_stock_daily` | open, high, low, close, volume |
| TAIEX | FinMind `taiwan_stock_total_return_index` | market return |
| TAIEX futures | FinMind `taiwan_futures_daily` | near-month contract, day session |
| Market cap | FinMind `taiwan_stock_market_value` | true daily market cap, for grouping |
| Disposition stocks | FinMind `taiwan_stock_disposition_securities_period` | excludes restricted stocks |
| Day-trading suspensions | FinMind `taiwan_stock_day_trading_suspension` | excludes restricted stocks |
| Broker-branch trades | FinMind `taiwan_stock_trading_daily_report` | concentration measures |
| Margin and short data | FinMind `taiwan_stock_margin_purchase_short_sale` | margin offset trading and short balance |

### Scope

- Period: 2020-01-01 to 2024-12-31 (1,216 trading days)
- Stocks: TWSE-listed stocks, excluding ETFs, KY stocks and codes shorter than 4 digits; about 1,218 stocks
- Total rows: 1,244,832

### Features

| Field | Formula | Use |
|---|---|---|
| `stock_return` | `close_t / close_t-1 - 1` | today's stock return |
| `volume_spike` | `volume / 20-day average volume` | volume multiple |
| `turnover` | `volume / (market_value / close)` | turnover |
| `short_return` | `(open_t+1 - close_t+1) / open_t+1` | raw next-day short return |
| `net_short_return` | `short_return - 0.0021 - 0.001` | return after costs |
| `gap_return` | `(open_t+1 - close_t) / close_t` | next-day opening gap |
| `market_condition` | return > 0.3% → bullish; < -0.3% → bearish; otherwise neutral | market regime |
| `is_strong_stock` | today's return in the top 5% of the market | strong-stock signal |
| `size_bucket` | three groups by true daily market cap | size group |
| `top5_concentration` | net buys of the top five branches / total buys | concentration |
| `branch_count` | number of branches trading the stock that day | breadth of participation |
| `has_offset` | same-day margin offset volume > 0 | margin offset trading present |

---

## 4. Topic 1: market regime

### Regime split

| Regime | Days | Share |
|---|---|---|
| Bullish (strong) | 510 | 41.9% |
| Neutral | 324 | 26.6% |
| Bearish (weak) | 382 | 31.4% |

### Opening gap

Market gap (`gap_return`) uses `open_t+1 / close_t - 1`.

- Daily returns of TAIEX futures and TAIEX are highly correlated (> 0.95)
- On weak-market days, futures usually weaken too
- In the bearish regime the average gap is negative, meaning the next day usually opens lower

### Conclusion

Weak-market days are about one third of all days, which gives the short strategy enough entry opportunities.

---

## 5. Topic 2: next-day behavior of strong stocks

### Definition

A strong stock is one whose return today is in the top 5% of the market. Cleaned sample: **59,262 events**.

### Results by regime

| Regime | Events | Mean short return | Win rate | Worst loss |
|---|---:|---:|---:|---:|
| Bearish (weak) | 18,516 | **+0.16%** | **53.1%** | -39.8% |
| Neutral | 15,897 | -0.06% | 52.9% | -38.9% |
| Bullish (strong) | 24,849 | -0.25% | 50.1% | -40.8% |

### Statistical significance

t-stat = 10.48, p-value < 0.0001

**Conclusion: shorting strong stocks on weak-market days has a significantly positive expected return; on strong-market days it loses money.**

---

## 6. Topic 3: market cap and turnover

### Market cap (weak-market days)

Grouped by true daily market cap (FinMind `taiwan_stock_market_value`):

| Market cap | Events | Mean short return | Win rate |
|---|---:|---:|---:|
| Large | 5,299 | +0.31% | 55.5% |
| **Mid** | **5,255** | **+0.49%** | **56.7%** |
| Small | 6,629 | +0.29% | 53.4% |

⚠️ **Note: early research used the median share price as a proxy for market cap and wrongly concluded that small caps work best. With true market cap, the correct conclusion is that mid caps work best.**

### Turnover (weak-market days)

Turnover: `turnover = volume / (market_value / close)`

| Turnover | Events | Mean short return | Win rate | Worst loss |
|---|---:|---:|---:|---:|
| Low | 5,728 | +0.05% | 50.5% | -17.9% |
| Mid | 5,727 | +0.36% | 56.8% | -19.4% |
| **High** | **5,728** | **+0.66%** | **57.9%** | -17.1% |

**Conclusion: the higher the turnover, the better the short works.** High turnover means heavy changes of hands that day and more pressure the next day.

### Market cap × turnover (3×3)

| Market cap | Turnover | Mean short return | Win rate | Events |
|---|---|---:|---:|---:|
| Large | High | +0.80% | **61.2%** | 1,996 |
| Mid | High | **+0.82%** | 58.3% | 2,350 |
| Mid | Mid | +0.45% | 58.3% | 1,824 |
| Small | Mid | +0.54% | 58.2% | 1,742 |
| Large | Mid | +0.14% | 54.5% | 2,161 |
| Small | Low | +0.04% | 48.6% | 2,604 |

**Best combinations: mid cap + high turnover (return +0.82%) or large cap + high turnover (win rate 61.2%).**

### Whether to add turnover to the strategy

High-turnover groups do better, but adding turnover on its own barely changes results (signals fall from 1,979 to 1,934; Sharpe from 4.62 to 4.57, on the earlier Sharpe method). The reason is that `volume_spike` already captures most of the turnover information; the two are highly correlated, so turnover adds no extra predictive power.

**Decision: turnover is recorded as a research finding and is not added as a separate condition, to reduce overfitting risk.**

---

## 7. Topic 4: combined conditions

### Combinations (weak-market days, true market cap)

| Combination | Events | Mean short return | Win rate | Worst loss |
|---|---:|---:|---:|---:|
| Volume spike + mid cap | 3,555 | **+0.34%** | **55.3%** | -19.4% |
| Volume spike + not mid cap | 5,819 | +0.19% | 55.3% | -39.8% |
| No volume spike + mid cap | 3,074 | +0.23% | 51.3% | -17.9% |
| No volume spike + not mid cap | 6,068 | 0.00% | 50.6% | -28.8% |

**Conclusion: "volume spike + mid cap" has the smallest worst loss (-19.4%) and the highest win rate.**

---

## 8. Topic 5: broker-branch analysis

### Purpose

Test whether buying concentration and the number of broker branches in limit-up stocks predict the next day.

### Original hypotheses

- Scattered retail buying (low concentration) → many chasers, nobody supporting the price → more likely to reverse
- Concentrated buying by large players (high concentration) → controlled price → may keep rising

### Concentration

| Concentration | Events | Mean short return | Win rate |
|---|---:|---:|---:|
| Low (scattered) | 671 | -0.03% | 51.3% |
| Mid | 671 | -0.20% | 49.2% |
| **High (concentrated)** | 671 | **+0.74%** | 50.5% |

⚠️ **The result is the opposite of the hypothesis:** shorting limit-up stocks with concentrated buying earned more the next day. A possible reason is that large players push the price up and start selling the next day, creating more selling pressure.

### Number of branches

| Branches | Events | Mean short return | Win rate |
|---|---:|---:|---:|
| Few | 671 | -0.56% | 44.7% |
| Mid | 674 | +0.06% | 48.7% |
| **Many** | 668 | **+1.01%** | **57.6%** |

**Conclusion: shorting limit-up stocks with many branches works best the next day.**

### Role

The number of branches is used as an **auxiliary weighting factor**: signals with `branch_count ≥ 719` get double weight.

---

## 9. Topic 6: margin offset trading

### Definition

Margin offset trading (`OffsetLoanAndShort`): on the same day, someone buys the stock on margin and sells it short, and the two offset within the day. It indicates that:
1. the stock can be sold short
2. people are long and short at the same time that day, so positioning is more chaotic
3. pressure to cover is higher the next day

### Results

**With vs without margin offset trading (weak market + strong stock):**

| Margin offset trading | Events | Mean short return | Win rate | Worst loss |
|---|---:|---:|---:|---:|
| None | 9,156 | -0.20% | 48.0% | -39.8% |
| **Present** | 9,360 | **+0.51%** | **58.1%** | **-17.1%** |

**Change in short balance:**

| Short balance | Events | Mean short return | Win rate |
|---|---:|---:|---:|
| Down or flat | 11,974 | -0.04% | 51.2% |
| **Up** | 6,542 | **+0.53%** | **56.7%** |

### Results by market cap with margin offset trading

Sharpe in this table uses the earlier method (days with positions only) and is overstated.

| Market cap | Signals | Cumulative return | Sharpe | Win rate | Max drawdown |
|---|---:|---:|---:|---:|---:|
| Small | 1,633 | +70% | 1.00 | 50.8% | -46.0% |
| Large | 1,783 | +243% | 3.04 | 56.5% | -17.0% |
| **Mid** | **1,956** | **+777%** | **4.19** | **57.5%** | **-12.1%** |

**Conclusion: margin offset trading + mid cap is the strongest combination.**

**Role: margin offset trading became one of the main entry conditions.**

---

## 10. Topic 7: intraday shape

### Purpose

Test whether a strong stock's intraday shape predicts how well the next-day short works.

### Measures

```
upper shadow = (high - close) / open    # how far the price fell back after rallying
intraday range = (high - low) / open    # full-day high-low range
open to close = (close - open) / open   # close vs open
```

### Upper shadow

| Upper shadow | Events | Mean short return | Win rate |
|---|---|---|---|
| Low (short) | 6,173 | +0.27% | 49.6% |
| Mid | 6,177 | 0.00% | 53.5% |
| **High (long)** | 6,166 | +0.21% | **56.3%** |

A long upper shadow means the stock rallied and was pushed back; the short has the highest win rate (56.3%).

### Intraday range

| Range | Events | Mean short return | Win rate |
|---|---|---|---|
| Low | 6,172 | +0.07% | 48.9% |
| **Mid** | **6,172** | **+0.28%** | **56.6%** |
| High | 6,172 | +0.13% | 53.9% |

A medium range works best; too large or too small is worse.

### Open to close

| Move | Events | Mean short return | Win rate |
|---|---|---|---|
| Weak (closed low) | 6,172 | +0.21% | 50.5% |
| **Mid** | **6,172** | **+0.17%** | **56.0%** |
| Strong (closed high) | 6,172 | +0.10% | 52.9% |

### Whether to add intraday shape

A long upper shadow has a higher win rate (56.3%), but adding it cuts signals from 1,979 to 876 and the Sharpe from 4.62 to 2.46 (earlier method), so overall results fall sharply. The condition filters out too many signals, and the small sample makes results unstable.

**Decision: intraday shape is recorded as a research finding and is not used in the strategy.**

---

## 10. Strategy design

### Entry conditions (decided after the close on day t)

```
[Main conditions]
Weak market: TAIEX daily return < -0.3%
Strong stock: today's return in the top 5% of the market
Volume spike: volume > 2 × 20-day average volume
Mid cap: market cap in the middle third of the market that day
Margin offset trading: OffsetLoanAndShort > 0 that day
Not restricted: not a disposition stock, not suspended from day trading

[Auxiliary condition (weighting)]
Many branches: branch_count ≥ 719 → double weight
```

### Execution

| Item | Setting |
|---|---|
| Entry | Short at the t+1 open |
| Exit | Cover at the t+1 close |
| Max positions per day | 10 (ranked by volume_spike) |
| Stop-loss | Intraday high ≥ entry price × 110% |
| Locked limit-up penalty | If the stop is hit and the stock closes locked at limit-up, the loss is estimated at the limit-up price × 1.005 |

### Transaction costs

| Item | Rate |
|---|---|
| Commission (20% of the standard rate, round trip) | 0.057% |
| Day-trading securities transaction tax | 0.150% |
| Slippage | 0.100% |
| **Total** | **about 0.307%** |

---

## 11. Backtest results

These results come from an earlier version of the backtest. Sharpe uses the earlier method (days with positions only) and is overstated; see the version note at the top.

### How the strategy evolved

| Metric | Base strategy | + margin offset and mid cap | + branch weighting |
|---|---:|---:|---:|
| Signals | 2,970 | 1,979 | 1,979 |
| Mean daily return | +0.41% | +0.72% | **+0.76%** |
| Daily win rate | 55.0% | 59.8% | **59.8%** |
| Cumulative return | +328% | +1,029% | **+1,225%** |
| Max drawdown | -12.1% | **-11.0%** | **-11.0%** |
| Sharpe (annualized, earlier method) | 3.04 | 4.62 | **4.72** |

### Equity curve

The chart below is produced by the current backtest (branch-weighted version), so it matches the README rather than the earlier table above.

![Equity curve, branch-weighted version](equity_curve.png)

### Stop-loss sensitivity

| Stop-loss | Cumulative return | Sharpe (earlier method) | Win rate | Max drawdown |
|---|---:|---:|---:|---:|
| 2% | +84% | 1.85 | 49.9% | -11.7% |
| 3% | +83% | 1.67 | 49.9% | -12.6% |
| 5% | +180% | 2.34 | 52.0% | -11.3% |
| 8% | +257% | 2.64 | 54.4% | -12.1% |
| **10%** | **+338%** | **3.05** | **55.2%** | **-10.3%** |
| No stop | +335% | 3.00 | 55.2% | -13.5% |

A 10% stop was the best setting; tight stops did worst.

---

## 12. Robustness tests

Parameter sensitivity over the strong-stock threshold, volume threshold and maximum positions (27 combinations):

| Result | Range |
|---|---|
| Cumulative return | +114% to +305% |
| Sharpe (earlier method) | 1.41 to 2.38 |
| Win rate | 51% to 55% |
| Max drawdown | -12% to -44% |

**All 27 combinations had positive cumulative returns.**

---

## 13. Limitations and risks

### Data limitations

1. **TPEx index not included:** the market regime uses TAIEX only and ignores the OTC market
2. **Limited branch coverage:** the branch analysis covers only limit-up stocks on weak-market days (2,013 events), a small sample
3. **Margin data limits:** some small stocks may have no short-sale data and are excluded

### Trading risks

1. **Tail risk:** in extreme cases a single trade can lose -39.8% (locked limit-up)
2. **Stop execution risk:** when a strong stock locks at limit-up intraday, the stop order may not fill at the expected price
3. **Short-sale quota:** in live trading the short quota may be used up, so the stock cannot be shorted

### Model risks

1. **The period includes COVID volatility:** 2020 was unusually volatile and may overstate the edge
2. **Overfitting risk:** although the sensitivity tests passed, parameters were still optimized on historical data
3. **Capacity:** mid caps are more liquid, but slippage may be higher at larger size

---

## 14. Conclusion

Across six research topics, the study finds the following short conditions:

```
[Main conditions]
Weak market (bearish)
+ strong stock (today's return in the top 5% of the market)
+ volume spike (volume > 2 × 20-day average)
+ mid cap (market cap in the middle third of the market that day)
+ margin offset trading (OffsetLoanAndShort > 0)
+ not restricted (not a disposition stock, not suspended from day trading)

[Auxiliary condition (weighting)]
+ many branches (branch_count ≥ 719) → double weight
```

### Summary of findings

| Topic | Hypothesis | Result |
|---|---|---|
| Market regime | Shorting works better on weak-market days | ✅ Confirmed, p < 0.0001 |
| Strong stocks next day | Strong stocks tend to reverse | ✅ Holds on weak-market days |
| Volume spike | Heavier selling after chasing on high volume | ✅ Win rate up 4 points |
| Turnover | High turnover means heavy changes of hands | ✅ High-turnover win rate 57.9%, but highly correlated with volume spike, so not used separately |
| Small cap (price proxy) | Small caps reverse more easily | ❌ Conclusion changed with true market cap |
| Mid cap (true market cap) | Mid caps short best | ✅ Smallest drawdown |
| Branch concentration | Scattered retail buying is better to short | ❌ Opposite: concentrated buying earned more |
| Number of branches | Many branches means broad chasing | ✅ Win rate 57.6% |
| Margin offset trading | Shortable and chaotic positioning | ✅ Strongest single signal, win rate 58.1% |
| Intraday shape (upper shadow) | Stocks pushed back after rallying fall more easily | ✅ Win rate 56.3%, but too few signals once added, so not used |

### Final strategy results (earlier backtest version)

| Metric | Value |
|---|---|
| Period | 2020-01-01 to 2024-12-31 |
| Trades | 1,979 |
| Mean daily return | +0.72% |
| Daily win rate | 59.8% |
| Cumulative return | **+1,029%** |
| Max drawdown | -11.0% |
| Sharpe (earlier method, overstated) | 4.62 |

With branch weighting, cumulative return rose to **+1,225%** (Sharpe 4.72 on the earlier method). See the README for current figures.

**Next steps:**
1. Add the TPEx index to the market-regime definition
2. Test an increase in short balance as an extra filter
3. Validate with small live size and observe slippage and stop execution
4. Test holding periods longer than one day

---

## 15. References

- Jegadeesh, N., and Titman, S. (1993). Returns to Buying Winners and Selling Losers. *Journal of Finance*.
- Da, Z., Liu, Q., and Schaumburg, E. (2011). Decomposing Short-Term Return Reversal. *Federal Reserve Bank of New York Staff Report No. 513*.
- Huang, Y. S. (2001). Daily price limits and stock price behavior. *Pacific-Basin Finance Journal*.
- Chen, H. Y. (2023). Revisiting the momentum effect in Taiwan. *Pacific-Basin Finance Journal*.
- Chen, C. (2024). Short-term momentum and reversals, turnover, and a 52-week high indicator. *Pacific-Basin Finance Journal*.
- FinMind Documentation. https://finmind.github.io/
- Taiwan Futures Exchange. https://www.taifex.com.tw/
- Taiwan Stock Exchange - Day Trading. https://www.twse.com.tw/
