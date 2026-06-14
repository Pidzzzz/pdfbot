import os
import json
import asyncio
import zipfile
from pathlib import Path
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import BadRequest
from telegram.ext import ContextTypes
from . import utils, converter, pdf_ops, ocr

CONVERT_MAP = {
    ".png": (converter.image_to_pdf, "Gambar"),
    ".jpg": (converter.image_to_pdf, "Gambar"),
    ".jpeg": (converter.image_to_pdf, "Gambar"),
    ".webp": (converter.image_to_pdf, "Gambar"),
    ".bmp": (converter.image_to_pdf, "Gambar"),
    ".tiff": (converter.image_to_pdf, "Gambar"),
    ".docx": (converter.docx_to_pdf, "Word"),
    ".xlsx": (converter.xlsx_to_pdf, "Excel"),
    ".pptx": (converter.pptx_to_pdf, "PPT"),
}

DEVELOPER_ID = int(os.getenv("DEVELOPER_ID", "0"))

bot_stats = {"files_processed": 0}
USERS_DB = Path("users_db.json")


def _load_users() -> dict:
    if USERS_DB.exists():
        return json.loads(USERS_DB.read_text(encoding="utf-8"))
    return {}


def _save_users(data: dict):
    USERS_DB.write_text(json.dumps(data, indent=2), encoding="utf-8")


def track_user(update: Update):
    user = update.effective_user
    if not user:
        return
    uid = str(user.id)
    db = _load_users()
    db[uid] = {
        "id": user.id,
        "username": user.username or "",
        "first_name": user.first_name or "",
        "last_name": user.last_name or "",
        "last_active": datetime.now().isoformat(),
    }
    _save_users(db)


def is_dev(user_id: int) -> bool:
    return DEVELOPER_ID > 0 and user_id == DEVELOPER_ID

user_state = {}


def btn(text, cb):
    return InlineKeyboardButton(text, callback_data=cb)


def menu_kb(is_dev_user=False):
    kb = [
        [btn("📄 Convert ke PDF", "menu_convert"), btn("🔄 Reverse Convert", "menu_reverse")],
        [btn("📑 Gabung PDF", "menu_merge"), btn("✂️ Pisah PDF", "menu_split")],
        [btn("🔒 Kunci PDF", "menu_encrypt"), btn("🔓 Buka PDF", "menu_decrypt")],
        [btn("🗜️ Kompres PDF", "menu_compress"), btn("👁️ OCR", "menu_ocr")],
        [btn("↩️ Putar PDF", "menu_rotate"), btn("💧 Watermark", "menu_watermark")],
        [btn("❓ Bantuan", "menu_help")],
    ]
    if is_dev_user:
        kb.append([btn("🛠️ Developer", "menu_dev")])
    kb.append([btn("🔄 Mulai Ulang", "menu_restart")])
    return InlineKeyboardMarkup(kb)


START_TEXT = (
    "Halo! Saya *PDF Bot*.\n\n"
    "Saya bisa bantu urusan PDF kamu:\n\n"
    "Kirim langsung file:\n"
    "- Gambar (JPG/PNG/WEBP) -> PDF\n"
    "- Word (docx) -> PDF\n"
    "- Excel (xlsx) -> PDF\n"
    "- PPT (pptx) -> PDF\n\n"
    "Atau pilih menu di bawah untuk fitur lainnya."
)

HELP_TEXT = (
    "*Panduan PDF Bot*\n\n"
    "*1. Convert ke PDF*\n"
    "Kirim file Gambar/DOCX/XLSX/PPTX, otomatis jadi PDF.\n\n"
    "*2. Reverse Convert* /toword /toexcel /toimage\n"
    "PDF balik ke Word/Excel/CSV/Gambar. Butuh LibreOffice.\n\n"
    "*3. Gabung PDF* /merge\n"
    "Kirim PDF satu per satu, ketik /done untuk menggabung.\n\n"
    "*4. Pisah PDF* /split\n"
    "Kirim 1 file PDF, otomatis dipisah per halaman.\n\n"
    "*5. Kunci PDF* /lock\n"
    "Lindungi PDF dengan password. Kirim PDF + masukkan password.\n\n"
    "*6. Buka PDF* /unlock\n"
    "Hapus password dari PDF yang terkunci.\n\n"
    "*7. Kompres PDF* /compress\n"
    "Kirim PDF, ukuran akan diperkecil.\n\n"
    "*8. Putar PDF* /rotate\n"
    "Pilih sudut putaran, lalu kirim PDF.\n\n"
    "*9. Watermark* /watermark\n"
    "Ketik teks watermark, lalu kirim PDF.\n\n"
    "*10. OCR* /ocr\n"
    "Kirim scan/gambar, teksnya bakal diekstrak.\n\n"
    "*11. Hapus State* /cancel\n"
    "Batalkan proses yang sedang berjalan.\n\n"
    "*Privasi*: File kamu otomatis dihapus dari server setelah 5 menit."
)

