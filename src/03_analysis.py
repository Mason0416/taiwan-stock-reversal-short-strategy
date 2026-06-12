import pandas as pd
import numpy as np
from scipy import stats

# ══════════════════════════════════════
# 載入與清理資料
# ══════════════════════════════════════
print("載入資料...")
df = pd.read_csv("data/processed/all_stock_features.csv")
df["date"] = pd.to_datetime(df["date"])
df["stock_id"] = df["stock_id"].astype(str)

df["size_bucket"] = df["size_bucket"].astype(str)
df["size_bucket"] = pd.Categorical(df["size_bucket"], categories=["small", "mid", "large"])

df = df[df["open"] > 0]
df = df[df["next_open"] > 0]
df = df[df["stock_return"] != np.inf]
df = df[df["stock_return"] != -np.inf]
df = df[df["stock_return"].notna()]
df = df[df["short_return"] <= 0.5]
df = df[df["short_return"] >= -0.5]
df["net_short_return"] = df["short_return"] - 0.0021 - 0.001


# 載入分點資料
print("載入分點資料...")
df_branch = pd.read_csv("data/raw/branch_concentration.csv")
df_branch["date"] = pd.to_datetime(df_branch["date"])
df_branch["stock_id"] = df_branch["stock_id"].astype(str)
df = df.merge(df_branch[["date", "stock_id", "branch_count", "top5_concentration"]],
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
df["has_offset"] = (df["OffsetLoanAndShort"] > 0).fillna(False)

# 強勢股
strong = df[df["is_strong_stock"] == True].copy()
print("清理後強勢股總樣本數：", len(strong))

# ══════════════════════════════════════
# 驗證一：大盤環境
# ══════════════════════════════════════
print("\n===== 驗證一：大盤環境 =====")
result1 = strong.groupby("market_condition").agg(
    樣本數=("net_short_return", "count"),
    平均做空報酬=("net_short_return", "mean"),
    勝率=("net_short_return", lambda x: (x > 0).mean()),
    最大虧損=("net_short_return", "min"),
    最大獲利=("net_short_return", "max")
).round(4)
print(result1)

print("\n===== 統計顯著性檢定（bearish vs bullish）=====")
bearish_r = strong[strong["market_condition"] == "bearish"]["net_short_return"].dropna()
bullish_r = strong[strong["market_condition"] == "bullish"]["net_short_return"].dropna()
t_stat, p_value = stats.ttest_ind(bearish_r, bullish_r)
print(f"bearish 平均報酬：{bearish_r.mean():.4f}")
print(f"bullish 平均報酬：{bullish_r.mean():.4f}")
print(f"t-stat：{t_stat:.4f}，p-value：{p_value:.4f}")
print("結論：", "有顯著差異 ✓" if p_value < 0.05 else "沒有顯著差異 ✗")

# ══════════════════════════════════════
# 驗證二：大盤弱 + 爆量
# ══════════════════════════════════════
print("\n===== 驗證二：大盤弱時，爆量是否加強做空效果 =====")
bearish = strong[strong["market_condition"] == "bearish"].copy()
bearish["high_volume"] = bearish["volume_spike"] >= 2
result2 = bearish.groupby("high_volume").agg(
    樣本數=("net_short_return", "count"),
    平均做空報酬=("net_short_return", "mean"),
    勝率=("net_short_return", lambda x: (x > 0).mean()),
).round(4)
print(result2)

# ══════════════════════════════════════
# 驗證三：股本大小
# ══════════════════════════════════════
print("\n===== 驗證三：市值大小的影響（大盤弱環境下）=====")
bearish_size = bearish.groupby("size_bucket", observed=True).agg(
    樣本數=("net_short_return", "count"),
    平均做空報酬=("net_short_return", "mean"),
    勝率=("net_short_return", lambda x: (x > 0).mean()),
).round(4)
print(bearish_size)

# ══════════════════════════════════════
# 驗證四：三條件組合
# ══════════════════════════════════════
print("\n===== 驗證四：大盤弱 + 爆量 + 中市值 =====")
bearish["is_mid"] = bearish["size_bucket"] == "mid"
bearish["combo"] = bearish["high_volume"].astype(str) + "_" + bearish["is_mid"].astype(str)
combo_map = {
    "True_True": "爆量+中市值",
    "True_False": "爆量+非中市值",
    "False_True": "非爆量+中市值",
    "False_False": "非爆量+非中市值",
}
bearish["combo"] = bearish["combo"].map(combo_map)
result4 = bearish.groupby("combo").agg(
    樣本數=("net_short_return", "count"),
    平均做空報酬=("net_short_return", "mean"),
    勝率=("net_short_return", lambda x: (x > 0).mean()),
    最大虧損=("net_short_return", "min"),
).round(4)
print(result4)

# ══════════════════════════════════════
# 驗證五：分點籌碼分析
# ══════════════════════════════════════
print("\n===== 驗證五：分點集中度的影響（大盤弱 + 漲停股）=====")
df["is_limit_up"] = df["stock_return"] >= 0.095
target_branch = df[
    (df["market_condition"] == "bearish") &
    (df["is_limit_up"] == True) &
    (df["branch_count"].notna())
].copy()

print("分析樣本數：", len(target_branch))

target_branch["concentration_bucket"] = pd.qcut(
    target_branch["top5_concentration"], q=3, labels=["low", "mid", "high"]
)
result5a = target_branch.groupby("concentration_bucket", observed=True).agg(
    樣本數=("net_short_return", "count"),
    平均做空報酬=("net_short_return", "mean"),
    勝率=("net_short_return", lambda x: (x > 0).mean()),
    最大虧損=("net_short_return", "min"),
).round(4)
print("\n分點集中度：")
print(result5a)

target_branch["branch_bucket"] = pd.qcut(
    target_branch["branch_count"], q=3, labels=["few", "mid", "many"]
)
result5b = target_branch.groupby("branch_bucket", observed=True).agg(
    樣本數=("net_short_return", "count"),
    平均做空報酬=("net_short_return", "mean"),
    勝率=("net_short_return", lambda x: (x > 0).mean()),
).round(4)
print("\n分點數量：")
print(result5b)

# ══════════════════════════════════════
# 驗證六：資券沖分析
# ══════════════════════════════════════
print("\n===== 驗證六：資券沖的影響（大盤弱 + 強勢股）=====")
bearish_margin = strong[strong["market_condition"] == "bearish"].copy()
bearish_margin["has_offset"] = bearish_margin["has_offset"].fillna(False)

result6a = bearish_margin.groupby("has_offset").agg(
    樣本數=("net_short_return", "count"),
    平均做空報酬=("net_short_return", "mean"),
    勝率=("net_short_return", lambda x: (x > 0).mean()),
    最大虧損=("net_short_return", "min"),
).round(4)
print("\n有無資券沖：")
print(result6a)

# 融券餘額增減
bearish_margin["short_increasing"] = bearish_margin["ShortSaleTodayBalance"] > \
    bearish_margin.groupby("stock_id")["ShortSaleTodayBalance"].shift(1)
result6b = bearish_margin.groupby("short_increasing").agg(
    樣本數=("net_short_return", "count"),
    平均做空報酬=("net_short_return", "mean"),
    勝率=("net_short_return", lambda x: (x > 0).mean()),
).round(4)
print("\n融券餘額增減：")
print(result6b)

print("\n===== 分析完成 =====")

# ══════════════════════════════════════
# 驗證七：日內走勢分析
# ══════════════════════════════════════
print("\n===== 驗證七：日內走勢的影響（大盤弱 + 強勢股）=====")

bearish_intraday = strong[strong["market_condition"] == "bearish"].copy()
bearish_intraday["intraday_range"] = (bearish_intraday["max"] - bearish_intraday["min"]) / bearish_intraday["open"]
bearish_intraday["upper_shadow"] = (bearish_intraday["max"] - bearish_intraday["close"]) / bearish_intraday["open"]
bearish_intraday["open_to_close"] = (bearish_intraday["close"] - bearish_intraday["open"]) / bearish_intraday["open"]

# 上影線分組
bearish_intraday["upper_shadow_bucket"] = pd.qcut(
    bearish_intraday["upper_shadow"], q=3, labels=["low", "mid", "high"]
)
result7a = bearish_intraday.groupby("upper_shadow_bucket", observed=True).agg(
    樣本數=("net_short_return", "count"),
    平均做空報酬=("net_short_return", "mean"),
    勝率=("net_short_return", lambda x: (x > 0).mean()),
    最大虧損=("net_short_return", "min")
).round(4)
print("\n上影線長度：")
print(result7a)

# 日內波動幅度分組
bearish_intraday["range_bucket"] = pd.qcut(
    bearish_intraday["intraday_range"], q=3, labels=["low", "mid", "high"]
)
result7b = bearish_intraday.groupby("range_bucket", observed=True).agg(
    樣本數=("net_short_return", "count"),
    平均做空報酬=("net_short_return", "mean"),
    勝率=("net_short_return", lambda x: (x > 0).mean()),
).round(4)
print("\n日內波動幅度：")
print(result7b)

# 開盤到收盤幅度分組
bearish_intraday["o2c_bucket"] = pd.qcut(
    bearish_intraday["open_to_close"], q=3, labels=["weak", "mid", "strong"]
)
result7c = bearish_intraday.groupby("o2c_bucket", observed=True).agg(
    樣本數=("net_short_return", "count"),
    平均做空報酬=("net_short_return", "mean"),
    勝率=("net_short_return", lambda x: (x > 0).mean()),
).round(4)
print("\n開盤到收盤幅度：")
print(result7c)

print("\n===== 分析完成 =====")
