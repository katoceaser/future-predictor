# Monthly 2028 forecast: refresh this month's pages, predict, fingerprint, and commit the result.
# Run by the Windows scheduled task "Future Predictor monthly forecast". Log: data\forecast-monthly.log
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $here
$env:PYTHONIOENCODING = 'utf-8'
# This copy runs on the original owner's PC against Ollama on the Minisforum (over Tailscale).
$env:PREDICTOR_PROVIDER = 'ollama'
$env:PREDICTOR_MODEL_URL = 'http://100.83.181.11:11434'
$env:PREDICTOR_MODEL = 'gemma4:26b'
$log = 'data\forecast-monthly.log'
"=== $(Get-Date -Format s)" | Out-File -Append $log
python -m predictor forecast *>> $log
if ($LASTEXITCODE -ne 0) { "forecast failed" | Out-File -Append $log; exit 1 }
git add forecasts results *>> $log
git commit -q -m "Monthly 2028 forecast $(Get-Date -Format yyyy-MM-dd)`n`nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" *>> $log
"done" | Out-File -Append $log
