import os
from dotenv import load_dotenv
from pathlib import Path

# Загружаем .env файл из корня проекта
env_path = Path(__file__).parent.parent.parent / '.env'
load_dotenv(env_path)

class Config:
    # Telegram
    TELEGRAM_API_ID = int(os.getenv('TELEGRAM_API_ID', 0))
    TELEGRAM_API_HASH = os.getenv('TELEGRAM_API_HASH')
    TELEGRAM_PHONE = os.getenv('TELEGRAM_PHONE')
    TELEGRAM_CHANNEL_ID = os.getenv('TELEGRAM_CHANNEL_ID')
    TELEGRAM_NOTIFICATION_USER = os.getenv('TELEGRAM_NOTIFICATION_USER')
    
    # BingX
    BINGX_API_KEY = os.getenv('BINGX_API_KEY')
    BINGX_SECRET_KEY = os.getenv('BINGX_SECRET_KEY')
    
    # Торговые параметры
    # Торговые параметры
    MARGIN_20X = float(os.getenv('MARGIN_20X', 5))
    MARGIN_10X = float(os.getenv('MARGIN_10X', 10))
    TARGET_VOLUME = float(os.getenv('TARGET_VOLUME', 100))  # Добавь это
    LEVERAGE = int(os.getenv('LEVERAGE', 10))                # Добавь это
    
    @classmethod
    def validate(cls):
        """Проверка наличия всех необходимых переменных"""
        errors = []
        
        if not cls.TELEGRAM_API_ID:
            errors.append("TELEGRAM_API_ID не установлен")
        if not cls.TELEGRAM_API_HASH:
            errors.append("TELEGRAM_API_HASH не установлен")
        if not cls.TELEGRAM_PHONE:
            errors.append("TELEGRAM_PHONE не установлен")
        if not cls.TELEGRAM_CHANNEL_ID:
            errors.append("TELEGRAM_CHANNEL_ID не установлен")
        if not cls.BINGX_API_KEY:
            errors.append("BINGX_API_KEY не установлен")
        if not cls.BINGX_SECRET_KEY:
            errors.append("BINGX_SECRET_KEY не установлен")
            
        return errors
    
    @classmethod
    def display(cls):
        """Отображение текущей конфигурации"""
        print("=" * 50)
        print("ТЕКУЩАЯ КОНФИГУРАЦИЯ")
        print("=" * 50)
        print(f"Telegram API ID: {cls.TELEGRAM_API_ID}")
        print(f"Telegram Phone: {cls.TELEGRAM_PHONE}")
        print(f"Telegram Channel: {cls.TELEGRAM_CHANNEL_ID}")
        print(f"Notification User: {cls.TELEGRAM_NOTIFICATION_USER}")
        print(f"BingX API Key: {'✅' if cls.BINGX_API_KEY else '❌'}")
        print(f"Маржа для 20x: {cls.MARGIN_20X} USDT")
        print(f"Маржа для 10x: {cls.MARGIN_10X} USDT")
        print("=" * 50)