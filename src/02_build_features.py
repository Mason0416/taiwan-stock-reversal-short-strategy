import pandas as pd
import numpy as np

print("載入資料...")
df_all = pd.read_csv("data/raw/all_stocks.csv")
df_taiex = pd.read_csv("data/raw/taiex.csv")

# 統一型別與日期
df_all["date"] = pd.to_datetime(df_all["date"])
df_taiex["date"] = pd.to_datetime(df_taiex["date"])
df_all["stock_id"] = df_all["stock_id"].astype(str)

# 排序
df_all = df_all.sort_values(["stock_id", "date"]).reset_index(drop=True)

print("計算個股 features...")
# 以每檔股票為單位計算
df_all["stock_return"] = df_all.groupby("stock_id")["close"].pct_change()
df_all["vol_ma20"] = df_all.groupby("stock_id")["Trading_Volume"].transform(
    lambda x: x.rolling(20).mean()
)
df_all["volume_spike"] = df_all["Trading_Volume"] / df_all["vol_ma20"]

# 隔日資料（每檔股票各自 shift）
df_all["next_open"] = df_all.groupby("stock_id")["open"].shift(-1)
df_all["next_close"] = df_all.groupby("stock_id")["close"].shift(-1)
df_all["next_high"] = df_all.groupby("stock_id")["max"].shift(-1)

# 做空報酬
df_all["short_return"] = (df_all["next_open"] - df_all["next_close"]) / df_all["next_open"]
df_all["net_short_return"] = df_all["short_return"] - 0.0021

# 隔日 gap
df_all["gap_return"] = (df_all["next_open"] - df_all["close"]) / df_all["close"]

print("計算大盤環境...")
df_taiex["market_return"] = df_taiex["price"].pct_change()

def classify_market(r):
    if r > 0.003:
        return "bullish"
    elif r < -0.003:
        return "bearish"
    else:
        return "neutral"

df_taiex["market_condition"] = df_taiex["market_return"].apply(classify_market)

# merge 大盤
df_all = df_all.merge(
    df_taiex[["date", "market_return", "market_condition"]],
    on="date", how="left"
)

print("計算強勢股訊號...")
# 每天從全市場找前5%
df_all["return_rank"] = df_all.groupby("date")["stock_return"].rank(pct=True)
df_all["is_strong_stock"] = df_all["return_rank"] >= 0.95


# 載入真實市值資料，計算 size_bucket
print("計算 size_bucket（真實市值）...")
df_mv = pd.read_csv("data/raw/market_value_all.csv")
df_mv["date"] = pd.to_datetime(df_mv["date"])
df_mv["stock_id"] = df_mv["stock_id"].astype(str)
df_all = df_all.merge(df_mv, on=["date", "stock_id"], how="left")

# 計算周轉率
df_all["shares"] = df_all["market_value"] / df_all["close"]
df_all["turnover"] = df_all["Trading_Volume"] / df_all["shares"]

# 日內走勢特徵
df_all["intraday_range"] = (df_all["max"] - df_all["min"]) / df_all["open"]
df_all["upper_shadow"] = (df_all["max"] - df_all["close"]) / df_all["open"]
df_all["lower_shadow"] = (df_all["close"] - df_all["min"]) / df_all["open"]
df_all["open_to_close"] = (df_all["close"] - df_all["open"]) / df_all["open"]

# 每天依市值重新分三組
df_all["size_bucket"] = df_all.groupby("date")["market_value"].transform(
    lambda x: pd.qcut(x.rank(method="first"), q=3, labels=["small", "mid", "large"])
)
print("size_bucket 分布：")
print(df_all["size_bucket"].value_counts())

print("存檔...")
df_all.to_csv("data/processed/all_stock_features.csv", index=False)

print("完成！")
print("總筆數：", len(df_all))
print("強勢股樣本數：", df_all["is_strong_stock"].sum())
print(df_all[df_all["is_strong_stock"] == True][
    ["date", "stock_id", "stock_return", "volume_spike", "market_condition", "net_short_return"]
].head(10))