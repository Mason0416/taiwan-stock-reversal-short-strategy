import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib
matplotlib.rcParams["font.family"] = "DejaVu Sans"

# ══════════════════════════════════════
# 參數設定
# ══════════════════════════════════════
STRONG_PCT            = 0.05
VOLUME_THRESHOLD      = 2.0
MAX_POSITIONS         = 10
ROUND_TRIP_COST       = 0.0021
SLIPPAGE              = 0.001
STOP_LOSS_RATE        = 0.10
FORCED_COVER_SLIPPAGE = 0.005

# ══════════════════════════════════════
# 載入與清理資料
# ══════════════════════════════════════
print("載入資料...")
df = pd.read_csv("data/processed/all_stock_features.csv")
df["date"] = pd.to_datetime(df["date"])
df["stock_id"] = df["stock_id"].astype(str)

df = df[df["open"] > 0]
df = df[df["next_open"] > 0]
df = df[df["stock_return"] != np.inf]
df = df[df["stock_return"] != -np.inf]
df = df[df["stock_return"].notna()]
df = df[df["short_return"] <= 0.5]
df = df[df["short_return"] >= -0.5]
# 每天計算周轉率排名
df["turnover_rank"] = df.groupby("date")["turnover"].rank(pct=True)

# ══════════════════════════════════════
# 建立黑名單
# ══════════════════════════════════════
print("建立當沖限制黑名單...")

df_suspension = pd.read_csv("data/raw/day_trading_suspension.csv")
df_disp = pd.read_csv("data/raw/disposition_stocks.csv")

df_suspension["date"] = pd.to_datetime(df_suspension["date"])
df_suspension["end_date"] = pd.to_datetime(df_suspension["end_date"])
df_disp["period_start"] = pd.to_datetime(df_disp["period_start"])
df_disp["period_end"] = pd.to_datetime(df_disp["period_end"])
df_suspension["stock_id"] = df_suspension["stock_id"].astype(str)
df_disp["stock_id"] = df_disp["stock_id"].astype(str)

def expand_to_daily(df, start_col, end_col):
    rows = []
    for _, row in df.iterrows():
        dates = pd.date_range(row[start_col], row[end_col])
        for d in dates:
            rows.append({"date": d, "stock_id": row["stock_id"]})
    return pd.DataFrame(rows).drop_duplicates()

print("展開暫停當沖名單...")
suspension_daily = expand_to_daily(df_suspension, "date", "end_date")
print("展開處置股名單...")
disp_daily = expand_to_daily(df_disp, "period_start", "period_end")

blacklist = pd.concat([suspension_daily, disp_daily]).drop_duplicates()
blacklist["is_restricted"] = True
print("黑名單總筆數：", len(blacklist))

df = df.merge(blacklist, on=["date", "stock_id"], how="left")
df["is_restricted"] = df["is_restricted"].fillna(False).astype(bool)

print("受限股票筆數：", df["is_restricted"].sum())
print("未受限股票筆數：", (~df["is_restricted"]).sum())

# ══════════════════════════════════════
# 停損計算函數
# ══════════════════════════════════════
def calc_net_return(row):
    entry = row["next_open"]
    if entry <= 0 or pd.isna(entry):
        return np.nan

    stop_price = entry * (1 + STOP_LOSS_RATE)
    limit_up_price = row["close"] * 1.1
    next_high = row["next_high"]
    next_close = row["next_close"]

    hit_stop = next_high >= stop_price
    locked_limit_up = (next_high >= limit_up_price) and (next_close >= limit_up_price)

    if hit_stop and locked_limit_up:
        exit_price = limit_up_price * (1 + FORCED_COVER_SLIPPAGE)
    elif hit_stop:
        exit_price = stop_price
    else:
        exit_price = next_close

    raw = (entry - exit_price) / entry
    return raw - ROUND_TRIP_COST - SLIPPAGE


