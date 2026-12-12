<#
.SYNOPSIS
  Send one or more U-Boot commands over the CH340 serial port and capture responses.

.DESCRIPTION
  Opens the CH340 port (auto-detected if -Port empty) at 115200 8N1, then for each line
  in -CommandFile: sends the line + CR, waits for the next => prompt and logs the response.
  Stops the batch on read errors or timeout.

  ASCII-only so file encoding/code page never breaks parsing.

  Start at an idle U-Boot prompt. The script transmits the lines from the command file.

.EXAMPLE
  powershell -File tools\serial_command.ps1 -CommandFile cmds.txt
#>
param(
  [Parameter(Mandatory = $true)][string]$CommandFile,
  [string]$Port = "",
  [int]$Baud = 115200,
  [string]$OutFile = "",
  [int]$MaxMs = 6000
)

$ErrorActionPreference = 'Stop'

function Find-CH340Port {
  $devices = @(Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue |
         Where-Object { $_.Name -match 'CH340|USB-SERIAL' -and $_.Name -match '\((COM\d+)\)' })
  if ($devices.Count -gt 1) { throw "Multiple serial adapters found. Specify -Port." }
  $dev = $devices | Select-Object -First 1
  if ($dev -and $dev.Name -match '\((COM\d+)\)') { return $Matches[1] }
  return $null
}

. (Join-Path $PSScriptRoot "serial_prompt.ps1")

if (-not (Test-Path -LiteralPath $CommandFile -PathType Leaf)) { Write-Error "No command file: $CommandFile"; exit 1 }
$commands = Get-Content -LiteralPath $CommandFile | Where-Object { $_.Trim() -ne "" }

if (-not $OutFile) {
  $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
  $OutFile = Join-Path (Get-Location) "uart-cmd-$stamp.log"
}

$p = if ($Port) { $Port } else { Find-CH340Port }
if (-not $p) { Write-Error "CH340 port not found"; exit 1 }

$sp = New-Object System.IO.Ports.SerialPort $p, $Baud, ([System.IO.Ports.Parity]::None), 8, ([System.IO.Ports.StopBits]::One)
$sp.Handshake = [System.IO.Ports.Handshake]::None
$sp.ReadTimeout = 200
$sp.WriteTimeout = 1000
$sp.NewLine = "`r"
$sp.DtrEnable = $false
$sp.RtsEnable = $false
try { $sp.Open() } catch { Write-Error "Cannot open ${p}: $_"; exit 1 }

$sw = [System.IO.StreamWriter]::new($OutFile, $true)
$sw.AutoFlush = $true

try {
  $sp.DiscardInBuffer()
  foreach ($cmd in $commands) {
    if ($cmd -match '[^ -~]') { throw "Commands must be printable ASCII." }
    $hdr = "`n===== CMD: $cmd ====="
    Write-Host $hdr; $sw.Write($hdr + "`r`n")
    $sp.Write($cmd + "`r")
    Wait-SerialPrompt -Serial $sp -Log $sw -MaxMs $MaxMs
  }
} finally {
  $sw.Close()
  try { if ($sp.IsOpen) { $sp.Close() } } catch {}
  Write-Host "`n--- Log: $OutFile ---"
}
