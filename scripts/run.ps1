Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
& '.\.venv\Scripts\python.exe' -m flask --app app:create_app run --host 127.0.0.1 --port 5000 --no-debugger --no-reload
