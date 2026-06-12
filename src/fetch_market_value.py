import pandas as pd
from FinMind.data import DataLoader
from dotenv import load_dotenv
import os
import time

load_dotenv()
token = os.getenv("FINMIND_TOKEN")
dl = DataLoader()
dl.login_by_token(api_token=token)

df_info = pd.read_csv("data/raw/stock_info.csv")
df_tse = df_info[df_info["type"] == "twse"].copy()
df_tse = df_tse[~df_tse["stock_id"].str.contains("[A-Za-z]", regex=True)]
df_tse = df_tse[df_tse["industry_category"] != "ETF"]
df_tse = df_tse[df_tse["stock_id"].str.len() == 4]
stock_list = df_tse["stock_id"].unique().tolist()

print("股票數量：", len(stock_list))

all_results = []
failed = []

for i, stock_id in enumerate(stock_list):
    try:
        mv = dl.taiwan_stock_market_value(
            stock_id=stock_id,
            start_date="2020-01-01",
            end_date="2024-12-31"
        )
        if len(mv) > 0:
            all_results.append(mv[["date", "stock_id", "market_value"]])
        if (i + 1) % 100 == 0:
            print(f"進度：{i+1}/{len(stock_list)}")
    except Exception as e:
        failed.append(stock_id)
    time.sleep(0.3)

df_mv = pd.concat(all_results, ignore_index=True)
df_mv.to_csv("data/raw/market_value_all.csv", index=False)
print("完成！總筆數：", len(df_mv))
print("失敗股票數：", len(failed))
