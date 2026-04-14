import os
import logging
import asyncio
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)
from telegram.request import HTTPXRequest
from database import (
    init_db, save_find, get_random_find, get_total_count,
    get_cities, get_user_count, save_to_collection,
    get_saved_finds, get_saved_count,
)

logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)

TOKEN = os.environ.get("BOT_TOKEN")

PHOTO, LOCATION, CITY, TYPE = range(4)


async def safe_reply(message, text, **kwargs):
    try:
        return await message.reply_text(text, **kwargs)
    except Exception as e:
        logger.error(f"reply error: {e}")


async def safe_reply_photo(message, photo, **kwargs):
    try:
        return await message.reply_photo(photo=photo, **kwargs)
    except Exception as e:
        logger.error(f"photo error: {e}")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "type walk\n"
        "\n"
        "привет, меня зовут максим, я дизайнер\n"
        "\n"
        "я давно замечаю буквы вокруг - вывески, надписи на стенах,\n"
        "старые таблички - в какой-то момент понял что это исчезает\n"
        "быстрее чем кажется и начал собирать\n"
        "\n"
        "type walk - коллективный архив уличной типографики\n"
        "ты гуляешь, видишь что-то красивое - фоткаешь\n"
        "и добавляешь сюда\n"
        "\n"
        "со временем из этого вырастет приложение\n"
        "и карта шрифтов города, а пока - бот"
    )

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("загрузить находку", callback_data="upload")],
        [InlineKeyboardButton("смотреть находки", callback_data="browse")],
        [InlineKeyboardButton("сохранённые", callback_data="my_saved")],
        [
            InlineKeyboardButton("города", callback_data="cities"),
            InlineKeyboardButton("стата", callback_data="stats"),
        ],
    ])

    if update.callback_query:
        try:
            await update.callback_query.message.edit_text(text, reply_markup=keyboard)
        except Exception:
            await safe_reply(update.callback_query.message, text, reply_markup=keyboard)
    else:
        await safe_reply(update.message, text, reply_markup=keyboard)


async def upload_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await safe_reply(query.message, "давай сохраним находку\n\nотправь фото")
    return PHOTO


async def receive_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    photo = update.message.photo[-1]
    context.user_data["photo_id"] = photo.file_id

    location_button = KeyboardButton("отправить геолокацию", request_location=True)
    skip_button = KeyboardButton("пропустить")
    keyboard = ReplyKeyboardMarkup(
        [[location_button], [skip_button]],
        resize_keyboard=True,
        one_time_keyboard=True
    )

    await safe_reply(
        update.message,
        "принял\n\nотправь геолокацию или нажми пропустить",
        reply_markup=keyboard
    )
    return LOCATION


async def receive_location(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.location:
        context.user_data["latitude"] = update.message.location.latitude
        context.user_data["longitude"] = update.message.location.longitude
    else:
        context.user_data["latitude"] = None
        context.user_data["longitude"] = None

    await safe_reply(update.message, "какой город?", reply_markup=ReplyKeyboardRemove())
    return CITY


async def receive_city(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["city"] = update.message.text.strip().lower()

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("логотип", callback_data="type_логотип"),
            InlineKeyboardButton("знак", callback_data="type_знак"),
        ],
        [
            InlineKeyboardButton("от руки", callback_data="type_от руки"),
            InlineKeyboardButton("вывеска", callback_data="type_вывеска"),
        ],
        [
            InlineKeyboardButton("на бумаге", callback_data="type_на бумаге"),
        ],
    ])

    await safe_reply(update.message, "что это по типу?", reply_markup=keyboard)
    return TYPE


async def receive_type(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    find_type = query.data.replace("type_", "")
    data = context.user_data

    find_id = await save_find(
        user_id=query.from_user.id,
        username=query.from_user.username or "-",
        photo_id=data["photo_id"],
        latitude=data.get("latitude"),
        longitude=data.get("longitude"),
        city=data.get("city", "-"),
        find_type=find_type,
    )

    total = await get_total_count()

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("загрузить ещё", callback_data="upload")],
        [InlineKeyboardButton("на главную", callback_data="home")],
    ])

    await safe_reply(
        query.message,
        f"сохранил, находка #{find_id}\n"
        f"\n"
        f"город - {data.get('city', '-')}\n"
        f"тип - {find_type}\n"
        f"\n"
        f"в архиве уже {total}, спасибо",
        reply_markup=keyboard
    )

    context.user_data.clear()
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await safe_reply(update.message, "ок, отменил", reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END


async def browse(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    find = await get_random_find()

    if not find:
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("загрузить первую", callback_data="upload")],
            [InlineKeyboardButton("на главную", callback_data="home")],
        ])
        await safe_reply(
            query.message,
            "пока пусто\n\nбудь первым - загрузи находку",
            reply_markup=keyboard
        )
        return

    find_id, user_id, username, photo_id, lat, lon, city, find_type, caption, created = find

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("ещё", callback_data="browse"),
            InlineKeyboardButton("сохранить", callback_data=f"save_{find_id}"),
        ],
        [InlineKeyboardButton("на главную", callback_data="home")],
    ])

    author_text = f"@{username}" if username and username != "-" else "аноним"

    await safe_reply_photo(
        query.message,
        photo_id,
        caption=(
            f"#{find_id}\n"
            f"\n"
            f"город - {city or '-'}\n"
            f"тип - {find_type or '-'}\n"
            f"от {author_text}"
        ),
        reply_markup=keyboard
    )