FEATURE_DESC = {
    "convert": (
        "*Convert ke PDF*\n\n"
        "Cara pake:\n"
        "1. Kirim file gambar (JPG/PNG/WEBP/BMP/TIFF)\n"
        "2. Atau kirim file Word (docx), Excel (xlsx), PPT (pptx)\n"
        "3. Bot otomatis convert ke PDF dan kirim balik\n\n"
        "Mudah kan? Coba sekarang!"
    ),
    "merge": (
        "*Gabung PDF*\n\n"
        "Cara pake:\n"
        "1. Ketik /merge atau klik tombol Gabung PDF\n"
        "2. Kirim file PDF satu per satu\n"
        "3. Kalo udah cukup, ketik /done\n"
        "4. Bot akan gabung semua PDF jadi satu file\n\n"
        "Minimal 2 file ya!"
    ),
    "split": (
        "*Pisah PDF*\n\n"
        "Cara pake:\n"
        "1. Ketik /split atau klik tombol Pisah PDF\n"
        "2. Kirim 1 file PDF\n"
        "3. Bot akan pisah per halaman\n"
        "4. Kalo lebih dari 1 halaman, dikirim dalam bentuk ZIP"
    ),
    "reverse": (
        "*Reverse Convert (PDF ke Word/Excel/Gambar)*\n\n"
        "Cara pake:\n"
        "1. /toword - PDF ke Word (docx)\n"
        "2. /toexcel - PDF ke Excel (xlsx)\n"
        "3. /toimage - PDF ke Gambar (ZIP)\n"
        "4. /tocsv - PDF ke CSV\n\n"
        "Tinggal kirim file PDF setelah pilih format.\n"
        "Catatan: butuh LibreOffice terinstall."
    ),
    "encrypt": (
        "*Kunci PDF dengan Password*\n\n"
        "Cara pake:\n"
        "1. Kirim /lock atau klik tombol Kunci PDF\n"
        "2. Masukkan password yang diinginkan\n"
        "3. Kirim file PDF\n"
        "4. Bot kirim balik PDF yang sudah diproteksi password\n\n"
        "Simpan passwordnya ya, ga bisa dibuka tanpa password!"
    ),
    "decrypt": (
        "*Buka PDF yang Dikunci*\n\n"
        "Cara pake:\n"
        "1. Kirim /unlock atau klik tombol Buka PDF\n"
        "2. Masukkan password PDF tersebut\n"
        "3. Kirim file PDF\n"
        "4. Bot kirim balik PDF tanpa password"
    ),
    "rotate": (
        "Cara pake:\n"
        "1. Ketik /rotate atau klik tombol Putar PDF\n"
        "2. Pilih sudut: 90 / 180 / 270 derajat\n"
        "3. Kirim file PDF\n"
        "4. Bot kirim balik PDF yang sudah diputar"
    ),
    "compress": (
        "*Kompres PDF*\n\n"
        "Cara pake:\n"
        "1. Ketik /compress atau klik tombol Kompres PDF\n"
        "2. Kirim file PDF\n"
        "3. Bot akan perkecil ukuran file\n"
        "4. Lihat perbandingan ukuran sebelum & sesudah"
    ),
    "ocr": (
        "*OCR (Baca Teks)*\n\n"
        "Cara pake:\n"
        "1. Ketik /ocr atau klik tombol OCR\n"
        "2. Kirim file PDF scan atau gambar\n"
        "3. Bot akan baca teksnya pake OCR\n"
        "4. Hasilnya PDF dengan teks yang bisa di-copy\n\n"
        "Catatan: butuh Tesseract terinstall."
    ),
    "watermark": (
        "*Watermark*\n\n"
        "Cara pake:\n"
        "1. Ketik /watermark atau klik tombol Watermark\n"
        "2. Ketik teks watermark yang diinginkan\n"
        "3. Kirim file PDF\n"
        "4. Bot akan tambah watermark ke setiap halaman"
    ),
}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    track_user(update)
    user_id = update.effective_user.id
    await update.message.reply_text(START_TEXT, parse_mode="Markdown", reply_markup=menu_kb(is_dev(user_id)))


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(HELP_TEXT, parse_mode="Markdown")


