import asyncio
import os
import aiosqlite
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton
from aiogram.filters import CommandStart, Command, CommandObject

# ================== НАЛАШТУВАННЯ (зі змінних Railway) ==================
BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
DB_PATH = os.getenv("DB_PATH", "users.db")
# =======================================================================

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

BTN_SUB = "✅ Підписатися на оголошення"
BTN_UNSUB = "❌ Відписатися"
BTN_SUPPORT = "🛠 Техпідтримка"

# Хто натиснув «Техпідтримка» і має написати питання
waiting_support = set()


def get_keyboard():
    buttons = [
        [KeyboardButton(text=BTN_SUB)],
        [KeyboardButton(text=BTN_UNSUB)],
        [KeyboardButton(text=BTN_SUPPORT)],
    ]
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY
            )
        """)
        await db.commit()


# ========== /start ==========
@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "Привіт! Це бот оголошень.\n\n"
        "Натисни кнопку нижче, щоб підписатися на нові оголошення.",
        reply_markup=get_keyboard(),
    )


# ========== РОЗСИЛКА /post (тільки для адміна) ==========
@dp.message(Command("post"))
async def new_post(message: Message, command: CommandObject):
    if message.from_user.id != ADMIN_ID:
        return

    text = (command.args or "").strip()
    if not text:
        await message.answer("Напиши текст після команди.\nПриклад:\n/post Продається велосипед")
        return

    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT user_id FROM users") as cursor:
            users = await cursor.fetchall()

    count = 0
    for user in users:
        try:
            await bot.send_message(user[0], f"📢 Нове оголошення:\n\n{text}")
            count += 1
        except Exception:
            pass
        await asyncio.sleep(0.05)  # щоб не впертися в ліміти Telegram

    await message.answer(f"Оголошення розіслано {count} користувачам.")


# ========== ПІДПИСКА ==========
@dp.message(F.text == BTN_SUB)
async def subscribe(message: Message):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (message.from_user.id,))
        await db.commit()
    await message.answer("✅ Ви успішно підписалися!\nТепер ви будете отримувати нові оголошення.")


# ========== ВІДПИСКА ==========
@dp.message(F.text == BTN_UNSUB)
async def unsubscribe(message: Message):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM users WHERE user_id = ?", (message.from_user.id,))
        await db.commit()
    await message.answer("Ви відписалися від розсилки.")


# ========== ТЕХПІДТРИМКА ==========
@dp.message(F.text == BTN_SUPPORT)
async def support(message: Message):
    waiting_support.add(message.from_user.id)
    await message.answer(
        "Напишіть ваше питання наступним повідомленням.\n"
        "Адміністратор отримає його і відповість."
    )


# Повідомлення після натискання «Техпідтримка» йде адміну (має бути останнім обробником)
@dp.message(F.text)
async def send_to_admin(message: Message):
    if message.text.startswith("/"):
        return

    if message.from_user.id not in waiting_support:
        await message.answer(
            "Скористайтеся кнопками нижче 👇",
            reply_markup=get_keyboard(),
        )
        return

    waiting_support.discard(message.from_user.id)

    text = (
        f"📩 Повідомлення в підтримку\n\n"
        f"Від: {message.from_user.full_name}\n"
        f"ID: {message.from_user.id}\n"
        f"Username: @{message.from_user.username}\n\n"
        f"Текст:\n{message.text}"
    )

    await bot.send_message(ADMIN_ID, text)
    await message.answer("✅ Ваше повідомлення надіслано адміністратору.")


# ========== ЗАПУСК ==========
async def main():
    await init_db()
    print("Бот запущено...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
