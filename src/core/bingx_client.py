import requests
import time
import hashlib
import hmac
import logging
from urllib.parse import urlencode
from config.settings import Config

logger = logging.getLogger(__name__)

class BingxClient:
    def __init__(self):
        self.api_key = Config.BINGX_API_KEY
        self.secret_key = Config.BINGX_SECRET_KEY
        self.base_url = "https://open-api.bingx.com"
        
    def _generate_signature(self, params):
        """Генерация подписи для запроса"""
        sorted_params = dict(sorted(params.items()))
        query_string = '&'.join([f"{k}={v}" for k, v in sorted_params.items()])
        signature = hmac.new(
            self.secret_key.encode('utf-8'),
            query_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        return signature
    
    def _request(self, method, endpoint, params=None):
        """Базовый метод для отправки запросов"""
        if params is None:
            params = {}
        
        params['timestamp'] = int(time.time() * 1000)
        
        sorted_params = dict(sorted(params.items()))
        query_string = '&'.join([f"{k}={v}" for k, v in sorted_params.items()])
        signature = self._generate_signature(params)
        url = f"{self.base_url}{endpoint}?{query_string}&signature={signature}"
        
        headers = {'X-BX-APIKEY': self.api_key}
        
        logger.info(f"🔐 {method} {endpoint}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers)
            else:
                response = requests.post(url, headers=headers)
            
            result = response.json()
            logger.info(f"📨 Ответ: {result}")
            return result
        except Exception as e:
            logger.error(f"❌ Ошибка запроса: {e}")
            return None
    
    def get_balance(self):
        """Получить баланс USDT"""
        endpoint = "/openApi/swap/v2/user/balance"
        return self._request('GET', endpoint, {})
    
    def get_contract_info(self, symbol):
        """Получить информацию о контракте"""
        endpoint = "/openApi/swap/v2/quote/contracts"
        params = {'symbol': symbol.upper()}
        result = self._request('GET', endpoint, params)
        
        if result and result.get('code') == 0 and result.get('data'):
            contract_data = result['data'][0]
            logger.info(f"📄 Данные контракта: {contract_data}")
            return contract_data
        return None
    
    def get_mark_price(self, symbol):
        """Получить текущую цену"""
        endpoint = "/openApi/swap/v2/quote/premiumIndex"
        params = {'symbol': symbol.upper()}
        result = self._request('GET', endpoint, params)
        
        if result and result.get('code') == 0 and result.get('data'):
            price = float(result['data'].get('markPrice', 0))
            logger.info(f"💰 Текущая цена: {price} USDT")
            return price
        return None
    
    def get_last_price(self, symbol):
        """Получить последнюю цену сделки"""
        endpoint = "/openApi/swap/v2/quote/ticker"
        params = {'symbol': symbol.upper()}
        result = self._request('GET', endpoint, params)
        
        if result and result.get('code') == 0 and result.get('data'):
            price = float(result['data'].get('lastPrice', 0))
            logger.info(f"📈 Last цена: {price} USDT")
            return price
        return None
    
    def get_max_leverage(self, symbol):
        """Получить максимальное плечо для монеты"""
        try:
            # Сначала пробуем через информацию о контракте
            contract_data = self.get_contract_info(symbol)
            if contract_data:
                if 'maxLeverage' in contract_data:
                    lev = int(contract_data['maxLeverage'])
                    logger.info(f"📊 Макс. плечо для {symbol}: {lev}x (из maxLeverage)")
                    return lev
                elif 'leverage' in contract_data:
                    lev = int(contract_data['leverage'])
                    logger.info(f"📊 Макс. плечо для {symbol}: {lev}x (из leverage)")
                    return lev
            
            # Если не нашли, пробуем через trade/leverage
            endpoint = "/openApi/swap/v2/trade/leverage"
            params = {'symbol': symbol.upper()}
            result = self._request('GET', endpoint, params)
            
            if result and result.get('code') == 0 and result.get('data'):
                data = result['data']
                if 'maxLongLeverage' in data:
                    lev = int(data['maxLongLeverage'])
                    logger.info(f"📊 Макс. плечо для {symbol}: {lev}x (из maxLongLeverage)")
                    return lev
                elif 'maxShortLeverage' in data:
                    lev = int(data['maxShortLeverage'])
                    logger.info(f"📊 Макс. плечо для {symbol}: {lev}x (из maxShortLeverage)")
                    return lev
                elif 'maxLeverage' in data:
                    lev = int(data['maxLeverage'])
                    logger.info(f"📊 Макс. плечо для {symbol}: {lev}x (из maxLeverage)")
                    return lev
        
        except Exception as e:
            logger.error(f"❌ Ошибка получения макс. плеча: {e}")
        
        logger.warning(f"⚠️ Не удалось определить плечо для {symbol}, ставлю 10x")
        return 10
    
    def set_leverage(self, symbol, leverage):
        """Установить плечо для символа (для Hedge Mode)"""
        endpoint = "/openApi/swap/v2/trade/leverage"
        params = {
            'symbol': symbol.upper(),
            'side': 'SHORT',
            'leverage': str(leverage)
        }
        logger.info(f"⚙️ Устанавливаю плечо {leverage}x для {symbol}")
        result = self._request('POST', endpoint, params)
        
        if result and result.get('code') == 0:
            logger.info(f"✅ Плечо {leverage}x установлено")
        else:
            logger.error(f"❌ Ошибка установки плеча: {result}")
        
        return result
    
    def get_min_quantity(self, symbol):
        """Получить минимальное количество контрактов"""
        contract_data = self.get_contract_info(symbol)
        if contract_data and 'tradeMinQuantity' in contract_data:
            return float(contract_data['tradeMinQuantity'])
        return 1.0
    
    def open_market_order(self, symbol, side, quantity):
        """Открыть рыночный ордер"""
        params = {
            'symbol': symbol.upper(),
            'side': 'SELL' if side.upper() == 'SHORT' else 'BUY',
            'positionSide': side.upper(),
            'type': 'MARKET',
            'quantity': str(quantity)
        }
        return self._request('POST', '/openApi/swap/v2/trade/order', params)
    
    def close_position(self, symbol, side, quantity):
        """Закрыть часть позиции (для Hedge Mode)"""
        close_side = 'SELL' if side.upper() == 'LONG' else 'BUY'
        params = {
            'symbol': symbol.upper(),
            'side': close_side,
            'positionSide': side.upper(),
            'type': 'MARKET',
            'quantity': str(quantity)
            # reduceOnly УДАЛЕН - он не нужен в Hedge Mode
        }
        logger.info(f"🔐 Закрываю {quantity} контрактов {symbol} {side}")
        return self._request('POST', '/openApi/swap/v2/trade/order', params)
    
    def get_position(self, symbol, side):
        """Получить информацию о позиции"""
        endpoint = "/openApi/swap/v2/trade/positionRisk"
        params = {'symbol': symbol.upper()}
        result = self._request('GET', endpoint, params)
        
        if result and result.get('code') == 0 and result.get('data'):
            for pos in result['data']:
                if pos.get('positionSide') == side.upper():
                    return {
                        'quantity': float(pos.get('positionAmt', 0)),
                        'entry_price': float(pos.get('entryPrice', 0)),
                        'unrealized_profit': float(pos.get('unrealizedProfit', 0))
                    }
        return None