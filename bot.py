import os
import logging
from dotenv import load_dotenv
load_dotenv("D:/pdfbot/.env")

from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, CallbackQueryHandler

from src.handlers import (
    start,
    help_cmd,
    dev_cmd,
    myid_cmd,
    stats_cmd,
    users_cmd,
    broadcast_cmd,
    log_cmd,
    cancel_cmd,
    handle_document,
    handle_photo,
    handle_callback,
    handle_watermark_text,
    merge_cmd,
    split_cmd,
    rotate_cmd,
    compress_cmd,
    ocr_cmd,
    watermark_cmd,
    lock_cmd,
    unlock_cmd,
    toword_cmd,
    toexcel_cmd,
    toimage_cmd,
    tocsv_cmd,
    done_cmd,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[
        logging.FileHandler("bot.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN not set in .env file")


def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("dev", dev_cmd))
    app.add_handler(CommandHandler("myid", myid_cmd))
    app.add_handler(CommandHandler("stats", stats_cmd))
    app.add_handler(CommandHandler("users", users_cmd))
    app.add_handler(CommandHandler("broadcast", broadcast_cmd))
    app.add_handler(CommandHandler("log", log_cmd))
    app.add_handler(CommandHandler("cancel", cancel_cmd))
    app.add_handler(CommandHandler("merge", merge_cmd))
    app.add_handler(CommandHandler("split", split_cmd))
    app.add_handler(CommandHandler("rotate", rotate_cmd))
    app.add_handler(CommandHandler("compress", compress_cmd))
    app.add_handler(CommandHandler("ocr", ocr_cmd))
    app.add_handler(CommandHandler("watermark", watermark_cmd))
    app.add_handler(CommandHandler("lock", lock_cmd))
    app.add_handler(CommandHandler("unlock", unlock_cmd))
    app.add_handler(CommandHandler("toword", toword_cmd))
    app.add_handler(CommandHandler("toexcel", toexcel_cmd))
    app.add_handler(CommandHandler("toimage", toimage_cmd))
    app.add_handler(CommandHandler("tocsv", tocsv_cmd))
    app.add_handler(CommandHandler("done", done_cmd))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(
        filters.Document.ALL & ~filters.COMMAND,
        handle_document,
    ))
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND,
        handle_watermark_text,
    ))

    print("Bot started! Press Ctrl+C to stop.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
