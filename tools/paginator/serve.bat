@echo off
REM =============================================================================
REM VV paginator - local server launcher (double-click to start)
REM
REM  KEEP THIS WINDOW OPEN for the ENTIRE measurement session.
REM  Do NOT close it until you are done. To stop the server: press Ctrl+C.
REM =============================================================================

cd /d "%~dp0"

REM Detect the active LAN IPv4 (the Up adapter that has a default gateway)
set "IP="
for /f "delims=" %%i in ('powershell -NoProfile -Command "Get-NetIPConfiguration ^| Where-Object { $_.IPv4DefaultGateway -ne $null -and $_.NetAdapter.Status -eq 'Up' } ^| Select-Object -First 1 -ExpandProperty IPv4Address ^| Select-Object -ExpandProperty IPAddress" 2^>nul') do set "IP=%%i"

echo ============================================================
echo   VV paginator server starting...
echo   Desktop browser:  http://localhost:8000/index.html
if defined IP (
  echo   Head-mounted / handheld over LAN:  http://%IP%:8000/index.html
) else (
  echo   ^(Could not detect LAN IP - check your network connection.^)
)
echo   Bind: 0.0.0.0 ^(IPv4^)   Port: 8000
echo   Stop: Ctrl+C   ^|   Keep this window OPEN during measurement.
echo ============================================================

REM Python 3 launcher: "python" on most installs; falls back to the "py" launcher
where python >nul 2>nul && (
  python -m http.server 8000 --bind 0.0.0.0
) || (
  py -3 -m http.server 8000 --bind 0.0.0.0
)
