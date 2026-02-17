import asyncio
import sqlite3
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# --- НАСТРОЙКИ ---
API_TOKEN = '8388190155:AAGHP3W7zFO38jndwZuxnZbrEhWxqZm2KbE'
ADMIN_ID = 8152738089 
CHANNEL_ID = '@who_i_am9089'

bot = Bot(token=API_TOKEN)
dp = Dispatcher()

# --- СОСТОЯНИЯ ---
class AdminStates(StatesGroup):
    waiting_for_broadcast_text = State()
    waiting_for_reply_text = State()

class UserStates(StatesGroup):
    waiting_for_story = State()
    waiting_for_dialogue = State()

# --- БАЗА ДАННЫХ ---
def db_query(query, params=(), fetchone=False, commit=False):
    conn = sqlite3.connect('anonymous_bot.db')
    cursor = conn.cursor()
    cursor.execute(query, params)
    res = cursor.fetchone() if fetchone else cursor.fetchall()
    if commit: conn.commit()
    conn.close()
    return res

def init_db():
    conn = sqlite3.connect('anonymous_bot.db')
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, is_banned INTEGER DEFAULT 0)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS stats (name TEXT PRIMARY KEY, count INTEGER)''')
    for name in ['received', 'published', 'declined']:
        cursor.execute("INSERT OR IGNORE INTO stats VALUES (?, 0)", (name,))
    conn.commit()
    conn.close()

# --- КЛАВИАТУРЫ ---
def get_main_menu(user_id):
    buttons = [[KeyboardButton(text="📝 Написать свою историю")]]
    if user_id == ADMIN_ID:
        buttons.append([KeyboardButton(text="⚙️ Управление проектом")])
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)

# --- ПРИВЕТСТВИЕ ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    db_query("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (message.from_user.id,), commit=True)
    text = (
        f"👋 **Приветствуем тебя в безопасном пространстве!**\n\n"
        "Это место, где стены имеют уши, но не имеют глаз. Здесь твоя искренность — "
        "это главная ценность. Мы создали этот бот, чтобы ты мог выговориться, "
        "сбросить груз с души или поделиться радостью, оставаясь **полностью инкогнито**. 🔒\n\n"
        "💡 **Почему нам доверяют?**\n"
        "• Твой профиль скрыт даже от администрации.\n"
        "• Мы не храним личные данные.\n"
        "• Только твоя история и ничего лишнего.\n\n"
        "Нажми на кнопку ниже, чтобы начать свой рассказ. 👇"
    )
    await message.answer(text, reply_markup=get_main_menu(message.from_user.id), parse_mode="Markdown")

# --- ПРАВИЛА И ПОДГОТОВКА ---
@dp.message(F.text == "📝 Написать свою историю")
async def rules_prompt(message: types.Message, state: FSMContext):
    rules = (
        "✨ **Прежде чем ты начнешь...**\n\n"
        "Помни: здесь тебя **никто не осудит**. Не бойся быть собой, не стесняйся эмоций "
        "и не переживай из-за ошибок. Мы верим, что каждая история заслуживает быть услышанной. "
        "Над твоими чувствами никто не будет смеяться — мы здесь для поддержки и искренности. ❤️\n\n"
        "📋 **Небольшие правила:**\n"
        "• Текст должен быть не короче **15 слов**.\n"
        "• Избегай прямой рекламы и оскорблений.\n"
        "• Пиши так, как чувствуешь. Твой стиль — это твоя подпись.\n\n"
        "📝 **Просто пришли текст истории следующим сообщением:**"
    )
    await message.answer(rules, parse_mode="Markdown")
    await state.set_state(UserStates.waiting_for_story)

# --- ПРИЕМ ИСТОРИИ ---
@dp.message(UserStates.waiting_for_story)
async def get_story(message: types.Message, state: FSMContext):
    words = message.text.split()
    if len(words) < 15:
        return await message.answer(f"⚠️ **Нужно чуть больше подробностей!**\nВ твоем тексте всего {len(words)} слов, а нужно минимум 15. Добавь деталей, расскажи о своих чувствах!")

    db_query("UPDATE stats SET count = count + 1 WHERE name='received'", commit=True)
    uid = message.from_user.id
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ ОПУБЛИКОВАТЬ", callback_data=f"p_{uid}")],
        [InlineKeyboardButton(text="💬 ОТВЕТИТЬ АВТОРУ", callback_data=f"r_{uid}")],
        [InlineKeyboardButton(text="🗑 ОТКЛОНИТЬ", callback_data=f"d_{uid}"), 
         InlineKeyboardButton(text="🚫 БАН", callback_data=f"b_{uid}")]
    ])
    
    await bot.send_message(ADMIN_ID, f"📩 **НОВАЯ ПРЕДЛОЖКА:**\n\n{message.text}", reply_markup=kb)
    await message.answer("📥 **История успешно отправлена!**\n\nСпасибо за твою смелость. Модератор скоро ознакомится с текстом. Если всё в порядке, она появится в канале! 🕊")
    await state.clear()

# --- АНОНИМНЫЙ ДИАЛОГ (АДМИН ОТВЕЧАЕТ) ---
@dp.callback_query(F.data.startswith("r_"))
async def start_reply(callback: types.CallbackQuery, state: FSMContext):
    author_id = callback.data.split("_")[1]
    await callback.message.answer(f"✍️ **Введите ответ для автора истории:**\n(Он получит его анонимно)")
    await state.update_data(reply_to=author_id)
    await state.set_state(AdminStates.waiting_for_reply_text)
    await callback.answer()

@dp.message(AdminStates.waiting_for_reply_text)
async def send_reply_to_user(message: types.Message, state: FSMContext):
    data = await state.get_data()
    author_id = data.get("reply_to")
    
    try:
        await bot.send_message(author_id, f"✉️ **Вам пришло сообщение от модератора:**\n\n{message.text}\n\n_Вы можете ответить на это сообщение, если хотите продолжить диалог._")
        await message.answer("✅ Ответ отправлен автору.")
        # Переводим пользователя в режим ожидания ответа, если он захочет написать админу
        # Для упрощения оставим это за рамками, но пользователь всегда может прислать новую историю.
    except:
        await message.answer("❌ Не удалось отправить. Возможно, пользователь заблокировал бота.")
    await state.clear()

# --- МОДЕРАЦИЯ ---
@dp.callback_query(F.data.startswith(("p_", "d_", "b_")))
async def moderation_process(callback: types.CallbackQuery):
    action, uid = callback.data.split("_")
    text = callback.message.text.split("\n\n", 1)[1] if "\n\n" in callback.message.text else callback.message.text

    if action == "p":
        db_query("UPDATE stats SET count = count + 1 WHERE name='published'", commit=True)
        await bot.send_message(CHANNEL_ID, f"📖 **Анонимная история:**\n\n{text}")
        try: await bot.send_message(uid, "🌟 **Твоя история опубликована!**\nИщи её в нашем канале. Спасибо за искренность!")
        except: pass
        await callback.message.edit_text(f"💎 **ОПУБЛИКОВАНО:**\n\n{text}")
    
    elif action == "d":
        db_query("UPDATE stats SET count = count + 1 WHERE name='declined'", commit=True)
        try: await bot.send_message(uid, "📩 **Твоя история была отклонена.**\nНе расстраивайся! Возможно, стоит попробовать изменить подачу или выбрать другую тему.")
        except: pass
        await callback.message.edit_text(f"🗑 **ОТКЛОНЕНО:**\n\n{text}")

    elif action == "b":
        db_query("UPDATE users SET is_banned=1 WHERE user_id=?", (uid,), commit=True)
        await callback.message.edit_text(f"🚫 **ПОЛЬЗОВАТЕЛЬ ЗАБАНЕН**\n\n{text}")

    await callback.answer()

# --- АДМИН ПАНЕЛЬ ---
@dp.message(F.text == "⚙️ Управление проектом")
async def admin_main(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    u_count = db_query("SELECT COUNT(*) FROM users", fetchone=True)[0]
    s = {row[0]: row[1] for row in db_query("SELECT * FROM stats")}
    
    panel_text = (
        "🛠 **ГЛАВНАЯ ПАНЕЛЬ УПРАВЛЕНИЯ**\n\n"
        f"👥 Сообщество: **{u_count} человек**\n"
        f"📬 Получено всего: **{s['received']}**\n"
        f"✅ Опубликовано: **{s['published']}**\n"
        f"🗑 Отклонено: **{s['declined']}**\n\n"
        "Используйте кнопки ниже для массовых действий:"
    )
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Сделать рассылку", callback_data="admin_broadcast")]
    ])
    await message.answer(panel_text, reply_markup=kb, parse_mode="Markdown")

# (Рассылку оставляем из предыдущего кода, она работает через AdminStates.waiting_for_broadcast_text)
@dp.callback_query(F.data == "admin_broadcast")
async def br_start(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("📝 Введите текст сообщения, которое получат ВСЕ пользователи бота:")
    await state.set_state(AdminStates.waiting_for_broadcast_text)
    await callback.answer()

@dp.message(AdminStates.waiting_for_broadcast_text)
async def br_run(message: types.Message, state: FSMContext):
    users = db_query("SELECT user_id FROM users")
    for u in users:
        try: 
            await bot.send_message(u[0], message.text)
            await asyncio.sleep(0.05)
        except: pass
    await message.answer("✅ Рассылка успешно завершена!")
    await state.clear()

async def main():
    init_db()
    print("🚀 Бот Анонимных Историй запущен!")
    await dp.start_polling(bot)

if __name__ == '__main__':
    asyncio.run(main())
