param(
    [switch]$Install,
    [switch]$Remove
)

$BotDir = "D:\pdfbot"
$ScriptName = "PDFBot"

function Start-Bot {
    Write-Host "[$ScriptName] Pulling latest code..." -ForegroundColor Cyan
    git -C $BotDir pull 2>&1 | Out-Null

    $proc = Get-Process -Name python -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -like "*bot.py*" }
    if ($proc) {
        Write-Host "[$ScriptName] Already running (PID: $($proc.Id))" -ForegroundColor Yellow
        return
    }

    Write-Host "[$ScriptName] Starting bot..." -ForegroundColor Green
    $ps = Start-Process -FilePath python -ArgumentList "$BotDir\bot.py" -WindowStyle Hidden -PassThru -RedirectStandardOutput "$BotDir\stdout.log" -RedirectStandardError "$BotDir\stderr.log"
    Write-Host "[$ScriptName] Started! PID: $($ps.Id)" -ForegroundColor Green

    # Save context after starting
    & "$BotDir\opencode-context.ps1" save 2>&1 | Out-Null
}

function Install-Startup {
    $startupDir = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup"
    if (-not (Test-Path $startupDir)) {
        New-Item -ItemType Directory -Path $startupDir -Force | Out-Null
    }
    $shortcut = "$startupDir\PDFBot.lnk"
    $wshell = New-Object -ComObject WScript.Shell
    $link = $wshell.CreateShortcut($shortcut)
    $link.TargetPath = "powershell.exe"
    $link.Arguments = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$BotDir\start-pdfbot.ps1`""
    $link.Description = "Telegram PDF Bot Auto-Start"
    $link.WorkingDirectory = $BotDir
    $link.Save()
    Write-Host "[$ScriptName] Startup shortcut installed!" -ForegroundColor Cyan
}

function Remove-Startup {
    $shortcut = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\PDFBot.lnk"
    if (Test-Path $shortcut) {
        Remove-Item $shortcut
        Write-Host "[$ScriptName] Startup shortcut removed." -ForegroundColor Yellow
    }
}

if ($Install) {
    Install-Startup
    Start-Bot
} elseif ($Remove) {
    Remove-Startup
    $proc = Get-Process -Name python -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -like "*bot.py*" }
    if ($proc) { $proc | Stop-Process; Write-Host "[$ScriptName] Bot stopped." -ForegroundColor Yellow }
} else {
    Start-Bot
}
