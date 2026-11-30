# Wi-Fi Speed Test for VioletOS

Measure download speed in Mbps and server response time in milliseconds from a VioletOS phone. The app samples public compressed indexes over HTTP from the Debian and Ubuntu package mirrors, with a CacheFly test file as fallback. It reads up to 10 MB per server. Results describe the connection to the server shown.

## Violet App Store

Place this README, `main.py`, `app.txt`, and `manifest.txt` at the root of a public GitHub repository. Add the exact GitHub repository topic `violetos`.

Open Violet App Store on the phone, select the repository, and tap **Get**. The phone supplies Python and the VioletOS library. When you first run a speed test, allow network access so the app can reach the test server.

- `main.py` contains the complete Python app.
- `app.txt` sets the title shown on Home.
- `manifest.txt` declares the network capability.
