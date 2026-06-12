# 台股強勢股隔日反轉做空策略

以台股上市股票為研究樣本，尋找「大盤走弱時，當日爆量上漲股票於隔日反轉」的做空機會。策略在 `t` 日收盤後產生訊號，於 `t+1` 日開盤放空、收盤回補。

> 本專案是量化研究與歷史回測，不構成投資建議。放空可能遇到融券不足、漲停無法回補與實際滑價高於假設等風險。

## 最新回測成果

資料期間為 2020-01-01 至 2024-12-31，實際交易訊號期間為 2020-02-07 至 2024-12-30。以下結果已納入手續費、當沖證交稅、一般滑價與停損規則。

| 指標 | 基礎版本 | 分點加權版本 |
|---|---:|---:|
| 交易筆數 | 1,979 | 1,979 |
| 交易日數 | 366 | 366 |
| 平均每日報酬 | +0.62% | **+0.66%** |
| 日勝率 | 58.47% | **58.47%** |
| 累積報酬 | +756.42% | **+893.33%** |
| 最大回撤 | -11.40% | **-11.68%** |
| 年化 Sharpe | 3.98 | **4.10** |

累積報酬採每日投組報酬複利計算，未計入資金容量、借券費、融券額度與稅務差異，不代表實盤可取得相同績效。

![回測淨值、回撤與每日報酬分布](figures/equity_curve.png)

### 時間切分測試

策略以日曆切分為 2020–2022 與 2023–2024 兩段；這是時間留出測試，不是完整 walk-forward 最佳化。

| 區間 | 交易筆數 | 交易日數 | 累積報酬 | 日勝率 | 最大回撤 | 年化 Sharpe |
|---|---:|---:|---:|---:|---:|---:|
| 2020–2022 | 1,198 | 233 | +387.41% | 59.23% | -11.40% | 4.41 |
| 2023–2024 | 781 | 133 | **+75.71%** | 57.14% | -7.87% | **3.15** |

最新完整數值可直接查看 [`data/processed/backtest_summary.csv`](data/processed/backtest_summary.csv)。

## 策略規則

### 進場條件

1. 加權指數當日報酬低於 -0.3%。
2. 個股當日報酬位於全市場前 5%。
3. 成交量至少為 20 日均量的 2 倍。
4. 當日市值位於全市場中間 1/3。
5. `OffsetLoanAndShort > 0`，當日有資券沖紀錄。
6. 排除處置股與暫停當沖股票。

每日最多選擇 10 檔，依爆量倍數排序。若 `branch_count >= 719`，分點加權版本會給該訊號 2 倍權重。

### 出場與成本

| 項目 | 設定 |
|---|---|
| 進場 | `t+1` 日開盤放空 |
| 一般出場 | `t+1` 日收盤回補 |
| 停損 | 盤中價格達進場價的 110% |
| 鎖漲停處理 | 以漲停價再加 0.5% 強制回補滑價估算 |
| 手續費與當沖稅 | 來回合計 0.21% |
| 一般滑價 | 每筆交易 0.10% |

## 主要研究發現

| 因子 | 結果 |
|---|---|
| 大盤環境 | 弱勢市場做空強勢股的效果顯著優於強勢市場，`p < 0.0001` |
| 爆量 | 爆量條件提高隔日反轉勝率 |
| 市值 | 使用真實每日市值後，中市值組表現最佳 |
| 資券沖 | 有資券沖組的隔日做空勝率明顯較高 |
| 分點數量 | 分點較多可作為加權因子，但資料覆蓋有限 |
| 日內型態 | 上影線有解釋力，但加入策略後樣本下降，因此未採用 |

研究過程與因子分組可參考 [`reports/TW_Short_Strategy_Final_Report_6.md`](reports/TW_Short_Strategy_Final_Report_6.md)。該文件保留研究歷程；最新績效以本 README 與 `backtest_summary.csv` 為準。

## 專案結構

```text
src/
  01_fetch_data.py       # 抓取個股日行情
  02_build_features.py   # 建立報酬、爆量、市值與日內特徵
  03_analysis.py         # 因子分組與統計檢定
  04_backtest.py         # 策略回測、時間切分與圖表輸出
  fetch_market_value.py  # 抓取每日市值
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

大型原始資料與 `all_stock_features.csv` 不納入 Git；其中完整特徵檔約 438 MB，超過 GitHub 一般單檔限制。

## 執行方式

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

建立 `.env`：

```dotenv
FINMIND_TOKEN=your_token
```

目前資料蒐集流程不是完全一鍵化。執行特徵與回測前，`data/raw/` 需備妥：

- `stock_info.csv`
- `all_stocks.csv`
- `taiex.csv`
- `market_value_all.csv`
- `branch_concentration.csv`
- `margin_short_sale.csv`
- `disposition_stocks.csv`
- `day_trading_suspension.csv`

其中個股行情與市值可由以下腳本取得：

```bash
python src/01_fetch_data.py
python src/fetch_market_value.py
```

完成原始資料準備後：

```bash
python src/02_build_features.py
python src/03_analysis.py
MPLBACKEND=Agg python src/04_backtest.py
```

回測會更新績效摘要、交易明細、淨值資料與 `figures/equity_curve.png`。

## 已知限制

1. 僅使用加權指數判斷大盤環境，尚未納入櫃買指數。
2. 分點資料只覆蓋部分樣本，2 倍權重門檻可能有樣本選擇偏誤。
3. 2020 年包含 COVID 高波動行情，可能放大歷史績效。
4. 未模擬融券額度、借券費、流動性容量與漲停排隊成交機率。
5. 參數仍由同一歷史資料研究而來；2023–2024 僅能視為時間留出測試。
6. 現行回測以等權重日報酬計算，尚未建立完整資金與部位管理模型。