async def dev_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_dev(user_id):
        return
    await update.message.reply_text(
        "*Panel Developer*\n\n"
        "`/stats` - Statistik bot\n"
        "`/users` - Daftar pengguna\n"
        "`/users <kata>` - Cari pengguna\n"
        "`/broadcast <pesan>` - Kirim pesan ke semua user\n"
        "`/log` - Log terbaru",
        parse_mode="Markdown",
    )


async def myid_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    await update.message.reply_text(
        f"*User ID kamu:* `{uid}`\n\n"
        "Beri angka ini ke developer untuk diisi di `DEVELOPER_ID` pada file `.env`",
        parse_mode="Markdown",
    )


async def stats_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_dev(update.effective_user.id):
        return
    db = _load_users()
    total = len(db)
    processed = bot_stats["files_processed"]
    await update.message.reply_text(
        f"*Statistik Bot*\n\n"
        f"Total pengguna: *{total}*\n"
        f"File diproses: *{processed}*",
        parse_mode="Markdown",
    )


async def broadcast_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_dev(update.effective_user.id):
        return
    text = update.message.text.replace("/broadcast", "", 1).strip()
    if not text:
        await update.message.reply_text("Gunakan: /broadcast <pesan>")
        return
    db = _load_users()
    sent = 0
    for uid_str, info in db.items():
        try:
            await context.bot.send_message(int(uid_str), f"*Pesan dari developer:*\n{text}", parse_mode="Markdown")
            sent += 1
        except Exception:
            pass
    await update.message.reply_text(f"Pesan terkirim ke {sent} dari {len(db)} pengguna.")


async def users_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_dev(update.effective_user.id):
        return
    db = _load_users()
    query = " ".join(context.args).lower() if context.args else ""
    items = list(db.values())

    if query:
        items = [u for u in items if query in str(u["id"]) or query in u["username"].lower() or query in u["first_name"].lower()]

    if not items:
        await update.message.reply_text("Tidak ada pengguna ditemukan.")
        return

    lines = []
    for u in items[:50]:
        name = u["first_name"]
        if u["last_name"]:
            name += f" {u['last_name']}"
        uname = f"@{u['username']}" if u["username"] else "-"
        lines.append(f"`{u['id']}` | {uname} | {name}")
    text = "*Daftar Pengguna*\n\nID | Username | Nama\n" + "\n".join(lines)
    if len(items) > 50:
        text += f"\n\n...dan {len(items) - 50} lainnya"
    if query:
        text = f"*Hasil pencarian: {query}*\n\n" + "\n".join(lines)
    await update.message.reply_text(text, parse_mode="Markdown")


async def log_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_dev(update.effective_user.id):
        return
    log_file = Path("bot.log")
    if not log_file.exists():
        await update.message.reply_text("File log belum tersedia.")
        return
    lines = log_file.read_text(encoding="utf-8").splitlines()
    last = lines[-30:] if len(lines) > 30 else lines
    text = "\n".join(last)
    if len(text) > 3500:
        text = text[-3500:]
    await update.message.reply_text(f"```\n{text}\n```", parse_mode="Markdown")


