# Audio fixture
`sin-aus-trip-narration.mp3` is a spoken trip narration recorded and contributed by the Finna author, who allows its use in this repo. It is 81 s, mono, 16 kHz, 32 kbps (316 KB). It describes a San Francisco, Tokyo, Singapore, Moscow, Houston, Austin and Washington trip with a Singapore hotel stay and an Austin barbecue day.

This is the exact form Finna sends to Muse Ember. The original was a 16.7 MB, 87 s, 48 kHz stereo AIFC recording; Finna's converter (`scripts/media_prep.py`) produced this file from it (silence removed, mono, 16 kHz), so only the small version is stored. The AIFF conversion path is still covered by `scripts/test_audio.py`, which builds its own AIFF test files.

`python scripts/test_audio.py --live` uses this file automatically.