async def save_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    find_id = int(query.data.replace("save_", ""))
    user_id = query.from_user.id

    result = await save_to_collection(user_id, find_id)
    if result:
        await query.answer("сохранил")
    else:
        await query.answer("уже сохранено")


async def my_saved(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    finds = await get_saved_finds(user_id)

    if not finds:
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("смотреть находки", callback_data="browse")],
            [InlineKeyboardButton("на главную", callback_data="home")],
        ])
        await safe_reply(
            query.message,
            "у тебя пока нет сохранённых\n\nлистай находки и жми сохранить",
            reply_markup=keyboard
        )
        return

    context.user_data["saved_list"] = finds
    context.user_data["saved_index"] = 0
    await show_saved_item(query.message, context)


async def show_saved_item(message, context):
    finds = context.user_data.get("saved_list", [])
    index = context.user_data.get("saved_index", 0)

    if not finds or index >= len(finds):
        return

    find = finds[index]
    find_id, f_user_id, username, photo_id, lat, lon, city, find_type, caption, created = find

    total_saved = len(finds)

    buttons = []
    nav_row = []
    if index > 0:
        nav_row.append(InlineKeyboardButton("назад", callback_data="saved_prev"))
    if index < total_saved - 1:
        nav_row.append(InlineKeyboardButton("дальше", callback_data="saved_next"))
    if nav_row:
        buttons.append(nav_row)
    buttons.append([InlineKeyboardButton("на главную", callback_data="home")])

    keyboard = InlineKeyboardMarkup(buttons)
    author_text = f"@{username}" if username and username != "-" else "аноним"

    await safe_reply_photo(
        message,
        photo_id,
        caption=(
            f"#{find_id} - {index + 1}/{total_saved}\n"
            f"\n"
            f"город - {city or '-'}\n"
            f"тип - {find_type or '-'}\n"
            f"от {author_text}"
        ),
        reply_markup=keyboard
    )


async def saved_nav(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "saved_next":
        context.user_data["saved_index"] = context.user_data.get("saved_index", 0) + 1
    elif query.data == "saved_prev":
        context.user_data["saved_index"] = max(0, context.user_data.get("saved_index", 0) - 1)

    await show_saved_item(query.message, context)


async def cities_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    city_list = await get_cities()

    if not city_list:
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("на главную", callback_data="home")],
        ])
        try:
            await query.message.edit_text(
                "городов пока нет\n\nзагрузи первую находку",
                reply_markup=keyboard
            )
        except Exception:
            await safe_reply(query.message, "городов пока нет", reply_markup=keyboard)
        return

    lines = [f"{city} - {count}" for city, count in city_list[:15]]

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("на главную", callback_data="home")],
    ])

    try:
        await query.message.edit_text(
            "география\n\n" + "\n".join(lines),
            reply_markup=keyboard
        )
    except Exception:
        await safe_reply(query.message, "география\n\n" + "\n".join(lines), reply_markup=keyboard)


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    total = await get_total_count()
    users = await get_user_count()
    city_list = await get_cities()

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("на главную", callback_data="home")],
    ])

    text = (
        f"архив type walk\n"
        f"\n"
        f"находок - {total}\n"
        f"участников - {users}\n"
        f"городов - {len(city_list)}"
    )

    try:
        await query.message.edit_text(text, reply_markup=keyboard)
    except Exception:
        await safe_reply(query.message, text, reply_markup=keyboard)


async def home_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await start(update, context)


async def error_handler(update, context: ContextTypes.DEFAULT_TYPE):
    logger.warning(f"error: {context.error}")


def main():
    request = HTTPXRequest(
        connect_timeout=20,
        read_timeout=40,
        write_timeout=40,
        pool_timeout=20,
    )

    app = (
        Application.builder()
        .token(TOKEN)
        .request(request)
        .get_updates_request(HTTPXRequest(
            connect_timeout=20,
            read_timeout=40,
            write_timeout=40,
            pool_timeout=20,
        ))
        .build()
    )

    upload_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(upload_start, pattern="^upload$")],
        states={
            PHOTO: [MessageHandler(filters.PHOTO, receive_photo)],
            LOCATION: [
                MessageHandler(filters.LOCATION, receive_location),
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_location),
            ],
            CITY: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_city)],
            TYPE: [CallbackQueryHandler(receive_type, pattern="^type_")],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    app.add_handler(upload_conv)
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(browse, pattern="^browse$"))
    app.add_handler(CallbackQueryHandler(save_callback, pattern="^save_"))
    app.add_handler(CallbackQueryHandler(my_saved, pattern="^my_saved$"))
    app.add_handler(CallbackQueryHandler(saved_nav, pattern="^saved_(prev|next)$"))
    app.add_handler(CallbackQueryHandler(cities_cmd, pattern="^cities$"))
    app.add_handler(CallbackQueryHandler(stats, pattern="^stats$"))
    app.add_handler(CallbackQueryHandler(home_callback, pattern="^home$"))
    app.add_error_handler(error_handler)

    asyncio.get_event_loop().run_until_complete(init_db())

    logger.info("type walk running")
    app.run_polling(drop_pending_updates=True, allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