async def cancel_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id in user_state:
        paths = user_state[user_id].get("paths", [])
        utils.cleanup(paths)
        user_state.pop(user_id)
        await update.message.reply_text("Proses dibatalkan. Semua file sementara dibersihkan.")
    else:
        await update.message.reply_text("Ga ada proses yang berjalan. Santai aja.")


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = update.effective_user.id

    if data == "menu_help":
        await query.edit_message_text(HELP_TEXT, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(
            [[btn("🔙 Kembali ke Menu", "menu_back")]]
        ))

    elif data == "menu_restart":
        track_user(update)
        user_id = update.effective_user.id
        if user_id in user_state:
            paths = user_state[user_id].get("paths", [])
            utils.cleanup(paths)
            user_state.pop(user_id)
        try:
            await query.edit_message_text(START_TEXT, parse_mode="Markdown", reply_markup=menu_kb(is_dev(user_id)))
        except BadRequest:
            pass

    elif data == "menu_back":
        await query.edit_message_text(START_TEXT, parse_mode="Markdown", reply_markup=menu_kb(is_dev(user_id)))

    elif data == "menu_dev":
        if not is_dev(user_id):
            await query.edit_message_text("Akses ditolak.")
            return
        await query.edit_message_text(
            "*Panel Developer*\n\n"
            "`/stats` - Statistik bot\n"
            "`/users` - Daftar pengguna\n"
            "`/users <kata>` - Cari pengguna\n"
            "`/broadcast <pesan>` - Kirim pesan ke semua user\n"
            "`/log` - Log terbaru\n"
            "`/cancel` - Hapus state",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [btn("📊 Stats", "dev_stats"), btn("👥 Users", "dev_users")],
                [btn("📢 Broadcast", "dev_broadcast")],
                [btn("📋 Log", "dev_log")],
                [btn("🔙 Kembali ke Menu", "menu_back")],
            ]),
        )

    elif data.startswith("menu_"):
        feature = data.replace("menu_", "")
        desc = FEATURE_DESC.get(feature, "Fitur ini belum ada panduannya.")
        await query.edit_message_text(desc, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup([
            [btn("🚀 Gunakan Sekarang", f"use_{feature}")],
            [btn("🔙 Kembali ke Menu", "menu_back")],
        ]))

    elif data.startswith("use_"):
        feature = data.replace("use_", "")
        mapping = {
            "merge": "merge", "split": "split",
            "compress": "compress", "ocr": "ocr",
        }
        if feature == "convert":
            await query.edit_message_text(
                "Kirim langsung file Gambar / DOCX / XLSX / PPTX.\nBot akan otomatis convert ke PDF.",
                reply_markup=InlineKeyboardMarkup([[btn("🔙 Kembali ke Menu", "menu_back")]]),
            )
            return
        if feature == "rotate":
            await query.edit_message_text("Pilih sudut rotasi:", reply_markup=InlineKeyboardMarkup([
                [btn("↩️ 90°", "rot_90"), btn("🔃 180°", "rot_180")],
                [btn("↪️ 270°", "rot_270")],
                [btn("❌ Batal", "cancel")],
            ]))
            return
        if feature == "watermark":
            user_state[user_id] = {"action": "watermark_wait_text"}
            await query.edit_message_text(
                "Ketik teks watermark yang kamu mau.\n\nContoh: RAHASIA atau DRAFT",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
            )
            return
        if feature == "encrypt":
            user_state[user_id] = {"action": "encrypt_wait_pass"}
            await query.edit_message_text(
                "Masukkan password untuk mengunci PDF.",
                reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
            )
            return
        if feature == "decrypt":
            user_state[user_id] = {"action": "decrypt_wait_pass"}
            await query.edit_message_text(
                "Masukkan password PDF yang mau dibuka.",
                reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
            )
            return
        if feature == "reverse":
            await query.edit_message_text(
                "Pilih format tujuan:", reply_markup=InlineKeyboardMarkup([
                    [btn("📝 Word (docx)", "use_toword"), btn("📊 Excel (xlsx)", "use_toexcel")],
                    [btn("🖼️ Gambar (ZIP)", "use_toimage"), btn("📋 CSV", "use_tocsv")],
                    [btn("🔙 Kembali", "menu_back")],
                ]),
            )
            return
        if feature.startswith("to"):
            user_state[user_id] = {"action": feature}
            labels = {"toword": "Word", "toexcel": "Excel", "toimage": "Gambar", "tocsv": "CSV"}
            await query.edit_message_text(
                f"Kirim file PDF yang mau di-convert ke {labels.get(feature, '')}.",
                reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
            )
            return
        action = mapping.get(feature)
        if action:
            user_state[user_id] = {"action": action}
            msgs = {
                "merge": "Kirim file PDF satu per satu. Ketik /done kalo udah cukup.",
                "split": "Kirim 1 file PDF yang mau dipisah.",
                "compress": "Kirim file PDF yang mau dikompres.",
                "ocr": "Kirim file PDF atau gambar yang mau di-OCR.",
            }
            await query.edit_message_text(
                msgs.get(action, "Silakan kirim file."),
                reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
            )

    elif data.startswith("rot_"):
        deg = int(data.split("_")[1])
        user_state[user_id] = {"action": "rotate", "degrees": deg}
        await query.edit_message_text(
            f"Putar {deg} derajat. Sekarang kirim file PDF-nya.",
            reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
        )

    elif data.startswith("dev_"):
        if not is_dev(user_id):
            await query.edit_message_text("Akses ditolak.")
            return
        if data == "dev_stats":
            db = _load_users()
            total = len(db)
            processed = bot_stats["files_processed"]
            await query.edit_message_text(
                f"*Statistik Bot*\n\n"
                f"Total pengguna: *{total}*\n"
                f"File diproses: *{processed}*",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup([[btn("🔙 Kembali", "menu_dev")]]),
            )
        elif data == "dev_broadcast":
            await query.edit_message_text(
                "Gunakan perintah:\n`/broadcast <pesan>`\n\n"
                "Contoh: /broadcast Halo semua! Ada update baru.",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup([[btn("🔙 Kembali", "menu_dev")]]),
            )
        elif data == "dev_log":
            await query.edit_message_text(
                "Gunakan perintah `/log` untuk melihat log.",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup([[btn("🔙 Kembali", "menu_dev")]]),
            )
        elif data == "dev_users":
            db = _load_users()
            if not db:
                await query.edit_message_text("Belum ada pengguna.")
                return
            lines = []
            for uid_str, u in list(db.items())[:30]:
                uname = f"@{u['username']}" if u["username"] else "-"
                name = u["first_name"]
                if u["last_name"]:
                    name += f" {u['last_name']}"
                lines.append(f"`{uid_str}` {uname} {name}")
            text = f"*Pengguna ({len(db)})*\n\n" + "\n".join(lines)
            if len(db) > 30:
                text += f"\n\n...dan {len(db) - 30} lainnya.\nGunakan `/users <cari>` untuk mencari."
            await query.edit_message_text(
                text, parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup([[btn("🔙 Kembali", "menu_dev")]]),
            )

    elif data == "cancel":
        track_user(update)
        if user_id in user_state:
            paths = user_state[user_id].get("paths", [])
            utils.cleanup(paths)
            user_state.pop(user_id)
        await query.edit_message_text("Dibatalkan.", reply_markup=menu_kb(is_dev(user_id)))


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    track_user(update)
    doc = update.message.document
    if not doc:
        return

    fname = doc.file_name or "file"
    ext = Path(fname).suffix.lower()
    user_id = update.effective_user.id
    state = user_state.get(user_id)

    if state and ext == ".pdf":
        await process_stateful(update, context, state, doc)
        return

    if ext not in CONVERT_MAP:
        supported = ", ".join(CONVERT_MAP.keys())
        kb = InlineKeyboardMarkup([[btn("📖 Lihat Panduan", "menu_help")]])
        await update.message.reply_text(
            f"Format *{ext}* tidak didukung.\n"
            f"Yang bisa saya terima: {supported}\n\n"
            "Kirim file yang sesuai atau klik panduan di bawah.",
            parse_mode="Markdown", reply_markup=kb,
        )
        return

    bot_stats["files_processed"] += 1

    msg = await update.message.reply_text("Mendownload file...")
    path = await utils.download_file(context, doc.file_id, ext)
    if not path:
        await msg.edit_text("Gagal download file. Coba kirim ulang.")
        return

    label = CONVERT_MAP[ext][1]
    await msg.edit_text(f"Mengconvert {label} ke PDF...")
    convert_fn = CONVERT_MAP[ext][0]
    out = utils.output_path(".pdf")
    result = await convert_fn(path, out)
    utils.cleanup([path])

    if result and Path(result).exists():
        size = Path(result).stat().st_size
        if size > utils.MAX_FILE_SIZE:
            await msg.edit_text(
                f"File terlalu besar ({utils.format_size(size)}). Maks 50MB.",
                reply_markup=InlineKeyboardMarkup([[btn("Menu Utama", "menu_back")]]),
            )
            utils.cleanup([result])
            return
        await msg.edit_text("Mengirim hasil...")
        with open(result, "rb") as f:
            await update.message.reply_document(
                document=f,
                filename=f"{Path(fname).stem}.pdf",
                caption=f"Convert selesai!\nUkuran: {utils.format_size(size)}",
            )
        utils.cleanup([result])
        await msg.delete()
    else:
        await msg.edit_text(
            "Maaf, gagal convert file ini.\n"
            "Coba pastikan file tidak corrupt atau format benar.",
        )


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    track_user(update)
    photo = update.message.photo[-1]
    msg = await update.message.reply_text("Mendownload gambar...")
    path = await utils.download_file(context, photo.file_id, ".jpg")
    if not path:
        await msg.edit_text("Gagal download.")
        return

    await msg.edit_text("Mengconvert gambar ke PDF...")
    out = utils.output_path(".pdf")
    result = await converter.image_to_pdf(path, out)
    utils.cleanup([path])

    if result and Path(result).exists():
        size = Path(result).stat().st_size
        await msg.edit_text("Mengirim hasil...")
        with open(result, "rb") as f:
            await update.message.reply_document(
                document=f,
                filename="gambar.pdf",
                caption=f"Convert selesai!\nUkuran: {utils.format_size(size)}",
            )
        utils.cleanup([result])
        await msg.delete()
    else:
        await msg.edit_text("Gagal convert gambar.")


