param(
  [string]$Model = "D:\AI\Models\gguf\jais-3-7b\Jais-3-7B-Q6_K.gguf",
  [string]$LlamaServer = "D:\AI\tools\llama-bin\llama-server.exe",
  [int]$Port = 8089
)
$ErrorActionPreference = "Stop"
Start-Process -FilePath $LlamaServer -ArgumentList @(
  '-m', $Model,
  '--host','127.0.0.1',
  '--port',"$Port",
  '-c','4096',
  '-ngl','99',
  '--parallel','1'
) -WindowStyle Hidden -PassThru | Select-Object Id,ProcessName
Write-Output "Starting Jais server on http://127.0.0.1:$Port"