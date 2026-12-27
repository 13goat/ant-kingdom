"""Shrink the playtest videos: Playwright's WebM (about 50 MB a map) to H.264 MP4 (about 9 MB).

Run by `npm run evo-play -- video` through uv, which brings an ffmpeg with x264:
    uv run --no-project --with imageio-ffmpeg python evo/video.py IN.webm OUT.mp4 [...]
"""
import subprocess
import sys

import imageio_ffmpeg

args = sys.argv[1:]
for src, dst in zip(args[::2], args[1::2]):
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", src, "-r", "20",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "33", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", "-an", dst], check=True)
    print(dst)
