import asyncio
import sys
from pathlib import Path

# Добавляем путь к проекту
sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.logger import setup_logger
from config.settings import Config
from telegram.listener import TelegramListener

logger = setup_logger()

async def main():
    """Основная функция запуска бота"""
    logger.info("=" * 50)
    logger.info("🚀 ЗАПУСК ТОРГОВОГО БОТА")
    logger.info("=" * 50)
    
    # Проверка конфигурации
    errors = Config.validate()
    if errors:
        logger.error("❌ Ошибки конфигурации:")
        for error in errors:
            logger.error(f"   - {error}")
        logger.error("📝 Проверьте файл .env")
        return
    
    Config.display()
    
    # Запускаем Telegram listener
    listener = TelegramListener()
    
    try:
        await listener.start()
    except KeyboardInterrupt:
        logger.info("🛑 Получен сигнал остановки")
    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await listener.stop()
        logger.info("👋 Бот остановлен")

if __name__ == "__main__":
    asyncio.run(main())