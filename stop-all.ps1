$ErrorActionPreference = "Stop"

function Stop-PortProcess {
    param([int]$Port)

    $portPattern = ":{0}$" -f $Port
    $connections = netstat -ano |
        Select-String (":{0}\s" -f $Port) |
        ForEach-Object {
            $parts = ($_ -replace '^\s+', '') -split '\s+'
            if ($parts.Count -ge 5 -and $parts[1] -match $portPattern -and $parts[3] -eq "LISTENING" -and $parts[4] -ne "0") {
                $parts[4]
            }
        } |
        Sort-Object -Unique

    if (-not $connections) {
        Write-Host "No process found on port $Port"
        return
    }

    foreach ($processId in $connections) {
        try {
            Stop-Process -Id $processId -Force
            Write-Host "Stopped process $processId on port $Port"
        } catch {
            Write-Host ("Failed to stop process {0} on port {1}: {2}" -f $processId, $Port, $_.Exception.Message)
        }
    }
}

Stop-PortProcess -Port 5173
Stop-PortProcess -Port 8000
