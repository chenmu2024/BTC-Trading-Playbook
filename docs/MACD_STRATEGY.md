# MACD Strategy Lab V6.1 — 独立研究模块

状态：RESEARCH_ONLY。此模块不替换 PURE_FIVE_STEP 默认主线，不影响其方向、WAIT 或风险否决。不得自动下单、读取账户密钥或保存私人交易记录。

| 候选 | 周线 | 日线 | 价格止损 |
|---|---|---|---|
| A | 12/26/9 | 12/26/9 | 4% |
| B | 8/21/5 | 9/22/6 | 5% |
| C | 8/21/5 | 9/22/6 | 3% |

以已收盘日线交叉和已收盘周线状态决定候选；下一根4h开盘模拟入场；硬止损或日线反向交叉退出。默认单仓、5倍名义杠杆、2%保证金（名义敞口10%），费用0.05%与滑点0.02%每边。固定风险仓位使用 --risk 0.004 等（价格风险预算，非损失保证）。

## 复算（Python 3.10+，标准库，无密钥）
```sh
python -m unittest discover -s tests -v
python -m research.macd_lab.lab download --start 2019-09-09 --end 2026-12-01
python -m research.macd_lab.lab backtest --preset A --output output/macd/A
python -m research.macd_lab.lab backtest --preset B --output output/macd/B
python -m research.macd_lab.lab backtest --preset C --output output/macd/C
python -m research.macd_lab.lab backtest --preset B --begin 2024-01-01 --stress --output output/macd/B-stress
```

数据来自 Binance BTCUSDT USD-M 公开接口，UTC，结束日期不包含当天。行情与标记价格必须连续对齐，资金费率缺口须拒绝。也可通过 --data 传入同结构本地 JSON，含 trade、mark、funding 原始数组。生成数据及报告默认位于已忽略的 output/。

## 证据与局限
V4/V5 是先前独立会话研究，未在本模块上进行真实全量复算；不要将其收益当成本代码的验收结果。当前测试采用合成行情，真实回归及 Freqtrade 独立交叉验证待完成。标记价触发、成交价OHLC近似退出；压力退出采用不利极值。资金费率在K线边界先结算旧仓位；缺标记价格使用对应标记K线开盘估计，非边界费率和盘中顺序近似。回撤非严格上界。未模拟交易所维持保证金阶梯、全仓强平、订单簿或其他仓位。已反复研究的历史不是新的独立样本。禁止根据这些结果声称实盘盈利。

V6.1 移植调整：复用主仓库离线CI，路径改为 output/macd/，增加UTC日期对齐校验。保留原策略参数及默认五步流程。
