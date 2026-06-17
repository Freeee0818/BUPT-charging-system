$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $root "charging-system-backend"
$frontendDir = Join-Path $root "charging-system-frontend"
$logsDir = Join-Path $root "logs"
$localNodeDir = Join-Path $root "tools\node-v24.16.0-win-x64"
$pythonExe = "python"
$nodeExe = Join-Path $localNodeDir "node.exe"
$npmCmd = Join-Path $localNodeDir "npm.cmd"
$frontendServer = Join-Path $frontendDir "serve-dist.mjs"

New-Item -ItemType Directory -Path $logsDir -Force | Out-Null

function Test-PortListening {
    param([int]$Port)

    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $async = $client.BeginConnect("127.0.0.1", $Port, $null, $null)
        if (-not $async.AsyncWaitHandle.WaitOne(500, $false)) {
            return $false
        }
        $client.EndConnect($async)
        return $true
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

function Wait-ForPortListening {
    param(
        [int]$Port,
        [int]$TimeoutSeconds = 30
    )

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-PortListening -Port $Port) {
            return $true
        }
        Start-Sleep -Milliseconds 500
    }

    return $false
}

function Start-Backend {
    if (Test-PortListening -Port 8000) {
        Write-Host "Backend already listening on http://127.0.0.1:8000"
        return
    }

    Write-Host "Starting backend on http://127.0.0.1:8000 ..."
    Start-Process -FilePath $pythonExe `
        -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
        -WorkingDirectory $backendDir `
        -RedirectStandardOutput (Join-Path $logsDir "backend.log") `
        -RedirectStandardError (Join-Path $logsDir "backend.err.log") `
        -WindowStyle Hidden | Out-Null

    if (-not (Wait-ForPortListening -Port 8000 -TimeoutSeconds 30)) {
        throw "Backend failed to start on port 8000."
    }
}

function Reset-BackendClockToRealtime {
    try {
        Invoke-RestMethod `
            -Uri "http://127.0.0.1:8000/dev/time/reset" `
            -Method Post `
            -ContentType "application/json" `
            -Body '{"start_time":null}' | Out-Null
        Write-Host "Backend clock reset to realtime mode."
    } catch {
        Write-Warning "Backend started, but failed to reset clock mode: $($_.Exception.Message)"
    }
}

function Start-Frontend {
    if (-not (Test-Path $nodeExe)) {
        throw "Local Node runtime not found: $nodeExe"
    }

    if (-not (Test-Path $frontendServer)) {
        throw "Frontend static server not found: $frontendServer"
    }

    if (-not (Test-Path (Join-Path $frontendDir "dist\index.html"))) {
        throw "Frontend dist not found. Run npm run build in charging-system-frontend first."
    }

    if (Test-PortListening -Port 5173) {
        Write-Host "Frontend already listening on http://127.0.0.1:5173"
        return
    }

    Write-Host "Starting frontend static server on http://127.0.0.1:5173 ..."
    Start-Process -FilePath $nodeExe `
        -ArgumentList $frontendServer `
        -WorkingDirectory $frontendDir `
        -RedirectStandardOutput (Join-Path $logsDir "frontend.log") `
        -RedirectStandardError (Join-Path $logsDir "frontend.err.log") `
        -WindowStyle Hidden | Out-Null

    if (-not (Wait-ForPortListening -Port 5173 -TimeoutSeconds 30)) {
        throw "Frontend failed to start on port 5173."
    }
}

Start-Backend
Reset-BackendClockToRealtime
Start-Frontend

Write-Host ""
Write-Host "All services are up:"
Write-Host "Frontend: http://127.0.0.1:5173"
Write-Host "Backend:  http://127.0.0.1:8000"
