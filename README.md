# Audio-Reactive Santa Retrofit (Raspberry Pi Pico 2)
![Platform](https://img.shields.io/badge/platform-Raspberry%20Pi%20Pico%202-green)
![Language](https://img.shields.io/badge/language-CircuitPython-blue)
![DSP](https://img.shields.io/badge/DSP-Offline-orange)
![Budget](https://img.shields.io/badge/budget-%E2%82%AC23.97-success)
![Christmas](https://img.shields.io/badge/Christmas-Production%20Ready-red)

> *Swapping the brain of a discounted €8.99 violin-playing Santa with a Raspberry Pi Pico 2 for a €30 Secret Santa, and writing an offline DSP pipeline so it dances to the beat.*

Hardware retrofit and offline audio-to-motion pipeline for a commercial motorised animatronic figure, built as a **Secret Santa gift under a strict €30 budget** to replace the factory jingle with custom tracks and friend-group inside jokes.

To stay under budget without turning this into a breadboard dangling out of Santa's trousers, the project reuses the original plush chassis, DC gearmotor, speaker, battery box, and switches, swaps the sealed OEM blob PCB for a **Raspberry Pi Pico 2** running **CircuitPython**, salvages discrete passives from the spare-parts bin, and offloads audio analysis to a lightweight Python/FFmpeg script.

| 1. The Donor (€8.99, on sale) | 2. Open-Heart Surgery | 3. Pico 2 Brain Transplant |
| :---: | :---: | :---: |
| <img src="docs/images/original.jpeg" alt="Original donor animatronic" height="320"/> | <img src="docs/images/teardown.jpeg" alt="Internal teardown and wiring" height="320"/> | <img src="docs/images/pico2_integration.jpeg" alt="Raspberry Pi Pico 2 integration" height="320"/> |

## Project Context & Constraints

- **Budget cap:** €30 total (strict gift-exchange rule).
- **Drop-in mechanical constraint:** Kept the original shell, DC gearmotor, speaker, 3× AA holder, power switch, and foot button intact; replaced only the epoxy-blob OEM control board.
- **No runtime DSP overhead:** Audio-to-motion schedules are computed offline. Running real-time FFTs on a microcontroller just to make a plush Santa wiggle felt spiritually wrong, even for this project.
- **Recipient-friendly operation:** Adding or swapping songs must work over USB drag-and-drop with zero compiler toolchain required.

## Overview

- **Embedded Firmware (`firmware/code.py`):** Autonomous MP3 playback and timed motor actuation on a Raspberry Pi Pico 2 (CircuitPython), with RAM-efficient decoder reuse, Fisher–Yates playlist shuffling, active-high software debouncing, and onboard LED diagnostics.
- **Offline DSP Pipeline (`tools/generate_choreography.py`):** Zero-third-party-dependency Python script (standard library + `ffmpeg`) that extracts bass-weighted RMS energy envelopes, applies moving-average smoothing and robust percentile thresholding, and exports motor actuation intervals with mechanical lead-time compensation.

## Hardware Architecture

The original control board was removed while preserving the mechanical linkage, DC gearmotor, speaker, 3× AA battery holder (4.5 V nominal), main ON/OFF switch, and foot push-button. Every component was carefully selected to maximise the ratio of engineering effort to actual Christmas usefulness.

### Bill of Materials & Cost Breakdown

| Component | Specification / Notes | Source | Est. Cost (€) |
| :--- | :--- | :--- | ---: |
| Donor animatronic figure | Chassis, DC gearmotor, speaker, switches, 3× AA holder | Purchased (on sale) | 8.99 |
| Microcontroller | Raspberry Pi Pico 2 (RP2350, CircuitPython) | Purchased | 9.49 |
| Audio amplifier | PAM8403 Class-D module (mono channel used) | Purchased | 2.99 |
| Motor driver & protection | BC337 NPN transistor, 470 Ω resistor, 1N4007 flyback diode, 100 nF (`104`) EMI capacitor | On hand (est.) | 0.50 |
| Trigger level-shifter | 2× 10 kΩ resistive voltage divider (4.5 V → ≈ 2.25 V) | On hand (est.) | 0.10 |
| Power & audio passives | 470 µF / 10 V bulk capacitor (`VSYS`), RC low-pass filter (1 kΩ, 10 nF; f<sub>c</sub> ≈ 15.9 kHz) on PWM audio | On hand (est.) | 0.40 |
| Batteries & consumables | 3× AA alkaline cells, hook-up wire, solder | On hand (est.) | 1.50 |
| **Out-of-pocket spend** | *Purchased items only* | | **21.47** |
| **Total BOM value** | *Including estimated unit value of on-hand parts* | | **23.97** |

*Note: Gift wrapping and festive packaging are excluded from this BOM. The remaining €6.03 budget margin has been strategically allocated to wrapping paper, ribbon, and a card stating that the warranty expires on December 26.*

### Pinout

| Pico 2 Pin | GPIO | Function | Connection |
| :--- | :--- | :--- | :--- |
| Pin 39 | `VSYS` | Power Input | +4.5 V rail (3× AA via ON/OFF switch, 470 µF bulk cap) |
| Pin 38 | `GND` | Ground | Common return |
| Pin 1 | `GP0` | PWM Audio Out | RC low-pass filter (1 kΩ, 10 nF) → PAM8403 (L input) → Speaker |
| Pin 20 | `GP15` | Motor Control (Digital Out) | 470 Ω base resistor → BC337 NPN low-side switch → DC Gearmotor |
| Pin 21 | `GP16` | Trigger Button (Input, No Pull) | +4.5 V foot switch → 10 kΩ / 10 kΩ divider → `GP16` (active high) |
| Onboard | `LED` | Status / Diagnostics | Startup ready blink; fast blink if no `.mp3` files found |

![Wiring diagram](docs/images/schematic.svg)

## Real Problems Encountered (and Fixes)

A €9 toy does not get a voltage divider, a flyback diode, and an offline DSP script for fun, each part solved an actual headache (or prevented festive smoke) during the retrofit:

- **The foot button switches +4.5 V instead of GND:** To save wiring and board cost, the OEM manufacturer wired the foot switch directly to the positive battery rail rather than pulling a line down to ground. Feeding that straight into a 3.3 V Pico 2 GPIO (with fresh AA cells sitting around 4.8 V) is a great way to turn Santa into a single-use smoke machine. Fix: a 10 kΩ / 10 kΩ divider (`R1`/`R2`) steps the trigger down to ≈ 2.25 V (safe for 3.3 V logic), with `pull = None` so the Pico's internal pull-down does not load and skew the ratio.
- **Shared-rail sag & motor noise:** Running the brushed DC gearmotor, audio amp, and Pico 2 off the same 3× AA pack causes start-up inrush dips, inductive kickback, and brush whine singing along through the speaker. Fix: a low-side BC337 NPN driver (`R4` = 470 Ω), a 1N4007 flyback diode (`D1`) to keep voltage spikes from murdering the transistor, a 100 nF EMI cap (`C2`) across the motor terminals, and a 470 µF bulk cap (`C1`) on `VSYS` so Santa does not brown out right as the bass drops.
- **PWM audio noise & no DAC budget:** With no onboard DAC or space/budget for an I2S module, raw PWM from `GP0` runs through a spare-parts RC low-pass filter (1 kΩ, 10 nF; f<sub>c</sub> ≈ 15.9 kHz) to tame switching carrier noise before hitting the PAM8403 mono amp (only one channel wired, because Santa only came with one lung).
- **SRAM fragmentation & switch bounce:** Re-instantiating `audiomp3.MP3Decoder` on every press risks a mid-party `MemoryError`, and cheap plush foot switches bounce electrically (turning one stomp into an instant play-then-stop prank). Fix: reuse one decoder instance by swapping `decoder.file`, plus a 40 ms software debounce.
- **Motor chatter & gearbox lag:** Triggering directly off raw volume makes Santa twitch violently on every snare hit and lag behind the beat due to plastic gearbox inertia. Fix: generate schedules offline from a smoothed, bass-weighted RMS envelope, starting each move 0.2 s early (`--lead-time`) to overcome static friction.

## Firmware (`firmware/code.py`)

- Scans `CIRCUITPY` root for `.mp3` files (ignoring hidden `.*` metadata); rapid LED blink if none are found. Santa refuses to perform without a soundtrack.
- Reuses a single `audiomp3.MP3Decoder` instance and tracks playback time via `time.monotonic()`.
- Runs a one-shot `O(n)` Fisher–Yates shuffle on the first press (`os.urandom(4) ^ time.monotonic_ns()`), then cycles modulo `len(tracks)`. Fair enough for party pacing, though once everyone has heard the inside jokes, Santa's setlist enters a deterministic loop.
- Toggles `GP15` from `(start_s, end_s)` intervals in `CHOREOGRAPHIES` (`[]` = off; unmapped = continuous); pressing during playback stops audio and motor immediately.

## Offline Audio-to-Motion Pipeline (`tools/generate_choreography.py`)

Zero third-party Python dependencies (standard library + `ffmpeg`).

1. **Downsample & weight:** Decodes MP3s to 4 kHz mono PCM and computes 0.25 s RMS windows (70% low-pass < 200 Hz + 30% full-band, or `--bass-only`).
2. **Smooth & threshold:** Applies a 5-window moving average (≈ 1.25 s) and triggers relative to the 95th percentile (floor `0.025`) so isolated peaks do not skew sensitivity.
3. **Condition for mechanics:** Merges short pauses (`--merge-gap`), drops tiny bursts (`--min-duration`), and shifts onsets earlier (`--lead-time`, default `0.2 s`).

Santa does not technically follow the beat. He follows a smoothed, bass-weighted RMS envelope which is close enough for a man whose primary logistics strategy is climbing down chimneys.

### Usage

Requires Python 3 and `ffmpeg` available on `PATH`.

```bash
python3 tools/generate_choreography.py track_01.mp3 track_02.mp3 \
  --threshold 0.50 \
  --min-duration 2.0 \
  --merge-gap 1.5 \
  --lead-time 0.2 \
  --plot
```

The script prints a ready-to-paste `CHOREOGRAPHIES` dictionary to `stdout` and an optional second-by-second ASCII energy profile to `stderr` for threshold tuning.

## Quick Start

> [!CAUTION]
> **Always disconnect battery power before plugging in USB.** Make sure the main ON/OFF switch is set to **OFF** (or the 3× AA batteries are removed) whenever the Pico 2 is connected to a computer to upload firmware or `.mp3` files. Powering `VSYS` from the batteries while USB is plugged in is a fast way to fry everything (ask how I know).

### 1. Prepare the Pico 2
- Install CircuitPython on the Raspberry Pi Pico 2.
- Copy `firmware/code.py` to the `CIRCUITPY` root.

### 2. Add your music
- Copy your `.mp3` files to the `CIRCUITPY` root.
- Ensure the files match formats supported by CircuitPython's `audiomp3` decoder (low/standard CBR works best).

### 3. Generate choreography
- Run the offline DSP pipeline:

```bash
python3 tools/generate_choreography.py song.mp3
```
- Paste the generated intervals into `CHOREOGRAPHIES` in `code.py`.

### 4. Let Santa do the rest
- Flip the switch, press the foot button, and let Santa handle the set.

## Known Limitations

- Binary motor switching only (no PWM speed control or soft-start).
- Offline schedules must be pasted manually into `code.py`.
- RMS energy tracks intensity, not true beat grids or BPM.
- Mechanical timing drift increases slightly as AA cells sag toward end-of-life (no closed-loop feedback).
- No power-ORing / reverse-current protection diode on `VSYS`: battery power **must** be switched off before connecting USB (well well well...).
- Zero telemetry. Santa does not report how much joy he has delivered.

## Repository Structure

```text
.
├── firmware/
│   └── code.py                      # CircuitPython firmware for Raspberry Pi Pico 2
├── tools/
│   └── generate_choreography.py     # Offline FFmpeg/Python DSP choreography generator
├── docs/
│   ├── schematic.tex                # CircuiTikZ source for wiring diagram
│   └── images/                      # Photos and rendered schematic
├── .gitignore                       # Excludes *.mp3 (copyright & friend-group privacy)
├── LICENSE
└── README.md
```

## Notes & Future Improvements (Hypothetical — Hardware Deployed!)

The following upgrades were cut due to a hard Secret Santa delivery deadline. Since the animatronic has now been handed over to its new owner, leaving me with zero physical access to the hardware, these remain purely theoretical unless Santa comes back for an RMA:

- Externalise `CHOREOGRAPHIES` to a `choreographies.json` file on `CIRCUITPY` so schedules can be updated without touching `code.py`.
- Replace binary on/off switching on `GP15` with PWM speed modulation for softer mechanical ramp-up and lower inrush current.
- Upgrade the PWM + RC audio path to a dedicated I2S DAC/amp (e.g. MAX98357A) for higher SNR and cleaner output.
- Strap an IMU and a Kalman filter to Santa's torso to estimate dance state in real time.
- Replace the entire DSP script with a neural network trained exclusively on professional Christmas choreography (and immediately blow the €30 budget on cloud GPUs).
