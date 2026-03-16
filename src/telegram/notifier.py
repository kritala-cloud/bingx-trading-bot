import logging

logger = logging.getLogger(__name__)

class TelegramNotifier:
    def __init__(self, client, notification_user_id: int):
        self.client = client
        self.notification_user_id = notification_user_id
        
    async def send_message(self, message: str):
        """Отправить сообщение пользователю"""
        try:
            await self.client.send_message(self.notification_user_id, message)
            logger.info(f"📨 Уведомление отправлено")
        except Exception as e:
            logger.error(f"❌ Ошибка отправки уведомления: {e}")