import logging
import time
import threading
import asyncio
from core.bingx_client import BingxClient
from config.settings import Config

logger = logging.getLogger(__name__)

class Trader:
    def __init__(self, telegram_notifier=None):
        self.client = BingxClient()
        self.notifier = telegram_notifier
        self.active_positions = {}
        self.monitoring = False
        self.monitor_thread = None
        
    def calculate_spread(self, symbol):
        """Рассчитать спред между справедливой и последней ценой"""
        fair_price = self.client.get_mark_price(symbol)
        last_price = self.client.get_last_price(symbol)
        
        if not fair_price or not last_price:
            return None, None, None
        
        spread = ((fair_price - last_price) / last_price) * 100
        spread_abs = abs(spread)
        
        logger.info(f"📊 Спред для {symbol}: {spread_abs:.2f}%")
        
        return spread, spread_abs, fair_price
    
    def check_entry_conditions(self, symbol, side):
        """Проверить условия для входа - 5% спред"""
        spread, spread_abs, fair_price = self.calculate_spread(symbol)
        
        if spread is None:
            return False, "Не удалось получить цены", None
        
        # Проверка направления
        if side.upper() == 'LONG' and spread <= 0:
            return False, f"Направление не совпадает: спред {spread:.2f}%", None
        if side.upper() == 'SHORT' and spread >= 0:
            return False, f"Направление не совпадает: спред {spread:.2f}%", None
        
        # Проверка спреда (минимум 5%)
        if spread_abs < 5.0:
            return False, f"Спред {spread_abs:.2f}% меньше 5%", None
        
        return True, "OK", fair_price
    
    def get_leverage_and_margin(self, symbol):
        """Определить плечо и маржу - ИЗ .ENV"""
        logger.info(f"📊 Использую плечо {Config.LEVERAGE}x для {symbol}")
        return Config.LEVERAGE, Config.MARGIN_10X
    
    async def open_position(self, symbol, side):
        """Открыть позицию"""
        # Проверяем условия
        can_open, reason, fair_price = self.check_entry_conditions(symbol, side)
        
        if not can_open:
            message = f"❌ {symbol} {side}: {reason}"
            logger.error(message)
            if self.notifier:
                await self.notifier.send_message(message)
            return False
        
        # Получаем плечо и маржу из .env
        leverage, margin = self.get_leverage_and_margin(symbol)
        
        # Открываем на TARGET_VOLUME из .env (100 USDT)
        target_volume = Config.TARGET_VOLUME
        quantity = int(target_volume / fair_price)
        if quantity < 1:
            quantity = 1
            logger.info(f"⚠️ Минимальное количество 1 контракт")
        
        logger.info(f"💰 Открываю на {target_volume} USDT, контрактов: {quantity}")
        
        # Проверяем минимальное количество
        min_qty = self.client.get_min_quantity(symbol)
        if quantity < min_qty:
            quantity = int(min_qty)
            logger.info(f"📊 Увеличено до минимального: {quantity}")
        
        # Устанавливаем плечо
        logger.info(f"⚙️ Устанавливаю плечо {leverage}x для {symbol}")
        self.client.set_leverage(symbol, leverage)
        
        # Проверяем реальное плечо после установки
        time.sleep(1)
        leverage_info = self.client._request('GET', '/openApi/swap/v2/trade/leverage', {'symbol': symbol.upper()})
        if leverage_info and leverage_info.get('code') == 0:
            real_leverage = leverage_info['data'].get('longLeverage', 0)
            logger.info(f"📊 Реальное плечо после установки: {real_leverage}x")
            if real_leverage != leverage:
                logger.warning(f"⚠️ Плечо установлено {real_leverage}x вместо {leverage}x")
        
        logger.info(f"🔄 Открываю {side} {symbol}: {quantity} контрактов")
        if self.notifier:
            await self.notifier.send_message(f"🔄 Открываю {side} {symbol} на {quantity} контрактов...")
            
        result = self.client.open_market_order(symbol, side, quantity)
        
        if result and result.get('code') == 0:
            order_data = result.get('data', {}).get('order', {})
            qty = float(order_data.get('quantity', 0))
            price = float(order_data.get('avgPrice', 0))
            
            self.active_positions[symbol] = {
                'side': side,
                'total_quantity': qty,
                'remaining_quantity': qty,
                'entry_price': price,
                'leverage': leverage,
                'margin': margin,
                'parts_closed': 0
            }
            
            message = (
                f"🚀 **ПОЗИЦИЯ ОТКРЫТА**\n"
                f"Монета: {symbol}\n"
                f"Направление: {side}\n"
                f"Контрактов: {qty:.0f}\n"
                f"Цена: ${price:.6f}\n"
                f"Плечо: {leverage}x\n"
                f"Маржа: {margin} USDT\n"
                f"Объем: {target_volume} USDT"
            )
            logger.info(f"✅ Позиция открыта")
            if self.notifier:
                await self.notifier.send_message(message)
            
            self.start_monitoring()
            return True
        else:
            error_msg = result.get('msg') if result else 'Неизвестная ошибка'
            message = f"❌ Ошибка открытия {symbol} {side}: {error_msg}"
            logger.error(message)
            if self.notifier:
                await self.notifier.send_message(message)
            return False
    
    def close_position_part(self, symbol, side):
        """Закрыть 20% позиции (5 частей)"""
        if symbol not in self.active_positions:
            logger.warning(f"⚠️ Позиция {symbol} не найдена")
            return False
        
        pos = self.active_positions[symbol]
        
        if pos['remaining_quantity'] <= 0:
            logger.warning(f"⚠️ Позиция {symbol} уже закрыта")
            del self.active_positions[symbol]
            return False
        
        # Закрываем 20% (5 частей)
        part_size = int(pos['total_quantity'] / 5)
        if part_size < 1:
            part_size = 1
        
        close_qty = min(part_size, int(pos['remaining_quantity']))
        
        logger.info(f"📉 Закрываю {close_qty} из {pos['remaining_quantity']} контрактов {symbol}")
            
        result = self.client.close_position(symbol, side, close_qty)
        
        if result and result.get('code') == 0:
            pos['remaining_quantity'] -= close_qty
            pos['parts_closed'] += 1
            
            current_price = self.client.get_mark_price(symbol)
            if current_price:
                if side.upper() == 'LONG':
                    profit = (current_price - pos['entry_price']) * close_qty
                else:
                    profit = (pos['entry_price'] - current_price) * close_qty
                logger.info(f"💵 Прибыль по части: ${profit:.2f}")
            
            if pos['remaining_quantity'] <= 0:
                self.close_position_complete(symbol)
            
            return True
        else:
            logger.error(f"❌ Ошибка закрытия: {result}")
            return False
    
    def close_position_complete(self, symbol):
        """Закрыть позицию полностью и отправить отчет"""
        if symbol not in self.active_positions:
            return
        
        pos = self.active_positions[symbol]
        final_price = self.client.get_mark_price(symbol)
        
        if final_price and pos['entry_price']:
            if pos['side'].upper() == 'LONG':
                total_profit = (final_price - pos['entry_price']) * pos['total_quantity']
                profit_percent = ((final_price - pos['entry_price']) / pos['entry_price']) * 100
            else:
                total_profit = (pos['entry_price'] - final_price) * pos['total_quantity']
                profit_percent = ((pos['entry_price'] - final_price) / pos['entry_price']) * 100
        else:
            total_profit = 0
            profit_percent = 0
        
        profit_emoji = "🟢" if total_profit >= 0 else "🔴"
        
        message = (
            f"🔴 **ПОЗИЦИЯ ЗАКРЫТА**\n"
            f"Монета: {symbol}\n"
            f"Направление: {pos['side']}\n"
            f"Контрактов: {pos['total_quantity']:.0f}\n"
            f"Цена входа: ${pos['entry_price']:.6f}\n"
            f"Цена выхода: ${final_price:.6f}\n"
            f"{profit_emoji} P&L: ${total_profit:.2f} ({profit_percent:.2f}%)\n"
            f"Плечо: {pos['leverage']}x\n"
            f"Маржа: {pos['margin']} USDT"
        )
        
        logger.info(f"✅ Позиция полностью закрыта")
        if self.notifier:
            asyncio.create_task(self.notifier.send_message(message))
        
        del self.active_positions[symbol]
    
    def check_close_conditions(self, symbol, side):
        """Проверить условия для закрытия (спред < 1%)"""
        spread, spread_abs, _ = self.calculate_spread(symbol)
        if spread is None:
            return False
        return spread_abs < 1.0  # ИЗМЕНЕНО С 3.0 НА 1.0
    
    def monitor_positions(self):
        """Мониторинг позиций для закрытия"""
        logger.info("🔍 Запуск мониторинга позиций")
        while self.monitoring:
            try:
                for symbol in list(self.active_positions.keys()):
                    pos = self.active_positions[symbol]
                    if self.check_close_conditions(symbol, pos['side']):
                        logger.info(f"⚠️ Условие закрытия для {symbol}")
                        self.close_position_part(symbol, pos['side'])
                time.sleep(1)
            except Exception as e:
                logger.error(f"❌ Ошибка в мониторинге: {e}")
                time.sleep(1)
    
    def start_monitoring(self):
        """Запустить мониторинг"""
        if not self.monitoring:
            self.monitoring = True
            self.monitor_thread = threading.Thread(target=self.monitor_positions, daemon=True)
            self.monitor_thread.start()
            logger.info("✅ Мониторинг запущен")
    
    def stop_monitoring(self):
        """Остановить мониторинг"""
        self.monitoring = False
        logger.info("🛑 Мониторинг остановлен")
    
    def get_spread_info(self, symbol):
        """Получить информацию о спреде (для тестов)"""
        spread, spread_abs, fair_price = self.calculate_spread(symbol)
        last_price = self.client.get_last_price(symbol)
        return {
            'symbol': symbol,
            'fair_price': fair_price,
            'last_price': last_price,
            'spread': spread,
            'spread_abs': spread_abs,
            'max_leverage': Config.LEVERAGE
        }