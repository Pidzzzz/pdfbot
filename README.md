# PDF Bot — Telegram Bot for PDF Operations

<p align="center">
  <img src="logo.jpg" alt="PDF Bot Logo" width="200" />
</p>

A feature-rich Telegram bot that can convert, edit, and manipulate PDF files with ease.

## Features

### 📄 Convert to PDF
Send images (JPG, PNG, WEBP, BMP, TIFF), Word (DOCX), Excel (XLSX), or PowerPoint (PPTX) files — bot automatically converts them to PDF.

### 🔄 Reverse Convert
Convert PDF back to other formats:
- **Word** — PDF → DOCX
- **Excel** — PDF → XLSX
- **CSV** — PDF → CSV
- **Image** — PDF → JPG/PNG (ZIP)

### 📑 PDF Operations
| Feature | Description |
|---------|-------------|
| **Merge** | Combine multiple PDFs into one |
| **Split** | Split PDF into individual pages |
| **Rotate** | Rotate pages 90°, 180°, or 270° |
| **Compress** | Reduce PDF file size |
| **Watermark** | Add text watermark to every page |

### 🔒 Security
- **Lock** — Protect PDF with password
- **Unlock** — Remove password from encrypted PDF

### 👁️ OCR
Extract text from scanned PDFs or images (requires Tesseract).

### 🛠️ Developer Features
- `/stats` — View bot statistics (users, files processed)
- `/users` — List/search all users
- `/broadcast` — Send message to all users
- `/log` — View recent logs

### 🔄 Other
- **Auto-delete** — Files automatically removed from server after 5 minutes
- **Menu-driven** — Inline keyboard for easy navigation
- **State management** — Cancel any operation with `/cancel`

## Commands

| Command | Description |
|---------|-------------|
| `/start` | Show main menu |
| `/help` | Show help guide |
| `/myid` | Show your Telegram user ID |
| `/cancel` | Cancel current operation |
| `/merge` | Merge PDFs |
| `/split` | Split PDF |
| `/rotate` | Rotate PDF |
| `/compress` | Compress PDF |
| `/lock` | Password-protect PDF |
| `/unlock` | Remove PDF password |
| `/watermark` | Add watermark |
| `/toword` | PDF to Word |
| `/toexcel` | PDF to Excel |
| `/toimage` | PDF to image |
| `/tocsv` | PDF to CSV |
| `/done` | Finish merge collection |
| `/dev` | Developer panel |
| `/stats` | Bot statistics (dev only) |
| `/users` | User list (dev only) |
| `/broadcast` | Send broadcast (dev only) |
| `/log` | View logs (dev only) |

## Setup

### Prerequisites
- Python 3.10+
- LibreOffice (optional, for DOCX/XLSX/PPTX → PDF and PDF → DOCX)
- Tesseract (optional, for OCR)

### Installation

1. Clone the repository:
```bash
git clone https://github.com/Pidzzzz/pdfbot.git
cd pdfbot
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Create `.env` file:
```env
BOT_TOKEN=your_telegram_bot_token
OCR_LANG=eng+ind
MAX_FILE_SIZE_MB=50
DEVELOPER_ID=your_telegram_user_id
```

4. Run the bot:
```bash
python bot.py
```

### Docker
```bash
docker build -t pdfbot .
docker run -d --name pdfbot --env-file .env pdfbot
```

## Auto-Start on Windows

Bot akan jalan otomatis tiap kali Windows restart:

```powershell
# Install startup shortcut (cukup sekali)
.\start-pdfbot.ps1 -Install

# Manual start/restart
.\start-pdfbot.ps1

# Remove from startup
.\start-pdfbot.ps1 -Remove
```

Script ini otomatis `git pull` sebelum menjalankan bot, jadi update terbaru langsung kebawa.

## OpenCode Context

Simpan dan restore konteks pengerjaan biar bisa lanjut setelah restart PC:

```powershell
# Simpan context (branch, uncommitted files, status bot)
.\opencode-context.ps1 save

# Lihat context terakhir
.\opencode-context.ps1 restore

# Cek status singkat
.\opencode-context.ps1 status
```

Data tersimpan di `.opencode-context.json` (tidak di-track git).

## Tech Stack
- **Python** 3.14
- **python-telegram-bot** 22.8
- **PyMuPDF** — PDF rendering and manipulation
- **pypdf** — PDF merge/split/encrypt
- **Pillow** / **img2pdf** — Image processing
- **LibreOffice** — Document format conversion
- **python-docx** / **openpyxl** / **python-pptx** — Office format support

## License
MIT
