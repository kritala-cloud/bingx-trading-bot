import logging
import sys
from pathlib import Path

def setup_logger():
    """Настройка логирования"""
    
    # Создаем папку для логов если её нет
    log_dir = Path(__file__).parent.parent.parent / 'logs'
    log_dir.mkdir(exist_ok=True)
    
    # Настройка формата
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Корневой логгер
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    
    # Очищаем старые обработчики
    root_logger.handlers.clear()
    
    # Файловый обработчик
    file_handler = logging.FileHandler(
        log_dir / 'trading_bot.log',
        encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)
    
    # Консольный обработчик
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    # Уменьшаем логи от telethon
    logging.getLogger('telethon').setLevel(logging.WARNING)
    
    logger = logging.getLogger(__name__)
    logger.info("✅ Логирование настроено")
    
    return root_logger

def get_logger(name=None):
    """Получить логгер с указанным именем"""
    return logging.getLogger(name)