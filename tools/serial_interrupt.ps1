<#
.SYNOPSIS
  Catch the U-Boot autoboot window: continuously send a key (CR) while capturing,
  so the "Hit any key to stop autoboot" countdown is interrupted and we land at the
  U-Boot prompt. Logs everything received.

.DESCRIPTION
  Opens the CH340 port (auto-detected if -Port empty) at 115200 8N1.
  Sends CR while waiting for autoboot and stops transmitting when the U-Boot
  prompt appears. An empty line can repeat the last command in U-Boot.

  Resilient to a brief adapter drop (re-finds CH340 and reopens).
  ASCII-only so encoding/code-page never breaks parsing.

  Use: start this while the TV is off or in standby, then power it on. Read the
  log; U-Boot waits at the prompt indefinitely once autoboot is stopped.

.EXAMPLE
  powershell -File tools\serial_interrupt.ps1 -Seconds 60
#>
param(
  [string]$Port = "",
  [int]$Baud = 115200,
  [string]$OutFile = "",
  [int]$Seconds = 60,
  [int]$IntervalMs = 30
)

function Find-CH340Port {
  $devices = @(Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue |
         Where-Object { $_.Name -match 'CH340|USB-SERIAL' -and $_.Name -match '\((COM\d+)\)' })
  if ($devices.Count -gt 1) { throw "Multiple serial adapters found. Specify -Port." }
  $dev = $devices | Select-Object -First 1
  if ($dev -and $dev.Name -match '\((COM\d+)\)') { return $Matches[1] }
  return $null
}

if (-not $OutFile) {
  $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
  $OutFile = Join-Path (Get-Location) "uart-interrupt-$stamp.log"
}

Write-Host "Interrupt+capture. Log: $OutFile. Sending CR every ${IntervalMs}ms."
Write-Host "Power on the TV from standby now."

$deadline = (Get-Date).AddSeconds($Seconds)
$sw = [System.IO.StreamWriter]::new($OutFile, $true)
$sw.AutoFlush = $true
$total = 0
$promptTail = ''
$promptFound = $false

try {
  while ((Get-Date) -lt $deadline -and -not $promptFound) {
    $p = if ($Port) { $Port } else { Find-CH340Port }
    if (-not $p) { Start-Sleep -Milliseconds 300; continue }

    $sp = New-Object System.IO.Ports.SerialPort $p, $Baud, ([System.IO.Ports.Parity]::None), 8, ([System.IO.Ports.StopBits]::One)
    $sp.Handshake = [System.IO.Ports.Handshake]::None
    $sp.ReadTimeout = 200
    $sp.WriteTimeout = 500
    $sp.NewLine = "`r"
    $sp.DtrEnable = $false
    $sp.RtsEnable = $false
    try { $sp.Open() } catch { $sp.Dispose(); Start-Sleep -Milliseconds 300; continue }

    Write-Host "[opened $p]"
    try {
      while ((Get-Date) -lt $deadline -and $sp.IsOpen -and -not $promptFound) {
        $chunk = $sp.ReadExisting()
        if ($chunk) {
          Write-Host -NoNewline $chunk
          $sw.Write($chunk)
          $total += $chunk.Length
          $promptTail += $chunk
          $promptFound = $promptTail -match '(?m)(?:^|[\r\n])=>\s*$'
          if ($promptTail.Length -gt 32) {
            $promptTail = $promptTail.Substring($promptTail.Length - 32)
          }
        }
        if (-not $promptFound) {
          try { $sp.Write("`r") } catch [TimeoutException] { }
        }
        Start-Sleep -Milliseconds $IntervalMs
      }
    } catch {
      Write-Host "[port dropped: $($_.Exception.Message) - reopening...]"
    } finally {
      $sp.Dispose()
    }
    Start-Sleep -Milliseconds 300
  }
} finally {
  $sw.Close()
  Write-Host "--- done. Bytes received: $total. Log: $OutFile ---"
}

if (-not $promptFound) { throw "U-Boot prompt not observed. See $OutFile." }
