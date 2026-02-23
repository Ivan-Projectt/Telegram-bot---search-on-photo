import os
import asyncio
import base64
import json
import urllib.parse

from aiogram import Bot, Dispatcher, types
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from openai import OpenAI

TELEGRAM_TOKEN = "API_KEY"
OPENAI_API_KEY = "API_KEY"


bot = Bot(token=TELEGRAM_TOKEN)
dp = Dispatcher()
client = OpenAI(api_key=OPENAI_API_KEY)

class FeedbackStates(StatesGroup):
    q1 = State()
    q2 = State()
    q3 = State()
    q4 = State()
    q5 = State()



@dp.message(CommandStart())
async def start(message: types.Message):
    await message.answer(
        "👋Привет!\n\n"
        "Отправь фотографию товара, и я:\n"
        "• определю предмет и модель\n"
        "• подберу ссылки на маркетплейсы"
    )

@dp.callback_query(lambda c: c.data == "feedback_start")
async def start_feedback(callback: types.CallbackQuery, state: FSMContext):
    await state.set_state(FeedbackStates.q1)

    await callback.message.answer(
        "1️⃣ Насколько точно бот определяет товар по фотографии?\n(1–5)"
    )
    await callback.answer()

@dp.message(FeedbackStates.q1)
async def feedback_q1(message: types.Message, state: FSMContext):
    ok = await handle_rating(message, state, "accuracy", FeedbackStates.q2)
    if not ok:
        return

    await message.answer(
        "2️⃣ Насколько удобен интерфейс бота?\n"
        "(1–5 баллов)"
    )


@dp.message(FeedbackStates.q2)
async def feedback_q2(message: types.Message, state: FSMContext):
    ok = await handle_rating(message, state, "ui", FeedbackStates.q3)
    if not ok:
        return

    await message.answer(
        "3️⃣ Насколько полезен бот при поиске товаров?\n"
        "(1–5 баллов)"
    )


@dp.message(FeedbackStates.q3)
async def feedback_q3(message: types.Message, state: FSMContext):
    ok = await handle_rating(message, state, "usefulness", FeedbackStates.q4)
    if not ok:
        return

    await message.answer(
        "4️⃣ Насколько вероятно, что вы порекомендуете бота другим?\n"
        "(1–5 баллов)"
    )


@dp.message(FeedbackStates.q4)
async def feedback_q4(message: types.Message, state: FSMContext):
    ok = await handle_rating(message, state, "recommend", FeedbackStates.q5)
    if not ok:
        return

    await message.answer(
        "5️⃣ Ваши предложения по улучшению бота.\n"
        "Напишите текстом."
    )


@dp.message(FeedbackStates.q5)
async def feedback_q5(message: types.Message, state: FSMContext):

    await state.update_data(comment=message.text)

    data = await state.get_data()
    save_feedback(data, message.from_user.id)

    await message.answer(
        "✅ Спасибо за отзыв!\n\n"
    )

    await state.clear()




async def handle_rating(message: types.Message, state: FSMContext, key: str, next_state):
    if not message.text.isdigit() or not 1 <= int(message.text) <= 5:
        await message.answer("❗ Введите число от 1 до 5")
        return False

    await state.update_data({key: int(message.text)})
    await state.set_state(next_state)
    return True




def save_feedback(data: dict, user_id: int):
    print("ОТЗЫВ ОТ:", user_id)
    print(data)



def save_feedback(data: dict, user_id: int):
    file_name = "feedback.json"

    if not os.path.exists(file_name):
        with open(file_name, "w", encoding="utf-8") as f:
            json.dump([], f)

    with open(file_name, "r", encoding="utf-8") as f:
        feedbacks = json.load(f)

    new_feedback = {
        "user_id": user_id,
        **data
    }

    feedbacks.append(new_feedback)

    with open(file_name, "w", encoding="utf-8") as f:
        json.dump(feedbacks, f, ensure_ascii=False, indent=2)



def normalize_query(text: str) -> str:
    if not text:
        return "товар по фото"

    text = text.lower()
    text = text.replace("\n", " ")
    text = text.replace(".", "")
    text = text.replace(",", "")
    text = text.replace('"', "")
    text = text.strip()

    if len(text) < 3:
        return "товар по фото"

    return text



