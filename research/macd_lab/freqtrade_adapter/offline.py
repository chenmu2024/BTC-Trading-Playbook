"""Offline-only Freqtrade backtesting with captured public exchange metadata.
No live commands, no credentials, no network. Only market loading is substituted.
"""
import json
import socket
import sys
from pathlib import Path
from unittest.mock import patch

from freqtrade.enums import RunMode
from freqtrade.exchange import Exchange
from freqtrade.main import main

ROOT=Path(__file__).resolve().parent
PAIR='BTC/USDT:USDT'

def block_network(event,args):
    if event=='socket.getaddrinfo' or (event=='socket.connect' and args[0].family in (socket.AF_INET,socket.AF_INET6)):
        raise RuntimeError('Network prohibited in frozen historical replay')

async def frozen_markets(self,reload=False):
    if self._config.get('runmode')!=RunMode.BACKTEST or not self._config.get('dry_run') or self.name.lower()!='binance':
        raise RuntimeError('Frozen exchange metadata is restricted to Binance historical backtest')
    raw=json.loads((ROOT/'exchange-info.json').read_text())
    symbol=raw['symbol']
    market=self._api_async.parse_market(symbol)
    if market['symbol']!=PAIR or not market['linear'] or not market['swap']:
        raise RuntimeError('Unexpected contract metadata')
    self._api_async.set_markets([market])
    print('FROZEN_MARKET_METADATA',json.dumps({'source':raw['source'],'serverTime':raw['serverTime'],'symbol':market['symbol'],'precision':market['precision'],'limits':market['limits']}),flush=True)

def run():
    args=sys.argv[1:]
    if not args or args[0]!='backtesting':
        raise SystemExit('Only backtesting is permitted')
    sys.addaudithook(block_network)
    with patch.object(Exchange,'_api_reload_markets',frozen_markets):
        main(args)
if __name__=='__main__':run()
