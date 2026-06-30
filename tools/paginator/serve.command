#!/bin/bash
# =============================================================================
# MCVV-PH Paginator — local server launcher (double-click to start)
#
#  KEEP THIS TERMINAL WINDOW OPEN for the ENTIRE measurement session.
#  Do NOT close it until you are done. To stop the server: press Ctrl+C.
#
#  NOTE on "Connection reset by peer" messages:
#    These are NORMAL. They appear when Apple Vision Pro's Safari drops the
#    connection on its own (tab recycled / app switched away). It is NOT a
#    server error — the server process is unaffected and keeps running.
#    You can safely ignore this scroll. The keep-alive layer in index.html
#    plus localStorage progress-save means the page resumes where you left off.
# =============================================================================

# cd to this script's own directory (no hard-coded absolute path)
cd "$(dirname "$0")" || exit 1

# Print the Mac's current LAN IP and the full address to type/confirm in AVP
IP="$(ipconfig getifaddr en0 2>/dev/null)"
if [ -z "$IP" ]; then
  IP="$(ipconfig getifaddr en1 2>/dev/null)"
fi
echo "============================================================"
echo "  MCVV-PH Paginator server starting..."
if [ -n "$IP" ]; then
  echo "  Open in Apple Vision Pro Safari:"
  echo "      http://$IP:8000/index.html"
else
  echo "  (Could not detect LAN IP via en0/en1 — check Wi-Fi connection.)"
fi
echo "  Bind: 0.0.0.0 (IPv4)   Port: 8000"
echo "  Stop: Ctrl+C   |   Keep this window OPEN during measurement."
echo "============================================================"

# Explicitly bind IPv4 (0.0.0.0) to avoid the ':: ' IPv6-only bind issue
exec python3 -m http.server 8000 --bind 0.0.0.0
