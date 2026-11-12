# Monthly 2028 forecast: refresh this month's pages, predict, fingerprint, and commit the result.
# Run by the Windows scheduled task "Future Predictor monthly forecast". Log: data\forecast-monthly.log
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $here
$env:PYTHONIOENCODING = 'utf-8'
$log = 'data\forecast-monthly.log'
"=== $(Get-Date -Format s)" | Out-File -Append $log
python -m predictor forecast *>> $log
if ($LASTEXITCODE -ne 0) { "forecast failed" | Out-File -Append $log; exit 1 }
git add forecasts *>> $log
git commit -q -m "Monthly 2028 forecast $(Get-Date -Format yyyy-MM-dd)`n`nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" *>> $log
"done" | Out-File -Append $log