async def process_stateful(update, context, state, doc):
    user_id = update.effective_user.id
    bot_stats["files_processed"] += 1
    action = state["action"]

    if action == "watermark_wait_text":
        await update.message.reply_text(
            "Ketik dulu teks watermarknya ya.\n"
            "Contoh: RAHASIA atau DRAFT"
        )
        return

    msg = await update.message.reply_text("Mendownload...")
    path = await utils.download_file(context, doc.file_id, ".pdf")
    if not path:
        await msg.edit_text("Gagal download PDF.")
        return

    if action == "merge":
        state.setdefault("paths", []).append(path)
        count = len(state["paths"])
        await msg.edit_text(f"PDF #{count} tersimpan. Kirim lagi atau ketik /done untuk menggabung.")

    elif action == "split":
        await msg.edit_text("Memisah per halaman...")
        out_dir = utils.output_path("")
        os.makedirs(out_dir, exist_ok=True)
        results = await pdf_ops.split_pdf(path, out_dir)
        utils.cleanup([path])
        if not results:
            await msg.edit_text("Gagal memisah PDF.")
            user_state.pop(user_id, None)
            return
        if len(results) == 1:
            with open(results[0], "rb") as f:
                await update.message.reply_document(document=f, filename="split.pdf")
            utils.cleanup(results)
            await msg.delete()
        else:
            zip_path = f"{out_dir}/parts.zip"
            with zipfile.ZipFile(zip_path, "w") as z:
                for r in results:
                    z.write(r, os.path.basename(r))
            with open(zip_path, "rb") as f:
                await update.message.reply_document(
                    document=f, filename="split_parts.zip",
                    caption=f"PDF dipisah jadi {len(results)} bagian",
                )
            utils.cleanup(results + [zip_path])
            await msg.delete()
        user_state.pop(user_id, None)

    elif action == "rotate":
        await msg.edit_text(f"Memutar {state['degrees']} derajat...")
        out = utils.output_path(".pdf")
        result = await pdf_ops.rotate_pdf(path, out, state["degrees"])
        utils.cleanup([path])
        if result:
            with open(result, "rb") as f:
                await update.message.reply_document(document=f, filename="rotated.pdf")
            utils.cleanup([result])
            await msg.delete()
        else:
            await msg.edit_text("Gagal memutar PDF.")
        user_state.pop(user_id, None)

    elif action == "compress":
        await msg.edit_text("Mengkompres PDF...")
        out = utils.output_path(".pdf")
        old_size = Path(path).stat().st_size
        result = await pdf_ops.compress_pdf(path, out)
        utils.cleanup([path])
        if result:
            new_size = Path(result).stat().st_size
            ratio = (1 - new_size / old_size) * 100
            with open(result, "rb") as f:
                await update.message.reply_document(
                    document=f, filename="compressed.pdf",
                    caption=f"Ukuran: {old_size/1024:.0f}KB -> {new_size/1024:.0f}KB (hemat {ratio:.0f}%)",
                )
            utils.cleanup([result])
            await msg.delete()
        else:
            await msg.edit_text("Gagal kompres PDF.")
        user_state.pop(user_id, None)

    elif action == "ocr":
        await msg.edit_text("OCR berjalan, tunggu ya...")
        out = utils.output_path(".pdf")
        result = await ocr.pdf_ocr(path, out)
        utils.cleanup([path])
        if result:
            with open(result, "rb") as f:
                await update.message.reply_document(document=f, filename="ocr_result.pdf")
            utils.cleanup([result])
            await msg.delete()
        else:
            await msg.edit_text(
                "Gagal OCR. Pastikan Tesseract terinstall.\n"
                "Atau coba kirim gambar dengan resolusi lebih baik."
            )
        user_state.pop(user_id, None)

    elif action == "watermark":
        await msg.edit_text("Menambahkan watermark...")
        out = utils.output_path(".pdf")
        result = await pdf_ops.add_watermark(path, out, state.get("text", "WATERMARK"))
        utils.cleanup([path])
        if result:
            with open(result, "rb") as f:
                await update.message.reply_document(document=f, filename="watermarked.pdf")
            utils.cleanup([result])
            await msg.delete()
        else:
            await msg.edit_text("Gagal tambah watermark.")
        user_state.pop(user_id, None)

    elif action == "encrypt":
        await msg.edit_text("Mengunci PDF dengan password...")
        out = utils.output_path(".pdf")
        result = await pdf_ops.encrypt_pdf(path, out, state["password"])
        utils.cleanup([path])
        if result:
            with open(result, "rb") as f:
                await update.message.reply_document(
                    document=f, filename="secured.pdf",
                    caption=f"PDF terkunci!\nPassword: ||{state['password']}||",
                    parse_mode="MarkdownV2",
                )
            utils.cleanup([result])
            await msg.delete()
        else:
            await msg.edit_text("Gagal mengunci PDF.")
        user_state.pop(user_id, None)

    elif action == "decrypt":
        await msg.edit_text("Membuka PDF...")
        out = utils.output_path(".pdf")
        result = await pdf_ops.decrypt_pdf(path, out, state["password"])
        utils.cleanup([path])
        if result:
            with open(result, "rb") as f:
                await update.message.reply_document(
                    document=f, filename="unlocked.pdf",
                    caption="PDF berhasil dibuka! Password sudah dihapus.",
                )
            utils.cleanup([result])
            await msg.delete()
        else:
            await msg.edit_text("Gagal membuka PDF. Password salah atau file tidak terkunci.")
        user_state.pop(user_id, None)

    elif action == "toword":
        await msg.edit_text("Mengconvert PDF ke Word...")
        out = utils.output_path(".docx")
        result = await converter.pdf_to_docx(path, out)
        utils.cleanup([path])
        if result:
            with open(result, "rb") as f:
                await update.message.reply_document(document=f, filename="result.docx")
            utils.cleanup([result])
            await msg.delete()
        else:
            await msg.edit_text("Gagal convert ke Word. Pastikan LibreOffice terinstall.")
        user_state.pop(user_id, None)

    elif action == "toexcel":
        await msg.edit_text("Mengconvert PDF ke Excel...")
        out = utils.output_path(".xlsx")
        result = await converter.pdf_to_xlsx(path, out)
        utils.cleanup([path])
        if result:
            with open(result, "rb") as f:
                await update.message.reply_document(document=f, filename="result.xlsx")
            utils.cleanup([result])
            await msg.delete()
        else:
            await msg.edit_text("Gagal convert ke Excel.")
        user_state.pop(user_id, None)

    elif action == "toimage":
        await msg.edit_text("Mengconvert PDF ke gambar...")
        out_dir = utils.output_path("")
        os.makedirs(out_dir, exist_ok=True)
        results = await pdf_ops.pdf_to_images(path, out_dir)
        utils.cleanup([path])
        if not results:
            await msg.edit_text("Gagal convert ke gambar.")
            user_state.pop(user_id, None)
            return
        if len(results) == 1:
            with open(results[0], "rb") as f:
                await update.message.reply_photo(photo=f)
            utils.cleanup(results)
            await msg.delete()
        else:
            zip_path = f"{out_dir}/images.zip"
            with zipfile.ZipFile(zip_path, "w") as z:
                for r in results:
                    z.write(r, os.path.basename(r))
            with open(zip_path, "rb") as f:
                await update.message.reply_document(
                    document=f, filename="images.zip",
                    caption=f"PDF jadi {len(results)} gambar",
                )
            utils.cleanup(results + [zip_path])
            await msg.delete()
        user_state.pop(user_id, None)

    elif action == "tocsv":
        await msg.edit_text("Mengconvert PDF ke CSV...")
        out = utils.output_path(".csv")
        result = await converter.pdf_to_csv(path, out)
        utils.cleanup([path])
        if result:
            with open(result, "rb") as f:
                await update.message.reply_document(document=f, filename="result.csv")
            utils.cleanup([result])
            await msg.delete()
        else:
            await msg.edit_text("Gagal convert ke CSV.")
        user_state.pop(user_id, None)


