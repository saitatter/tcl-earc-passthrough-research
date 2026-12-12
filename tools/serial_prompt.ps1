function Wait-SerialPrompt {
  param($Serial, $Log, [int]$MaxMs)

  $timer = [System.Diagnostics.Stopwatch]::StartNew()
  $tail = ""
  while ($timer.ElapsedMilliseconds -lt $MaxMs) {
    $chunk = $Serial.ReadExisting()
    if ($chunk) {
      Write-Host -NoNewline $chunk
      $Log.Write($chunk)
      $tail += $chunk
      if ($tail -match '(?:^|[\r\n])=>[ \t]*\z') { return }
      if ($tail.Length -gt 64) { $tail = "..." + $tail.Substring($tail.Length - 64) }
    }
    Start-Sleep -Milliseconds 25
  }
  throw "No U-Boot prompt within $MaxMs ms. Stopping command batch."
}
