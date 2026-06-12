# Historical exploratory analysis. Use 03_analysis.py for the current
# market-cap definition and published research results.

import pandas as pd
import numpy as np
from scipy import stats

print("載入資料...")
df = pd.read_csv("data/processed/all_stock_features.csv")
df["date"] = pd.to_datetime(df["date"])

# 清理異常值
df = df[df["open"] > 0]
df = df[df["next_open"] > 0]
df = df[df["net_short_return"].notna()]
df = df[df["net_short_return"] != np.inf]
df = df[df["net_short_return"] != -np.inf]

# 清理 stock_return 為 inf 的異常資料
df = df[df["stock_return"] != np.inf]
df = df[df["stock_return"] != -np.inf]
df = df[df["stock_return"].notna()]

# 過濾掉 short_return 極端異常值（超過 50% 或低於 -50%）
df = df[df["short_return"] <= 0.5]
df = df[df["short_return"] >= -0.5]
# 檢查 2248
check = df[df["stock_id"] == "2248"][["date", "open", "close", "next_open", "next_close", "short_return"]].head(20)
print(check)

# 只看強勢股
strong = df[df["is_strong_stock"] == True].copy()
print("清理後強勢股總樣本數：", len(strong))

# ── 驗證一：大盤環境的影響 ──
print("\n===== 驗證一：大盤環境 =====")
result1 = strong.groupby("market_condition").agg(
    樣本數=("net_short_return", "count"),
    平均做空報酬=("net_short_return", "mean"),
    勝率=("net_short_return", lambda x: (x > 0).mean()),
    最大虧損=("net_short_return", "min"),
    最大獲利=("net_short_return", "max")
).round(4)
print(result1)

# ── 驗證二：大盤弱 + 爆量的影響 ──
print("\n===== 驗證二：大盤弱時，爆量是否加強做空效果 =====")
bearish = strong[strong["market_condition"] == "bearish"].copy()
bearish["high_volume"] = bearish["volume_spike"] >= 2
result2 = bearish.groupby("high_volume").agg(
    樣本數=("net_short_return", "count"),
    平均做空報酬=("net_short_return", "mean"),
    勝率=("net_short_return", lambda x: (x > 0).mean()),
).round(4)
print(result2)

# ── t-test ──
print("\n===== 統計顯著性檢定 =====")
bearish_returns = strong[strong["market_condition"] == "bearish"]["net_short_return"].dropna()
bullish_returns = strong[strong["market_condition"] == "bullish"]["net_short_return"].dropna()
t_stat, p_value = stats.ttest_ind(bearish_returns, bullish_returns)
print(f"bearish 平均報酬：{bearish_returns.mean():.4f}")
print(f"bullish 平均報酬：{bullish_returns.mean():.4f}")
print(f"t-stat：{t_stat:.4f}")
print(f"p-value：{p_value:.4f}")
print("結論：", "有顯著差異 ✓" if p_value < 0.05 else "沒有顯著差異 ✗")


# ── 驗證三：用成交金額估算市值分組 ──
print("\n===== 驗證三：市值大小的影響 =====")

# 用每檔股票的平均收盤價當作市值 proxy
# 大型股收盤價通常較高，小型股較低（簡化假設）
price_proxy = df.groupby("stock_id")["close"].median().reset_index()
price_proxy.columns = ["stock_id", "median_close"]

# 分成三組
price_proxy["size_bucket"] = pd.qcut(
    price_proxy["median_close"],
    q=3,
    labels=["small", "mid", "large"]
)

# merge 進強勢股表
strong = strong.merge(price_proxy[["stock_id", "size_bucket"]], on="stock_id", how="left")

# 大盤弱 + 不同股本
bearish_size = strong[strong["market_condition"] == "bearish"].groupby("size_bucket").agg(
    樣本數=("net_short_return", "count"),
    平均做空報酬=("net_short_return", "mean"),
    勝率=("net_short_return", lambda x: (x > 0).mean()),
).round(4)
print(bearish_size)

# ── 驗證四：三個條件組合 ──
print("\n===== 驗證四：大盤弱 + 爆量 + 小股本 =====")

# 確保 size_bucket 在 strong 裡面
bearish_strong = strong[strong["market_condition"] == "bearish"].copy()
bearish_strong["high_volume"] = bearish_strong["volume_spike"] >= 2
bearish_strong["is_small"] = bearish_strong["size_bucket"] == "small"

# 四種組合
bearish_strong["combo"] = (
    bearish_strong["high_volume"].astype(str) + "_" +
    bearish_strong["is_small"].astype(str)
)

combo_map = {
    "True_True": "爆量+小股本",
    "True_False": "爆量+非小股本",
    "False_True": "非爆量+小股本",
    "False_False": "非爆量+非小股本",
}
bearish_strong["combo"] = bearish_strong["combo"].map(combo_map)

result4 = bearish_strong.groupby("combo").agg(
    樣本數=("net_short_return", "count"),
    平均做空報酬=("net_short_return", "mean"),
    勝率=("net_short_return", lambda x: (x > 0).mean()),
    最大虧損=("net_short_return", "min"),
).round(4)

print(result4)

# ── 交易明細 ──
print("\n===== 交易明細：爆量+小股本 =====")
detail = bearish_strong[bearish_strong["combo"] == "爆量+小股本"].copy()
detail = detail.sort_values("net_short_return")

print("\n虧損最大前10筆：")
print(detail[["date", "stock_id", "stock_return", "volume_spike",
              "short_return", "net_short_return"]].head(10).to_string())

print("\n獲利最大前10筆：")
print(detail[["date", "stock_id", "stock_return", "volume_spike",
              "short_return", "net_short_return"]].tail(10).to_string())

print("\n===== 交易明細：非爆量+小股本 =====")
detail2 = bearish_strong[bearish_strong["combo"] == "非爆量+小股本"].copy()
detail2 = detail2.sort_values("net_short_return")

print("\n虧損最大前10筆：")
print(detail2[["date", "stock_id", "stock_return", "volume_spike",
               "short_return", "net_short_return"]].head(10).to_string())

print("\n獲利最大前10筆：")
print(detail2[["date", "stock_id", "stock_return", "volume_spike",
               "short_return", "net_short_return"]].tail(10).to_string())
