import array
import ctypes
import json
import platform
import queue
import subprocess
import sys
import time
from typing import Optional

import sounddevice as sd
from vosk import Model, KaldiRecognizer

OPERATING_SYSTEM = platform.system()
SAMPLE_RATE = 16000
WAKE_TIMEOUT = 10
INPUT_GAIN = 2.0
WAKE_GRAMMAR = '["hi youtube", "[unk]"]'
COMMAND_GRAMMAR = '["next", "next video", "previous", "pause", "play", "[unk]"]'
WINDOWS_MEDIA_KEYS = {
    "next": 0xB0,
    "previous": 0xB1,
    "pause": 0xF8,
    "play": 0xFA,
}
MEDIA_COMMANDS = (
    ("next", "Next video"),
    ("previous", "Previous video"),
    ("pause", "Pause"),
    ("play", "Play"),
)
audio_queue: queue.Queue[bytes] = queue.Queue()

def amplify_audio(data: bytes) -> bytes:
    samples = array.array("h")
    samples.frombytes(data)
    for index, sample in enumerate(samples):
        samples[index] = max(-32768, min(32767, round(sample * INPUT_GAIN)))
    return samples.tobytes()

def audio_callback(indata, *callback_args) -> None:
    status = callback_args[-1]
    if status:
        print(status, file=sys.stderr)
    audio_queue.put(amplify_audio(bytes(indata)))

def firefox_player() -> Optional[str]:
    res = subprocess.run(["playerctl", "-l"], capture_output=True, text=True)
    for player in res.stdout.splitlines():
        if player.lower() == "firefox" or player.lower().startswith("firefox."):
            return player
    return None

def send_windows_media_key(action: str) -> None:
    key = WINDOWS_MEDIA_KEYS[action]
    keybd_event = ctypes.windll.user32.keybd_event
    keybd_event(key, 0, 0, 0)
    keybd_event(key, 0, 0x0002, 0)

def is_firefox_active() -> bool:
    if OPERATING_SYSTEM == "Windows":
        result = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq firefox.exe", "/FO", "CSV", "/NH"],
            capture_output=True,
            text=True,
            check=True,
        )
        return "firefox.exe" in result.stdout.lower()
    if OPERATING_SYSTEM != "Linux":
        raise RuntimeError(f"Unsupported operating system: {OPERATING_SYSTEM}")
    return firefox_player() is not None

def media_action(action: str) -> None:
    if OPERATING_SYSTEM == "Windows":
        send_windows_media_key(action)
        return
    if OPERATING_SYSTEM != "Linux":
        raise RuntimeError(f"Unsupported operating system: {OPERATING_SYSTEM}")

    player = firefox_player()
    if player is None:
        print("Firefox media player is no longer available.", file=sys.stderr)
        return
    subprocess.run(["playerctl", f"--player={player}", action], check=False)

def speak(text: str) -> None:
    if OPERATING_SYSTEM == "Windows":
        escaped_text = text.replace("'", "''")
        command = (
            "Add-Type -AssemblyName System.Speech; "
            "$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"$synth.Speak('{escaped_text}')"
        )
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
            check=True,
        )
        return
    if OPERATING_SYSTEM != "Linux":
        raise RuntimeError(f"Unsupported operating system: {OPERATING_SYSTEM}")
    subprocess.run(["spd-say", "--wait", text], check=True)

def clear_audio_queue() -> None:
    while True:
        try:
            audio_queue.get_nowait()
        except queue.Empty:
            return

def listen_for_text(recognizer: KaldiRecognizer, timeout: float) -> Optional[str]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        remaining = deadline - time.monotonic()
        try:
            data = audio_queue.get(timeout=min(2, remaining))
        except queue.Empty:
            continue

        if recognizer.AcceptWaveform(data):
            text = json.loads(recognizer.Result()).get("text", "").lower()
            if text:
                print(f"Heard: {text}")
                return text
    return None

def media_action_for_text(text: str) -> bool:
    for action, label in MEDIA_COMMANDS:
        if action in text:
            print(f"-> {label}")
            media_action(action)
            return True
    return False

def main() -> None:
    print("Loading offline Vosk model...")
    model = Model(model_name="vosk-model-small-en-us-0.15")
    wake_recognizer = KaldiRecognizer(model, SAMPLE_RATE, WAKE_GRAMMAR)
    command_recognizer = KaldiRecognizer(
        model,
        SAMPLE_RATE,
        COMMAND_GRAMMAR,
    )
    print("Ready! Say 'Hi YouTube' to start.")

    while True:
        if not is_firefox_active():
            time.sleep(3)
            continue

        clear_audio_queue()

        with sd.RawInputStream(
            samplerate=SAMPLE_RATE,
            blocksize=8000,
            dtype="int16",
            channels=1,
            callback=audio_callback,
        ):
            while is_firefox_active():
                text = listen_for_text(wake_recognizer, timeout=2)
                if text != "hi youtube":
                    continue

                speak("Yes, I'm listening.")
                clear_audio_queue()

                print(f"Waiting up to {WAKE_TIMEOUT} seconds for a command...")
                command_recognizer.Reset()
                deadline = time.monotonic() + WAKE_TIMEOUT
                while is_firefox_active() and time.monotonic() < deadline:
                    text = listen_for_text(
                        command_recognizer,
                        timeout=deadline - time.monotonic(),
                    )
                    if text is None:
                        break
                    if media_action_for_text(text):
                        break

                if time.monotonic() >= deadline:
                    print("No command heard; returning to wake-word mode.")
                clear_audio_queue()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")

