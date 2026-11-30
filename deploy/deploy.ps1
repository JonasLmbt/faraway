# Upload the current code to the server and rebuild the container.
# Run from the project root:   powershell -File deploy\deploy.ps1
$ErrorActionPreference = "Stop"
$server = "jonas@ssh.lmbt.app"
$archive = Join-Path $env:TEMP "faraway-deploy.tar.gz"

tar --exclude=__pycache__ -czf $archive cards.xlsx pyproject.toml src deploy
scp $archive "${server}:/tmp/faraway-deploy.tar.gz"
# rm -rf src first, so files deleted locally also disappear on the server
ssh $server "mkdir -p ~/faraway && rm -rf ~/faraway/src && tar -xzf /tmp/faraway-deploy.tar.gz -C ~/faraway && rm /tmp/faraway-deploy.tar.gz && cd ~/faraway/deploy && docker compose up -d --build"
Remove-Item $archive
Write-Host "Deployed: https://faraway.lmbt.app"
