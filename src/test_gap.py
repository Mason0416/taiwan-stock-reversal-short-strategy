import pandas as pd
import numpy as np

# 加權指數跳空
df_taiex = pd.read_csv("data/raw/taiex.csv")
df_taiex["date"] = pd.to_datetime(df_taiex["date"])
df_taiex = df_taiex.sort_values("date")
df_taiex["market_return"] = df_taiex["price"].pct_change()

# 台指期跳空
df_tx = pd.read_csv("data/raw/tx_futures.csv")
df_tx["date"] = pd.to_datetime(df_tx["date"])
df_tx = df_tx.sort_values("date")
df_tx["tx_return"] = df_tx["close"].pct_change()
df_tx["tx_gap"] = (df_tx["open"] - df_tx["close"].shift(1)) / df_tx["close"].shift(1)

print("===== 加權指數日報酬統計 =====")
print(df_taiex["market_return"].describe().round(4))

print("\n===== 台指期日報酬統計 =====")
print(df_tx["tx_return"].describe().round(4))

print("\n===== 台指期跳空幅度統計 =====")
print(df_tx["tx_gap"].describe().round(4))

# 相關性
merged = df_taiex.merge(df_tx, on="date")
corr = merged["market_return"].corr(merged["tx_return"])
print(f"\n加權指數 vs 台指期相關性：{corr:.4f}")