# 每天計算上影線排名
df["upper_shadow_rank"] = df.groupby("date")["upper_shadow"].rank(pct=True)
# ══════════════════════════════════════
# 回測函數
# ══════════════════════════════════════
def run_backtest(df, strong_pct, volume_threshold, max_positions,
                 use_branch=False, branch_threshold=719,
                 use_margin=False, verbose=False):
    df = df.copy()
    df["return_rank"] = df.groupby("date")["stock_return"].rank(pct=True)
    df["is_strong"] = df["return_rank"] >= (1 - strong_pct)

    signal = df[
        (df["market_condition"] == "bearish") &
        (df["is_strong"] == True) &
        (df["volume_spike"] >= volume_threshold) &
        (df["size_bucket"] == "mid") &
        (df["is_restricted"] == False) &
        (df["has_offset"] == True)
    ].copy()

    if use_margin and "has_offset" in signal.columns:
        signal = signal[signal["has_offset"] == True]
        if verbose:
            print(f"加入資券沖條件後剩餘：{len(signal)} 筆")

    # 輔助條件：分點數量
    # 不要過濾，只加權重
    if use_branch and "branch_count" in signal.columns:
        signal["weight"] = signal["branch_count"].apply(
            lambda x: 2.0 if pd.notna(x) and x >= branch_threshold else 1.0
        )
        if verbose:
            branch_count = (signal["branch_count"] >= branch_threshold).sum()
            print(f"符合分點條件（加碼）：{branch_count} 筆")
    else:
        signal["weight"] = 1.0
    if len(signal) == 0:
        return None, None

    signal["net_return"] = signal.apply(calc_net_return, axis=1)
    signal = signal[signal["net_return"].notna()]
    signal = signal.sort_values(["date", "volume_spike"], ascending=[True, False])
    signal["rank"] = signal.groupby("date").cumcount() + 1
    signal = signal[signal["rank"] <= max_positions]

    # 分點加碼：符合分點條件的訊號權重 x2
    if use_branch and "branch_count" in signal.columns:
        signal["weight"] = signal["branch_count"].apply(
            lambda x: 2.0 if pd.notna(x) and x >= branch_threshold else 1.0
        )
    else:
        signal["weight"] = 1.0

    # 加權平均報酬
    daily = signal.groupby("date").apply(
        lambda x: (x["net_return"] * x["weight"]).sum() / x["weight"].sum()
    )
    cumret = (1 + daily).cumprod()
    # Sharpe 以全部交易日計算：沒有訊號的日子空手，報酬為 0
    all_dates = pd.Index(sorted(df["date"].unique()))
    daily_all = daily.reindex(all_dates, fill_value=0.0)
    sharpe = daily_all.mean() / daily_all.std() * (252 ** 0.5)
    winrate = (daily > 0).mean()
    maxdd = (cumret / cumret.cummax() - 1).min()

    if verbose:
        print(f"\n總訊號數：{len(signal)}")
        print(f"交易天數：{len(daily)}")
        print(f"每日平均報酬：{daily.mean():.4f}")
        print(f"勝率（天）：{winrate:.4f}")
        print(f"累積報酬：{cumret.iloc[-1] - 1:.4f}")
        print(f"最大回撤：{maxdd:.4f}")
        print(f"Sharpe（年化，含無交易日）：{sharpe:.4f}")

    return signal, daily

# 載入分點資料
print("載入分點資料...")
df_branch = pd.read_csv("data/raw/branch_concentration.csv")
df_branch["date"] = pd.to_datetime(df_branch["date"])
df_branch["stock_id"] = df_branch["stock_id"].astype(str)
df = df.merge(df_branch[["date", "stock_id", "branch_count"]],
              on=["date", "stock_id"], how="left")

# 載入融券資料
print("載入融券資料...")
df_margin = pd.read_csv("data/raw/margin_short_sale.csv")
df_margin["date"] = pd.to_datetime(df_margin["date"])
df_margin["stock_id"] = df_margin["stock_id"].astype(str)
df = df.merge(
    df_margin[["date", "stock_id", "OffsetLoanAndShort", "ShortSaleTodayBalance"]],
    on=["date", "stock_id"], how="left"
)
df["has_offset"] = df["OffsetLoanAndShort"] > 0
df["has_offset"] = df["has_offset"].fillna(False)


# 主策略回測
print("\n===== 主策略回測（不含分點條件）=====")
signal_trades, daily = run_backtest(
    df, STRONG_PCT, VOLUME_THRESHOLD, MAX_POSITIONS, verbose=True
)

