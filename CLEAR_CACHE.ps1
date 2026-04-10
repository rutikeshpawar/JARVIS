# Run this in PowerShell from your jarvis-omega-v2 directory
# Clears all Python __pycache__ folders so new .py files take effect

Write-Host "Clearing Python cache..." -ForegroundColor Yellow
Get-ChildItem -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
Write-Host "Cache cleared!" -ForegroundColor Green
Write-Host "Now restart JARVIS and click RE-RUN" -ForegroundColor Cyan
