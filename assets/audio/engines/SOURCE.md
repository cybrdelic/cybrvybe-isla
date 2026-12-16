# Vehicle sound sources

Rebuild the installed three-bank set from the workspace with `python scripts/study_audio.py --apply`. These are synthesized engine studies, not on-location recordings. The mixer advances phase continuously through the 720 degree cycles. The Willys run supplies a measured simulation crank angle. The RAV4 uses the second crank order from steady parts of the free-field render. The Supra uses the deterministic pulse and collector terms from the six-cylinder study.

| Bank | Source under output |
| --- | --- |
| supra | supra/sound7.py |
| rav4 | rav4-engine/delivery/2AZ-FE-free-field.wav |
| willys | willys-mb/Drive/Willys-run.wav and drive.csv |

## Legacy comparison source

The underlying engine loop is [racing car engine sound loops](https://opengameart.org/content/racing-car-engine-sound-loops) by domasx2, CC0, from a public domain car startup. Downloaded loop_0.wav, SHA256 69d74b106509037ce547429e4c3f9ae906b0fffe88d0bb8b3b5a8b0cfc239048. The generated banks are filtered variations of one source. They are not recordings of the specific models. Rebuild with python scripts/coastal_audio.py.
