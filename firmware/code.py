import os
import random
import time
import audiomp3
import audiopwmio
import board
import digitalio

# --- Pin configuration ---
# GP0 (Pin 1) -> RC low-pass filter (1 kOhm, 10 nF) -> PAM8403 L input
audio = audiopwmio.PWMAudioOut(board.GP0)

# GP15 (Pin 20) -> 470 Ohm -> BC337 NPN base (low-side motor switch)
motor = digitalio.DigitalInOut(board.GP15)
motor.direction = digitalio.Direction.OUTPUT
motor.value = False

# GP16 (Pin 21) -> Foot push-button via 10 kOhm / 10 kOhm divider (active high)
button = digitalio.DigitalInOut(board.GP16)
button.direction = digitalio.Direction.INPUT
button.pull = None

# Onboard status LED
led = digitalio.DigitalInOut(board.LED)
led.direction = digitalio.Direction.OUTPUT
led.value = False

# --- Per-track actuation schedules: list of (start_s, end_s) intervals ---
# [] = motor stays off | track omitted = motor runs continuously
# Generate entries offline with tools/generate_choreography.py
CHOREOGRAPHIES = {
    "/track_01.mp3": [(5.5, 31.0)],
    "/track_02.mp3": [(12.5, 84.0)],
    "/track_03.mp3": [],
    "/track_04.mp3": [(29.0, 90.5)],
}


def is_motor_active(intervals, elapsed_s):
    if intervals is None:
        return True
    for start_s, end_s in intervals:
        if start_s <= elapsed_s <= end_s:
            return True
    return False


# --- Auto-index MP3 files in CIRCUITPY root (ignore hidden OS files) ---
tracks = sorted(
    "/" + name
    for name in os.listdir("/")
    if name.lower().endswith(".mp3") and not name.startswith(".")
)

if not tracks:
    while True:
        led.value = not led.value
        time.sleep(0.2)

track_index = None
decoder = None

# Startup ready blink
led.value = True
time.sleep(0.3)
led.value = False

while True:
    # Active-high trigger with 40 ms software debounce
    if button.value:
        time.sleep(0.04)
        if button.value:
            # Fisher-Yates shuffle on first press using HW RNG + press timing
            if track_index is None:
                seed = (
                    int.from_bytes(os.urandom(4), "big") ^ time.monotonic_ns()
                ) & 0x7FFFFFFF
                random.seed(seed)
                for i in range(len(tracks) - 1, 0, -1):
                    j = random.randrange(i + 1)
                    tracks[i], tracks[j] = tracks[j], tracks[i]
                track_index = 0

            track_path = tracks[track_index]
            track_index = (track_index + 1) % len(tracks)

            with open(track_path, "rb") as mp3_file:
                # Reuse a single MP3Decoder instance to avoid RAM fragmentation
                if decoder is None:
                    decoder = audiomp3.MP3Decoder(mp3_file)
                else:
                    decoder.file = mp3_file

                intervals = CHOREOGRAPHIES.get(track_path.lower(), None)

                led.value = True
                start_time = time.monotonic()
                motor.value = is_motor_active(intervals, 0.0)
                audio.play(decoder)

                # Wait for button release while keeping actuation updated
                while button.value and audio.playing:
                    motor.value = is_motor_active(
                        intervals, time.monotonic() - start_time
                    )
                    time.sleep(0.02)
                time.sleep(0.15)

                # Track playback loop (second press stops audio and motor)
                while audio.playing:
                    motor.value = is_motor_active(
                        intervals, time.monotonic() - start_time
                    )

                    if button.value:
                        time.sleep(0.04)
                        if button.value:
                            audio.stop()
                            while button.value:
                                time.sleep(0.02)
                            break
                    time.sleep(0.02)

                audio.stop()

            motor.value = False
            led.value = False
            time.sleep(0.25)

    time.sleep(0.02)