# 含分點條件回測
print("\n===== 含分點條件回測 =====")
signal_trades_branch, daily_branch = run_backtest(
    df, STRONG_PCT, VOLUME_THRESHOLD, MAX_POSITIONS,
    use_branch=True, branch_threshold=719, verbose=True
)




# 用含分點加碼的 daily 畫圖
daily_df = daily_branch.reset_index()
daily_df.columns = ["date", "daily_return"]
daily_df["cumulative"] = (1 + daily_df["daily_return"]).cumprod()
daily_df["peak"] = daily_df["cumulative"].cummax()
daily_df["drawdown"] = (daily_df["cumulative"] - daily_df["peak"]) / daily_df["peak"]

daily_df.to_csv("data/processed/equity_curve.csv", index=False)
signal_trades.to_csv("data/processed/strategy_trades.csv", index=False)
signal_trades_branch.to_csv("data/processed/strategy_trades_branch.csv", index=False)
print("交易明細已存到 data/processed/strategy_trades.csv，共", len(signal_trades), "筆")

# ══════════════════════════════════════
# 圖表輸出
# ══════════════════════════════════════
print("\n===== 輸出圖表 =====")
fig, axes = plt.subplots(3, 1, figsize=(12, 10))

axes[0].plot(daily_df["date"], daily_df["cumulative"], color="steelblue")
axes[0].set_title("Cumulative return (branch-weighted version)")
axes[0].set_ylabel("Growth of 1")
axes[0].axhline(y=1, color="gray", linestyle="--", alpha=0.5)

axes[1].fill_between(daily_df["date"], daily_df["drawdown"], 0, color="red", alpha=0.4)
axes[1].set_title("Drawdown")
axes[1].set_ylabel("Drawdown")

axes[2].hist(daily_df["daily_return"], bins=50, color="steelblue", alpha=0.7)
axes[2].set_title("Distribution of daily returns (days with positions)")
axes[2].set_ylabel("Number of days")
axes[2].axvline(x=0, color="red", linestyle="--")

plt.tight_layout()
plt.savefig("figures/equity_curve.png", dpi=150)
plt.close(fig)
print("圖表已存到 figures/equity_curve.png")



# ══════════════════════════════════════
# Out-of-sample 測試
# ══════════════════════════════════════
print("\n===== Out-of-sample 測試 =====")

# 訓練集：2020～2022
# 測試集：2023～2024

df["date"] = pd.to_datetime(df["date"])

train = df[df["date"] < "2023-01-01"].copy()
test = df[df["date"] >= "2023-01-01"].copy()

print("訓練集期間：", train["date"].min(), "~", train["date"].max())
print("測試集期間：", test["date"].min(), "~", test["date"].max())

print("\n--- 訓練集績效 ---")
train_signal, train_daily = run_backtest(
    train, STRONG_PCT, VOLUME_THRESHOLD, MAX_POSITIONS, verbose=True
)

print("\n--- 測試集績效（Out-of-sample）---")
test_signal, test_daily = run_backtest(
    test, STRONG_PCT, VOLUME_THRESHOLD, MAX_POSITIONS, verbose=True
)


def summarize_result(name, signal, returns, calendar):
    cumulative = (1 + returns).cumprod()
    # Sharpe 以全部交易日計算：沒有訊號的日子空手，報酬為 0
    returns_all = returns.reindex(pd.Index(sorted(calendar.unique())), fill_value=0.0)
    return {
        "strategy": name,
        "trades": len(signal),
        "trading_days": len(returns),
        "mean_daily_return": returns.mean(),
        "daily_win_rate": (returns > 0).mean(),
        "cumulative_return": cumulative.iloc[-1] - 1,
        "max_drawdown": (cumulative / cumulative.cummax() - 1).min(),
        "calendar_days": len(returns_all),
        "annualized_sharpe": returns_all.mean() / returns_all.std() * (252 ** 0.5),
    }


summary = pd.DataFrame([
    summarize_result("full_base", signal_trades, daily, df["date"]),
    summarize_result("full_branch_weighted", signal_trades_branch, daily_branch, df["date"]),
    summarize_result("train_2020_2022", train_signal, train_daily, train["date"]),
    summarize_result("test_2023_2024", test_signal, test_daily, test["date"]),
])
summary.to_csv("data/processed/backtest_summary.csv", index=False)
print("績效摘要已存到 data/processed/backtest_summary.csv")