async def handle_watermark_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    state = user_state.get(user_id)
    if not state:
        return
    action = state["action"]

    if action == "watermark_wait_text":
        text = update.message.text
        if not text:
            await update.message.reply_text("Teksnya mana? Coba ketik lagi.")
            return
        state["action"] = "watermark"
        state["text"] = text
        await update.message.reply_text(
            f"Watermark: *{text}*\nSekarang kirim file PDF-nya.",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
        )
        return

    if action in ("encrypt_wait_pass", "decrypt_wait_pass"):
        password = update.message.text
        if not password or len(password) < 3:
            await update.message.reply_text("Password minimal 3 karakter. Coba lagi.")
            return
        action_name = "encrypt" if action == "encrypt_wait_pass" else "decrypt"
        state["action"] = action_name
        state["password"] = password
        label = "Mengunci" if action_name == "encrypt" else "Membuka"
        await update.message.reply_text(
            f"Ok, sekarang kirim file PDF yang mau di{label.lower()}.",
            reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
        )
        return


async def done_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    state = user_state.get(user_id)
    if not state or state["action"] != "merge":
        await update.message.reply_text("Ga ada merge yang aktif. Kirim /merge dulu ya.")
        return

    paths = state.get("paths", [])
    if len(paths) < 2:
        await update.message.reply_text("Minimal 2 file PDF buat merge. Kirim lagi atau /cancel.")
        return

    msg = await update.message.reply_text("Menggabung PDF...")
    out = utils.output_path(".pdf")
    result = await pdf_ops.merge_pdfs(paths, out)
    utils.cleanup(paths)
    user_state.pop(user_id, None)

    if result:
        size = Path(result).stat().st_size
        with open(result, "rb") as f:
            await update.message.reply_document(
                document=f, filename="merged.pdf",
                caption=f"Gabungan {len(paths)} file PDF\nUkuran: {utils.format_size(size)}",
            )
        utils.cleanup([result])
        await msg.delete()
    else:
        await msg.edit_text("Gagal merge PDF.")


