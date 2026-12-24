#!/usr/bin/env python3
import argparse
import array
import math
import subprocess
import sys
from pathlib import Path

SAMPLE_RATE = 4000
WINDOW_SEC = 0.25
SAMPLES_PER_WIN = int(SAMPLE_RATE * WINDOW_SEC)


def compute_rms(path, audio_filter=None):
    cmd = ["ffmpeg", "-v", "error", "-i", str(path)]
    if audio_filter:
        cmd += ["-af", audio_filter]
    cmd += ["-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "s16le", "-"]

    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode("utf-8", errors="ignore").strip())

    samples = array.array("h")
    samples.frombytes(proc.stdout)
    if sys.byteorder == "big":
        samples.byteswap()

    values = []
    for i in range(0, len(samples) - SAMPLES_PER_WIN + 1, SAMPLES_PER_WIN):
        block = samples[i : i + SAMPLES_PER_WIN]
        mean_sq = sum(x * x for x in block) / SAMPLES_PER_WIN
        values.append(math.sqrt(mean_sq) / 32768.0)
    return values


def analyse_track(path, rel_threshold, min_duration, merge_gap, lead_time, bass_only):
    rms_bass = compute_rms(path, "lowpass=f=200")
    if bass_only:
        energy = rms_bass
    else:
        rms_full = compute_rms(path)
        n = min(len(rms_full), len(rms_bass))
        # Weight kick and bass frequencies (70%) more heavily than full-band loudness (30%)
        energy = [0.30 * rms_full[i] + 0.70 * rms_bass[i] for i in range(n)]

    if not energy:
        return [], [], 0.0

    # Moving average over ~1.25 s to ensure smooth motor transitions
    radius = 2
    smoothed = []
    for i in range(len(energy)):
        a = max(0, i - radius)
        b = min(len(energy), i + radius + 1)
        smoothed.append(sum(energy[a:b]) / (b - a))

    # 95th-percentile reference to prevent isolated transients from skewing the threshold
    sorted_energy = sorted(smoothed)
    ref = sorted_energy[int(len(sorted_energy) * 0.95)]
    threshold = max(ref * rel_threshold, 0.025)

    # Extract intervals above threshold
    raw = []
    start_s = None
    for i, val in enumerate(smoothed):
        if val >= threshold and start_s is None:
            start_s = i * WINDOW_SEC
        elif val < threshold and start_s is not None:
            raw.append([start_s, i * WINDOW_SEC])
            start_s = None
    if start_s is not None:
        raw.append([start_s, len(smoothed) * WINDOW_SEC])

    # Merge intervals separated by short pauses
    merged = []
    for start, end in raw:
        if merged and (start - merged[-1][1]) <= merge_gap:
            merged[-1][1] = end
        else:
            merged.append([start, end])

    # Discard short bursts and apply mechanical lead-time compensation
    final = []
    for start, end in merged:
        if (end - start) >= min_duration:
            s = max(0.0, round(start - lead_time, 1))
            e = round(end, 1)
            if final and s <= final[-1][1]:
                final[-1] = (final[-1][0], max(final[-1][1], e))
            else:
                final.append((s, e))

    return final, smoothed, threshold


def print_profile(name, smoothed, threshold):
    peak = max(smoothed) or 1.0
    print(f"\n--- Energy profile: {name} (threshold: {threshold:.3f}) ---", file=sys.stderr)
    step = int(1.0 / WINDOW_SEC)  # One line per second
    for i in range(0, len(smoothed), step):
        val = smoothed[i]
        bar = "#" * int((val / peak) * 30)
        state = "ACTIVE" if val >= threshold else "idle"
        print(f"{i * WINDOW_SEC:5.1f}s | {bar:<30} | {state}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(
        description="Automatically generate CHOREOGRAPHIES schedules for code.py from MP3 files."
    )
    parser.add_argument("files", nargs="+", help="One or more MP3 files to analyse")
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.50,
        help="Threshold relative to 95th-percentile energy (0.0-1.0, default: 0.50; higher = more selective)",
    )
    parser.add_argument(
        "--min-duration",
        type=float,
        default=2.0,
        help="Minimum actuation interval duration in seconds (default: 2.0)",
    )
    parser.add_argument(
        "--merge-gap",
        type=float,
        default=1.5,
        help="Merge intervals separated by pauses shorter than N seconds (default: 1.5)",
    )
    parser.add_argument(
        "--lead-time",
        type=float,
        default=0.2,
        help="Lead time in seconds to compensate for gearbox inertia (default: 0.2)",
    )
    parser.add_argument(
        "--bass-only",
        action="store_true",
        help="Use only frequencies below 200 Hz (useful for isolating kick/bass drops)",
    )
    parser.add_argument(
        "--plot",
        action="store_true",
        help="Print a second-by-second ASCII energy profile to stderr for threshold tuning",
    )
    args = parser.parse_args()

    print("CHOREOGRAPHIES = {")
    for f in args.files:
        path = Path(f)
        try:
            intervals, smoothed, threshold = analyse_track(
                path,
                args.threshold,
                args.min_duration,
                args.merge_gap,
                args.lead_time,
                args.bass_only,
            )
            if args.plot:
                print_profile(path.name, smoothed, threshold)
            key = "/" + path.name.lower()
            print(f'    "{key}": {intervals},')
        except Exception as exc:
            print(f"# Error processing {path.name}: {exc}", file=sys.stderr)
    print("}")


if __name__ == "__main__":
    main()
