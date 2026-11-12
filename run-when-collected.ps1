# Waits for "predictor collect" to finish, retries failures once, then runs the full backtest.
# Output: data\after-collect.log and results\scoreboard.md
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $here
$env:PYTHONIOENCODING = 'utf-8'
while (Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match 'predictor collect' }) { Start-Sleep 60 }
python -m predictor collect *>> data\after-collect.log
python -m predictor backtest --models "gemma4:26b,gemma4:26b+evidence" *>> data\after-collect.log
"finished $(Get-Date -Format s)" | Out-File -Append data\after-collect.log
