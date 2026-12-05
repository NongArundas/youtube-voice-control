# YouTube Voice Control

A small voice controller for YouTube using offline speech recognition with Vosk.

## What it does

1. Waits for the wake phrase **"Hi YouTube"**.
2. Replies, **"Yes, I'm listening."**
3. Listens for one command for up to 10 seconds: `next`, `previous`, `pause`, or `play`.
4. Returns to waiting for the wake phrase.

## Requirements

- Python
- The Python packages in [`requirements.txt`](./requirements.txt)
- A working microphone selected as the operating system's default input
- Firefox with YouTube open

The Vosk model `vosk-model-small-en-us-0.15` is downloaded automatically the first time the script runs if it is not already in Vosk's model cache. An internet connection is needed for that first download; speech recognition runs offline afterward.

### Linux

Install the system commands `playerctl` and `spd-say` (provided by Speech Dispatcher). On Debian or Ubuntu:

```bash
sudo apt install playerctl speech-dispatcher
```

Run the app from your desktop user session so it can access Firefox's media player:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python voice_control.py
```

### Windows

PowerShell and Windows speech synthesis are used for the spoken reply. Media commands are sent as Windows media keys to the active media session; Firefox/YouTube must be the active media player.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe voice_control.py
```

## Microphone level

The script uses the default input device and applies `INPUT_GAIN = 2.0` in `voice_control.py`. Select the correct microphone and adjust its input level in system sound settings first. If audio becomes distorted, lower `INPUT_GAIN`; if it is still too quiet, increase it gradually.
