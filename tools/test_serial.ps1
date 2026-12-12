$ErrorActionPreference = "Stop"
foreach ($file in "serial_command", "serial_interrupt", "serial_prompt") {
  $errors = $null
  $tokens = $null
  $path = Join-Path $PSScriptRoot "$file.ps1"
  [void][System.Management.Automation.Language.Parser]::ParseFile($path, [ref]$tokens, [ref]$errors)
  if ($errors.Count) { throw $errors[0] }
}
. (Join-Path $PSScriptRoot "serial_prompt.ps1")
$port = [PSCustomObject]@{ Chunks = [System.Collections.Queue]::new() }
$port | Add-Member ScriptMethod ReadExisting {
  if ($this.Chunks.Count) { return $this.Chunks.Dequeue() }
  return ""
}
$port.Chunks.Enqueue("ok" + [Environment]::NewLine + "=")
$port.Chunks.Enqueue("> ")
$log = [System.IO.StringWriter]::new()
Wait-SerialPrompt $port $log 1000
if (-not $log.ToString().EndsWith("=> ")) { throw "Missing split prompt" }
$port.Chunks.Enqueue("value => pending")
try {
  Wait-SerialPrompt $port $log 100
  throw "Missing prompt accepted"
} catch {
  if ($_.Exception.Message -notlike "No U-Boot prompt*") { throw }
}
Write-Host "Serial tests passed"
