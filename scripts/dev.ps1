# Khởi chạy đồng thời Backend FastAPI (127.0.0.1:8000) và Frontend Vite (http://localhost:5173) trên Windows.
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

try {
    $Utf8NoBom = [System.Text.UTF8Encoding]::new($false)
    [Console]::OutputEncoding = $Utf8NoBom
    $OutputEncoding = $Utf8NoBom
}
catch {
    # Bỏ qua nếu môi trường không gắn kèm cửa sổ console.
}

function Write-VnLine {
    param(
        [Parameter(Mandatory = $true)]
        [AllowEmptyString()]
        [string]$Text,
        [string]$Color = "White"
    )
    $decoded = $Text
    if ($PSVersionTable.PSVersion.Major -lt 6 -and $Text.Length -gt 0) {
        $decoded = [System.Text.Encoding]::UTF8.GetString([System.Text.Encoding]::Default.GetBytes($Text))
    }
    Write-Host $decoded -ForegroundColor $Color
}

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$BackendDir = Join-Path $RepoRoot "backend"
$FrontendDir = Join-Path $RepoRoot "frontend"
$BackendEnv = Join-Path $BackendDir ".env"
$FrontendEnv = Join-Path $FrontendDir ".env.local"
$BackendVenvDir = Join-Path $BackendDir ".venv"
$BackendPython = Join-Path $BackendVenvDir "Scripts\python.exe"
$FrontendNodeModules = Join-Path $FrontendDir "node_modules"

if (-not (Test-Path -LiteralPath $BackendEnv)) {
    Write-VnLine -Color "Red" -Text @"
[Thiếu cấu hình] Chưa tìm thấy tệp backend\.env.
"@
    Write-VnLine -Color "Yellow" -Text @"
Hãy sao chép từ tệp mẫu rồi điền thông tin kết nối:
  Copy-Item backend\.env.example backend\.env
"@
    exit 1
}

if (-not (Test-Path -LiteralPath $FrontendEnv)) {
    Write-VnLine -Color "Red" -Text @"
[Thiếu cấu hình] Chưa tìm thấy tệp frontend\.env.local.
"@
    Write-VnLine -Color "Yellow" -Text @"
Hãy sao chép từ tệp mẫu:
  Copy-Item frontend\.env.example frontend\.env.local
"@
    exit 1
}

if ((-not (Test-Path -LiteralPath $BackendVenvDir)) -or (-not (Test-Path -LiteralPath $BackendPython))) {
    Write-VnLine -Color "Red" -Text @"
[Thiếu môi trường Python] Chưa tìm thấy backend\.venv\Scripts\python.exe.
"@
    Write-VnLine -Color "Yellow" -Text @"
Hãy tạo môi trường ảo Python 3.12 và cài đặt thư viện:
  py -3.12 -m venv backend\.venv
  backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
"@
    exit 1
}

if (-not (Test-Path -LiteralPath $FrontendNodeModules)) {
    Write-VnLine -Color "Red" -Text @"
[Thiếu thư viện giao diện] Chưa tìm thấy thư mục frontend\node_modules.
"@
    Write-VnLine -Color "Yellow" -Text @"
Hãy cài đặt gói phụ thuộc cho giao diện:
  Push-Location frontend; npm.cmd install; Pop-Location
"@
    exit 1
}

$NpmCmd = Get-Command "npm.cmd" -ErrorAction SilentlyContinue
if ($null -eq $NpmCmd) {
    Write-VnLine -Color "Red" -Text @"
[Thiếu công cụ] Không tìm thấy npm.cmd trong PATH. Vui lòng cài đặt Node.js 22 LTS.
"@
    exit 1
}

function Test-LocalPortBusy {
    param(
        [Parameter(Mandatory = $true)]
        [int]$Port
    )
    $ipProps = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties()
    foreach ($endpoint in $ipProps.GetActiveTcpListeners()) {
        if ($endpoint.Port -eq $Port) {
            return $true
        }
    }
    return $false
}

function Get-ListeningPidHint {
    param(
        [Parameter(Mandatory = $true)]
        [int]$Port
    )
    $getNetCmd = Get-Command "Get-NetTCPConnection" -ErrorAction SilentlyContinue
    if ($null -ne $getNetCmd) {
        $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($null -ne $conn -and $conn.OwningProcess) {
            return [int]$conn.OwningProcess
        }
    }
    return $null
}

foreach ($Port in @(8000, 5173)) {
    if (Test-LocalPortBusy -Port $Port) {
        $busyPid = Get-ListeningPidHint -Port $Port
        Write-VnLine -Color "Red" -Text @"
[Cổng đang bận] Cổng $Port đang được sử dụng bởi một tiến trình cũ.
"@
        if ($null -ne $busyPid) {
            Write-VnLine -Color "Yellow" -Text @"
Bạn có thể tắt tiến trình cũ (PID $busyPid) bằng lệnh:
  taskkill /PID $busyPid /T /F
"@
        }
        else {
            Write-VnLine -Color "Yellow" -Text @"
Hãy kiểm tra PID đang giữ cổng $Port rồi tắt trước khi chạy lại:
  netstat -ano | findstr :$Port
  taskkill /PID <PID> /T /F
"@
        }
        exit 1
    }
}

$BackendProc = $null
$FrontendProc = $null
$ExitCode = 0

try {
    Write-VnLine -Color "Cyan" -Text @"
Đang khởi động Backend FastAPI tại http://127.0.0.1:8000 (Swagger: http://127.0.0.1:8000/docs)...
"@
    $BackendProc = Start-Process -FilePath $BackendPython `
        -ArgumentList @("-m", "uvicorn", "app.main:app", "--reload", "--host", "127.0.0.1", "--port", "8000") `
        -WorkingDirectory $BackendDir `
        -NoNewWindow `
        -PassThru

    Write-VnLine -Color "Cyan" -Text @"
Đang khởi động Frontend Vite tại http://localhost:5173...
"@
    $FrontendProc = Start-Process -FilePath "npm.cmd" `
        -ArgumentList @("run", "dev") `
        -WorkingDirectory $FrontendDir `
        -NoNewWindow `
        -PassThru

    Write-VnLine -Color "Green" -Text @"
Hệ thống đã khởi chạy đồng thời. Mở trình duyệt tại: http://localhost:5173 (Bấm Ctrl + C để dừng cả hai).
"@

    while ((-not $BackendProc.HasExited) -and (-not $FrontendProc.HasExited)) {
        Start-Sleep -Milliseconds 500
    }

    if ($BackendProc.HasExited -and ($BackendProc.ExitCode -ne 0)) {
        Write-VnLine -Color "Red" -Text @"
[Dừng sớm] Tiến trình Backend đã kết thúc với mã thoát $($BackendProc.ExitCode).
"@
        $ExitCode = $BackendProc.ExitCode
    }
    elseif ($FrontendProc.HasExited -and ($FrontendProc.ExitCode -ne 0)) {
        Write-VnLine -Color "Red" -Text @"
[Dừng sớm] Tiến trình Frontend đã kết thúc với mã thoát $($FrontendProc.ExitCode).
"@
        $ExitCode = $FrontendProc.ExitCode
    }
}
finally {
    Write-VnLine -Color "Yellow" -Text @"
Đang dọn dẹp các tiến trình con (Backend và Frontend)...
"@
    foreach ($Proc in @($FrontendProc, $BackendProc)) {
        if ($null -ne $Proc) {
            try {
                & taskkill /PID $Proc.Id /T /F 2>$null | Out-Null
            }
            catch {
                # Ignore if child process already exited.
            }
        }
    }
}

exit $ExitCode
