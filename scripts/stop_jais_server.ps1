Get-Process llama-server -ErrorAction SilentlyContinue | Stop-Process -Force
Write-Output "stopped"