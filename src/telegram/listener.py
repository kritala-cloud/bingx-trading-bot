import os
import logging
import asyncio
import re
from telethon import TelegramClient, events
from config.settings import Config
from core.trader import Trader
from telegram.notifier import TelegramNotifier

logger = logging.getLogger(__name__)

class TelegramListener:
    def __init__(self):
        self.api_id = Config.TELEGRAM_API_ID
        self.api_hash = Config.TELEGRAM_API_HASH
        self.phone = Config.TELEGRAM_PHONE
        self.channel_id = Config.TELEGRAM_CHANNEL_ID
        self.notification_user = Config.TELEGRAM_NOTIFICATION_USER
        self.session_path = "session/user_session"
        self.client = None
        self.channel = None
        self.last_message_id = 0
        self.running = True
        self.trader = None
        self.notifier = None
        
    async def start(self):
        """Запуск Telegram клиента"""
        logger.info("🔄 Запуск Telegram listener...")
        
        os.makedirs("session", exist_ok=True)
        
        try:
            self.client = TelegramClient(self.session_path, self.api_id, self.api_hash)
            await self.client.start(phone=self.phone)
            
            me = await self.client.get_me()
            logger.info(f"✅ Успешный вход: {me.first_name}")
            
            # Получаем канал
            self.channel = await self.client.get_entity(self.channel_id)
            logger.info(f"📢 Подключен к каналу: {self.channel.title}")
            
            # Определяем ID для уведомлений
            notification_user_id = me.id
            if self.notification_user:
                try:
                    if self.notification_user.startswith('@'):
                        user = await self.client.get_entity(self.notification_user)
                    else:
                        user = await self.client.get_entity(int(self.notification_user))
                    notification_user_id = user.id
                    logger.info(f"📨 Уведомления будут отправляться: {self.notification_user}")
                except Exception as e:
                    logger.error(f"❌ Не удалось найти пользователя {self.notification_user}: {e}")
            
            # Создаем notifier и trader
            self.notifier = TelegramNotifier(self.client, notification_user_id)
            self.trader = Trader(self.notifier)
            
            # Отправляем сообщение о запуске
            await self.notifier.send_message(
                f"🤖 **БОТ ЗАПУЩЕН**\n"
                f"Канал: {self.channel.title}\n"
                f"Объем: {Config.TARGET_VOLUME} USDT\n"
                f"Плечо: {Config.LEVERAGE}x"
            )
            
            # Запускаем прослушивание канала
            asyncio.create_task(self.listen_channel())
            
            logger.info("👂 Начинаем прослушивание канала (каждую секунду)...")
            await self.client.run_until_disconnected()
            
        except Exception as e:
            logger.error(f"❌ Ошибка: {e}")
            raise
    
    async def listen_channel(self):
        """Прослушивание канала - ТОЛЬКО НОВЫЕ СООБЩЕНИЯ"""
        logger.info("🔄 Запуск прослушивания канала...")
        
        # Получаем ID последнего сообщения при старте
        last_messages = await self.client.get_messages(self.channel, limit=1)
        if last_messages:
            self.last_message_id = last_messages[0].id
            logger.info(f"📨 Начинаю с ID: {self.last_message_id}")
        
        while self.running:
            try:
                # Получаем только сообщения новее last_message_id
                messages = await self.client.get_messages(self.channel, min_id=self.last_message_id, limit=5)
                
                for msg in reversed(messages):
                    if msg.id > self.last_message_id and msg.message:
                        logger.info(f"📨 НОВОЕ сообщение ID: {msg.id}")
                        await self.process_message(msg.message)
                        self.last_message_id = msg.id
                
                await asyncio.sleep(1)
                
            except Exception as e:
                logger.error(f"❌ Ошибка при проверке канала: {e}")
                await asyncio.sleep(1)
    
    async def process_message(self, text: str):
        """Обработка сообщения"""
        logger.info(f"📝 Текст: {text[:100]}...")
        
        lines = text.strip().split('\n')
        if not lines:
            return
        
        first_line = lines[0].strip()
        logger.info(f"🔍 Первая строка: {first_line}")
        
        # Определяем сигнал
        signal_type = None
        if first_line.startswith('🟢'):
            signal_type = 'LONG'
        elif first_line.startswith('🔴'):
            signal_type = 'SHORT'
        else:
            logger.info("⏭️ Не сигнал")
            return
        
        # Ищем тикер
        parts = first_line.split()
        symbol = None
        for part in parts:
            if part.startswith('$'):
                raw = part[1:].strip()
                symbol = re.sub(r'[^a-zA-Z0-9]', '', raw)
                break
        
        if not symbol:
            logger.warning("❌ Тикер не найден")
            return
        
        trading_symbol = f"{symbol}-USDT"
        logger.info(f"💰 Сигнал: {signal_type} {trading_symbol}")
        
        # Открываем позицию
        await self.notifier.send_message(f"📊 Получен сигнал {signal_type} для {symbol}")
        await self.trader.open_position(trading_symbol, signal_type)
    
    async def stop(self):
        """Остановка"""
        self.running = False
        if self.trader:
            self.trader.stop_monitoring()
        if self.client:
            await self.client.disconnect()
        logger.info("🔌 Клиент отключен")