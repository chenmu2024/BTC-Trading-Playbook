"""Freqtrade research adapter. Independent pandas EMA, never live trading."""
import numpy as np
import pandas as pd
from freqtrade.strategy import IStrategy

def indicators(frame,weekly,daily):
    df=frame.copy()
    close_time=df.date+pd.Timedelta(hours=4)
    def hist(values,p):
        fast,slow,signal=p
        dif=values.ewm(span=fast,adjust=False).mean()-values.ewm(span=slow,adjust=False).mean()
        return np.sign(dif-dif.ewm(span=signal,adjust=False).mean()).astype(int)
    daily_mask=(close_time.dt.hour==0)
    weekly_mask=daily_mask&(close_time.dt.dayofweek==0)
    ds=hist(df.loc[daily_mask,'close'],daily)
    ws=hist(df.loc[weekly_mask,'close'],weekly)
    df['daily_cross']=0
    df.loc[daily_mask,'daily_cross']=ds.where(ds.ne(ds.shift(fill_value=0)),0)
    df['week_state']=ws.reindex(df.index).ffill().fillna(0).astype(int)
    return df

class MACDResearchA(IStrategy):
    INTERFACE_VERSION=3
    can_short=True
    timeframe='4h'
    startup_candle_count=2196
    minimal_roi={}
    stoploss=-0.20
    trailing_stop=False
    use_exit_signal=True
    exit_profit_only=False
    process_only_new_candles=True
    position_adjustment_enable=False
    weekly=(12,26,9)
    daily=(12,26,9)
    order_types={'entry':'market','exit':'market','stoploss':'market','stoploss_on_exchange':False}
    def populate_indicators(self,dataframe,metadata):
        return indicators(dataframe,self.weekly,self.daily)
    def populate_entry_trend(self,dataframe,metadata):
        dataframe['enter_long']=((dataframe.daily_cross==1)&(dataframe.week_state==1)).astype(int)
        dataframe['enter_short']=((dataframe.daily_cross==-1)&(dataframe.week_state==-1)).astype(int)
        return dataframe
    def populate_exit_trend(self,dataframe,metadata):
        dataframe['exit_long']=(dataframe.daily_cross==-1).astype(int)
        dataframe['exit_short']=(dataframe.daily_cross==1).astype(int)
        return dataframe
    def leverage(self,pair,current_time,current_rate,proposed_leverage,max_leverage,entry_tag,side,**kwargs):
        return min(5.0,max_leverage)
    def custom_stake_amount(self,pair,current_time,current_rate,proposed_stake,min_stake,max_stake,leverage,entry_tag,side,**kwargs):
        stake=self.wallets.get_total_stake_amount()*0.02
        return min(stake,max_stake) if min_stake is None or stake>=min_stake else 0

class MACDResearchB(MACDResearchA):
    weekly=(8,21,5)
    daily=(9,22,6)
    stoploss=-0.25

class MACDResearchC(MACDResearchB):
    stoploss=-0.15
