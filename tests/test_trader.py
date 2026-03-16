import sys
from pathlib import Path
import asyncio
from telethon import TelegramClient

# Добавляем папку src в путь поиска модулей
src_path = Path(__file__).parent.parent / 'src'
sys.path.insert(0, str(src_path))

from utils.logger import setup_logger
from config.settings import Config
from core.trader import Trader
from telegram.notifier import TelegramNotifier

logger = setup_logger()

def print_help():
    """Вывод справки"""
    print("\n" + "=" * 60)
    print("ТЕСТОВЫЙ ТРЕЙДЕР")
    print("=" * 60)
    print("Команды:")
    print("  SPREAD <SYMBOL>         - показать спред (например: SPREAD BTC)")
    print("  OPEN <SYMBOL> <LONG/SHORT> - открыть тестовую позицию")
    print("  CLOSE <SYMBOL>          - начать закрытие позиции частями")
    print("  STATUS <SYMBOL>         - показать статус позиции")
    print("  HELP                     - показать эту справку")
    print("  EXIT                     - выход")
    print("=" * 60)

async def async_main():
    """Асинхронная версия main"""
    # Настраиваем Telegram
    client = TelegramClient('session/test_session', Config.TELEGRAM_API_ID, Config.TELEGRAM_API_HASH)
    await client.start(phone=Config.TELEGRAM_PHONE)
    me = await client.get_me()
    
    # Определяем кому слать уведомления
    if Config.TELEGRAM_NOTIFICATION_USER:
        try:
            if Config.TELEGRAM_NOTIFICATION_USER.startswith('@'):
                user = await client.get_entity(Config.TELEGRAM_NOTIFICATION_USER)
            else:
                user = await client.get_entity(int(Config.TELEGRAM_NOTIFICATION_USER))
            notifier = TelegramNotifier(client, user.id)
            print(f"📨 Уведомления будут отправляться: {Config.TELEGRAM_NOTIFICATION_USER}")
        except Exception as e:
            print(f"❌ Не удалось найти пользователя {Config.TELEGRAM_NOTIFICATION_USER}: {e}")
            notifier = TelegramNotifier(client, me.id)
            print(f"📨 Уведомления будут отправляться вам (ID: {me.id})")
    else:
        notifier = TelegramNotifier(client, me.id)
        print(f"📨 Уведомления будут отправляться вам (ID: {me.id})")
    
    Config.display()
    
    trader = Trader(notifier)
    print_help()
    
    try:
        while True:
            cmd = input("\n> ").strip().upper()
            
            if cmd == "EXIT":
                print("👋 Выход")
                break
            
            elif cmd == "HELP":
                print_help()
            
            elif cmd.startswith("SPREAD "):
                parts = cmd.split()
                if len(parts) < 2:
                    print("❌ Использование: SPREAD <SYMBOL>")
                    continue
                
                symbol = parts[1]
                if not symbol.endswith("-USDT"):
                    symbol = f"{symbol}-USDT"
                
                info = trader.get_spread_info(symbol)
                if info and info['fair_price'] and info['last_price']:
                    print("\n" + "=" * 50)
                    print(f"📊 ИНФОРМАЦИЯ О {info['symbol']}")
                    print("=" * 50)
                    print(f"Fair цена: ${info['fair_price']:.6f}")
                    print(f"Last цена: ${info['last_price']:.6f}")
                    print(f"Спред: {info['spread_abs']:.2f}% ({info['spread']:+.2f}%)")
                    print(f"Макс. плечо: {info['max_leverage']}x")
                    
                    if info['spread_abs'] >= 5.0:
                        print("✅ Спред >= 5% - можно открывать")
                    else:
                        print(f"❌ Спред {info['spread_abs']:.2f}% < 5%")
                    print("=" * 50)
                else:
                    print(f"❌ Не удалось получить данные для {symbol}")
            
            elif cmd.startswith("OPEN "):
                parts = cmd.split()
                if len(parts) < 3:
                    print("❌ Использование: OPEN <SYMBOL> <LONG/SHORT>")
                    continue
                
                symbol = parts[1]
                side = parts[2]
                
                if not symbol.endswith("-USDT"):
                    symbol = f"{symbol}-USDT"
                
                if side not in ["LONG", "SHORT"]:
                    print("❌ Сторона должна быть LONG или SHORT")
                    continue
                
                print(f"\n🔄 Открываю {side} {symbol}...")
                result = trader.open_position(symbol, side)
                
                if result:
                    print("✅ Команда на открытие отправлена")
                else:
                    print("❌ Ошибка открытия")
            
            elif cmd.startswith("CLOSE "):
                parts = cmd.split()
                if len(parts) < 2:
                    print("❌ Использование: CLOSE <SYMBOL>")
                    continue
                
                symbol = parts[1]
                if not symbol.endswith("-USDT"):
                    symbol = f"{symbol}-USDT"
                
                if symbol not in trader.active_positions:
                    print(f"❌ Нет активной позиции для {symbol}")
                    continue
                
                pos = trader.active_positions[symbol]
                print(f"\n🔄 Начинаю закрытие {symbol} {pos['side']}")
                print(f"   Всего контрактов: {pos['total_quantity']:.0f}")
                print(f"   Осталось: {pos['remaining_quantity']:.0f}")
                
                # Запускаем мониторинг если ещё не запущен
                if not trader.monitoring:
                    trader.start_monitoring()
                
                print("✅ Мониторинг запущен, позиция будет закрываться частями")
            
            elif cmd.startswith("STATUS "):
                parts = cmd.split()
                if len(parts) < 2:
                    print("❌ Использование: STATUS <SYMBOL>")
                    continue
                
                symbol = parts[1]
                if not symbol.endswith("-USDT"):
                    symbol = f"{symbol}-USDT"
                
                if symbol in trader.active_positions:
                    pos = trader.active_positions[symbol]
                    print("\n" + "=" * 50)
                    print(f"📊 ПОЗИЦИЯ {symbol}")
                    print("=" * 50)
                    print(f"Направление: {pos['side']}")
                    print(f"Всего контрактов: {pos['total_quantity']:.0f}")
                    print(f"Осталось: {pos['remaining_quantity']:.0f}")
                    print(f"Закрыто частей: {pos['parts_closed']}/10")
                    print(f"Цена входа: ${pos['entry_price']:.6f}")
                    
                    current_price = trader.client.get_mark_price(symbol)
                    if current_price:
                        if pos['side'] == 'LONG':
                            profit = (current_price - pos['entry_price']) * pos['remaining_quantity']
                        else:
                            profit = (pos['entry_price'] - current_price) * pos['remaining_quantity']
                        print(f"Текущая цена: ${current_price:.6f}")
                        print(f"Не реализованная прибыль: ${profit:.2f}")
                    print("=" * 50)
                else:
                    print(f"❌ Нет активной позиции для {symbol}")
            
            else:
                print(f"❌ Неизвестная команда: {cmd}")
                print("Введите HELP для справки")
                
    except KeyboardInterrupt:
        print("\n👋 Выход")
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Закрываем соединение с Telegram
        await client.disconnect()
        print("🔌 Соединение с Telegram закрыто")

def main():
    """Точка входа"""
    asyncio.run(async_main())

if __name__ == "__main__":
    main()