def analyze_image_deep(image_base64: str) -> str:
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "Ты система анализа товаров по фотографии.\n\n"

                            "Работай строго по этапам.\n\n"

                            "ЭТАП 1 — ВИЗУАЛЬНЫЙ АНАЛИЗ.\n"
                            "Определи ТОЛЬКО то, что реально видно:\n"
                            "- что это за предмет\n"
                            "- цвет или цвета\n"
                            "- форма\n"
                            "- надписи, логотипы, бренды (если есть)\n"
                            "- конструктивные элементы\n\n"

                            "ЭТАП 2 — ЛОГИЧЕСКИЙ ВЫВОД.\n"
                            "На основе визуальных признаков:\n"
                            "- к какому типу товаров относится предмет\n"
                            "- для чего он предназначен\n"
                            "- бренд указывай ТОЛЬКО если он явно виден\n\n"

                            "ЭТАП 3 — ИТОГОВЫЙ ПОИСКОВЫЙ ЗАПРОС.\n"
                            "Сформируй ОДИН поисковый запрос длиной 2–6 слов.\n\n"

                            "ОБЯЗАТЕЛЬНЫЕ ПРАВИЛА:\n"
                            "- ответ должен быть одной строкой\n"
                            "- без переносов строк\n"
                            "- без кавычек\n"
                            "- без предложений\n"
                            "- без слов типа «возможно», «похоже», «не удалось»\n"
                            "- если модель или серия видны — ОБЯЗАТЕЛЬНО укажи их\n"
                            "- если модель не видна — используй тип + бренд + ключевую особенность\n"
                            "- если бренд не виден — тип + ключевая особенность\n"
                            "- запрещено возвращать пустой ответ\n\n"

                            "ПРИМЕРЫ ХОРОШЕГО ОТВЕТА:\n"
                            "Old Spice Wolfthorn дезодорант\n"
                            "logitech g102 проводная мышь\n"
                            "микрофон fifine A6V\n"
                            "строительный уровень пузырьковый\n\n"

                            "Верни ТОЛЬКО итоговый поисковый запрос."
                        )
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{image_base64}"
                        }
                    }
                ]
            }
        ],
        max_completion_tokens=400
    )

    result = response.choices[0].message.content.strip()

    if not result or len(result) < 3:
        return "поиск товара по фото"

    return result


def generate_market_keyboard(query: str) -> InlineKeyboardMarkup:
    encoded = urllib.parse.quote(query)

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🛒 Ozon",
                url=f"https://www.ozon.ru/search/?from_global=true&text={encoded}"
            )
        ],
        [
            InlineKeyboardButton(
                text="🟡 Яндекс Маркет",
                url=f"https://market.yandex.ru/search?text={encoded}&cvredirect=2"
            )
        ],
        [
            InlineKeyboardButton(
                text="🛍 Wildberries",
                url=f"https://www.wildberries.ru/catalog/0/search.aspx?search={encoded}"
            )
        ],
        [
            InlineKeyboardButton(
                text="💬 Оставить своё мнение",
                callback_data="feedback_start"
            )
        ]

    ])

    return keyboard


@dp.message(lambda message: message.photo)
async def handle_photo(message: types.Message):
    await message.answer("🔍 Анализирую изображение... ")

    try:
        photo = message.photo[-1]
        file = await bot.get_file(photo.file_id)
        file_bytes = await bot.download_file(file.file_path)

        image_base64 = base64.b64encode(file_bytes.read()).decode("utf-8")

        raw_result = await asyncio.to_thread(analyze_image_deep, image_base64)
        query = normalize_query(raw_result)

        keyboard = generate_market_keyboard(query)

        await message.answer(
            f"📦 Определено:\n<b>{query}</b>\n\n"
            "Выберите маркетплейс:",
            reply_markup=keyboard,
            parse_mode="HTML"
        )

    except Exception as e:
        await message.answer("❌ Ошибка при обработке изображения.")
        print("ОШИБКА:", e)


async def main():
    print("Успешный запуск")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
