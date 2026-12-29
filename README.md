# Taiwan Equity Next-Day Reversal Short Strategy

Research on listed Taiwan stocks: on days when the market is weak, do stocks that rally on heavy volume reverse the next day? The signal is generated after the close on day `t`; the stock is shorted at the open on `t+1` and covered at the close of `t+1`.

> This is quantitative research and a historical backtest, not investment advice. Short selling can face insufficient borrow, an inability to cover at limit-up, and slippage worse than assumed.

## Latest backtest results

Data covers 2020-01-01 to 2024-12-31; signals fire from 2020-02-07 to 2024-12-30. All results are net of brokerage fees, day-trading transaction tax, slippage and the stop-loss rule.

| Metric | Base | Branch-weighted |
|---|---:|---:|
| Trades | 1,979 | 1,979 |
| Days with positions | 366 | 366 |
| Mean daily return (days with positions) | +0.62% | **+0.66%** |
| Daily win rate | 58.47% | **58.47%** |
| Cumulative return | +756.42% | **+893.33%** |
| Max drawdown | -11.40% | **-11.68%** |
| Annualized Sharpe | 2.14 | **2.20** |

Per trade (base version): +0.70% mean net return, 59.4% win rate, and every calendar year from 2020 to 2024 is positive.

The annualized Sharpe uses every trading day in the period (1,214 days for 2020–2024): on days with no signal the strategy is flat and its return is 0. Cumulative return compounds the daily portfolio return. It ignores capacity, borrow fees, short-sale quotas and tax differences, so live results may differ.

![Equity curve (branch-weighted version), drawdown and daily return distribution](figures/equity_curve.png)

### Time split

The sample is split by calendar into 2020–2022 and 2023–2024. This is a time hold-out, not a full walk-forward optimization: the factors were researched on the whole 2020–2024 sample.

| Period | Trades | Days with positions | Cumulative return | Daily win rate | Max drawdown | Annualized Sharpe |
|---|---:|---:|---:|---:|---:|---:|
| 2020–2022 | 1,198 | 233 | +387.41% | 59.23% | -11.40% | 2.43 |
| 2023–2024 | 781 | 133 | **+75.71%** | 57.14% | -7.87% | **1.64** |

Full figures are in [`data/processed/backtest_summary.csv`](data/processed/backtest_summary.csv).

## Strategy rules

### Entry

1. TAIEX return on day `t` is below -0.3%.
2. The stock's return on day `t` is in the top 5% of the market.
3. Volume is at least 2× its 20-day average.
4. Market cap is in the middle third of the market on that day.
5. `OffsetLoanAndShort > 0`: same-day margin offset trading (a margin buy and a short sale in the same stock, netted out that day).
6. Disposition stocks and stocks suspended from day trading are excluded.

At most 10 stocks per day, ranked by volume multiple. In the branch-weighted version, a signal with `branch_count >= 719` gets double weight.

### Exit and costs

| Item | Setting |
|---|---|
| Entry | Short at the `t+1` open |
| Normal exit | Cover at the `t+1` close |
| Stop-loss | Intraday price reaches 110% of the entry price |
| Locked limit-up | Cover at the limit-up price plus 0.5% slippage |
| Fees and day-trading tax | 0.21% round trip |
| Slippage | 0.10% per trade |

## Key findings

| Factor | Result |
|---|---|
| Market regime | Shorting strong stocks works much better on weak-market days than on strong ones (`p < 0.0001`). |
| Volume spike | A volume spike raises the next-day reversal win rate. |
| Market cap | With true daily market cap, the mid-cap group performs best. |
| Margin offset trading | Among weak-market strong stocks, shorts with same-day margin offset trading won 58.1% of the time (mean +0.51%, worst -17.1%) versus 48.0% without (mean -0.20%, worst -39.8%), over 18K+ events. |
| Number of broker branches | More branches works as a weighting factor, but data coverage is limited. |
| Intraday shape | The upper shadow has explanatory power but cuts the sample too much, so it is not used. |

The research process and factor groupings are in [`reports/TW_Short_Strategy_Final_Report_6.md`](reports/TW_Short_Strategy_Final_Report_6.md) (in Chinese). That report keeps the research history; the latest results are this README and `backtest_summary.csv`.

## Repository layout

```text
src/
  01_fetch_data.py       # daily stock prices
  02_build_features.py   # returns, volume spike, market cap, intraday features
  03_analysis.py         # factor groupings and statistical tests
  04_backtest.py         # backtest, time split, charts
  fetch_market_value.py  # daily market cap
data/processed/
  backtest_summary.csv
  equity_curve.csv
  strategy_trades.csv
  strategy_trades_branch.csv
figures/
  equity_curve.png
reports/
  TW_Short_Strategy_Final_Report_6.md
```

Large raw data and `all_stock_features.csv` are not in Git; the full feature file is about 438 MB, above GitHub's normal file-size limit.

## How to run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create `.env`:

```dotenv
FINMIND_TOKEN=your_token
```

Data collection is not fully automated. Before building features and running the backtest, `data/raw/` needs:

- `stock_info.csv`
- `all_stocks.csv`
- `taiex.csv`
- `market_value_all.csv`
- `branch_concentration.csv`
- `margin_short_sale.csv`
- `disposition_stocks.csv`
- `day_trading_suspension.csv`

Stock prices and market cap can be fetched with:

```bash
python src/01_fetch_data.py
python src/fetch_market_value.py
```

Once the raw data is in place:

```bash
python src/02_build_features.py
python src/03_analysis.py
MPLBACKEND=Agg python src/04_backtest.py
```

The backtest updates the summary, trade lists, equity data and `figures/equity_curve.png`.

## Known limitations

1. Only TAIEX is used to define the market regime; the TPEx index is not yet included.
2. Branch data covers only part of the sample, so the double-weight threshold may carry selection bias.
3. 2020 includes the high-volatility COVID period, which may inflate historical results.
4. Short-sale quotas, borrow fees, liquidity capacity and the chance of being filled at limit-up are not modeled.
5. Parameters come from the same historical data; 2023–2024 is only a time hold-out.
6. The backtest uses equal-weight daily returns; there is no full capital and position-sizing model yet.