async def merge_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_state[user_id] = {"action": "merge"}
    await update.message.reply_text(
        "Kirim file PDF satu per satu.\nKetik /done untuk menggabung.",
        reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
    )


async def split_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_state[user_id] = {"action": "split"}
    await update.message.reply_text(
        "Kirim 1 file PDF yang mau dipisah per halaman.",
        reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
    )


async def rotate_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Pilih sudut rotasi:",
        reply_markup=InlineKeyboardMarkup([
        [btn("↩️ 90°", "rot_90"), btn("🔃 180°", "rot_180")],
        [btn("↪️ 270°", "rot_270")],
            [btn("❌ Batal", "cancel")],
        ]),
    )


async def compress_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_state[user_id] = {"action": "compress"}
    await update.message.reply_text(
        "Kirim file PDF yang mau dikompres.",
        reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
    )


async def ocr_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_state[user_id] = {"action": "ocr"}
    await update.message.reply_text(
        "Kirim file PDF scan atau gambar yang mau di-OCR.",
        reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
    )


async def watermark_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_state[user_id] = {"action": "watermark_wait_text"}
    await update.message.reply_text(
        "Ketik teks watermark yang kamu mau.\n\nContoh: RAHASIA atau DRAFT",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
    )


async def lock_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_state[user_id] = {"action": "encrypt_wait_pass"}
    await update.message.reply_text(
        "Masukkan password untuk mengunci PDF.\n\n"
        "Minimal 3 karakter.",
        reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
    )


async def unlock_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_state[user_id] = {"action": "decrypt_wait_pass"}
    await update.message.reply_text(
        "Masukkan password PDF yang mau dibuka.",
        reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
    )


async def reverse_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    target = args[0].lower() if args else None
    mapping = {
        "word": "toword", "docx": "toword",
        "excel": "toexcel", "xlsx": "toexcel",
        "image": "toimage", "img": "toimage", "png": "toimage",
        "csv": "tocsv",
    }
    action = mapping.get(target)
    if not action:
        await update.message.reply_text(
            "Gunakan: /to word  atau  /to excel  atau  /to image  atau  /to csv\n\n"
            "Contoh: /to word",
        )
        return
    user_id = update.effective_user.id
    user_state[user_id] = {"action": action}
    label = action.replace("to", "ke ").title()
    await update.message.reply_text(
        f"Kirim file PDF yang mau di-{label}.",
        reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
    )


async def toword_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_state[user_id] = {"action": "toword"}
    await update.message.reply_text(
        "Kirim file PDF yang mau di-convert ke Word.",
        reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
    )


async def toexcel_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_state[user_id] = {"action": "toexcel"}
    await update.message.reply_text(
        "Kirim file PDF yang mau di-convert ke Excel.",
        reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
    )


async def toimage_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_state[user_id] = {"action": "toimage"}
    await update.message.reply_text(
        "Kirim file PDF yang mau di-convert ke Gambar.",
        reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
    )


async def tocsv_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_state[user_id] = {"action": "tocsv"}
    await update.message.reply_text(
        "Kirim file PDF yang mau di-convert ke CSV.",
        reply_markup=InlineKeyboardMarkup([[btn("❌ Batal", "cancel")]]),
    )
