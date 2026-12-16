# Isla Vista Studio

Click **Studio** in the upper left to open the menu. The seven inspectors share one slot. Use the chevron next to the close button to move it to the other side. Use Esc to dismiss the current operation or panel. Scene has a search box for saved views. Assets has a separate catalog search.

| Action | Input |
| --- | --- |
| Orbit or fly | F1 or F2 |
| Enter Play in Isla Vista | Triangle, V, Options or F3 |
| Switch perspective in Play | Triangle or V |
| Return to editing | Options, Tab or F3 |
| Toggle the full Play guide | F6 |
| Hide or restore the interface | F4 |
| Capture the scene | F12 |

The Player inspector has separate choices for shortcut hints and the full guide. Studio starts with the shorter guide. The corner choice lasts for this session.

## Verification

The goal was to leave the idle viewport usable everywhere except the Studio button. The existing panel covered about 304 × 512 pixels. A trial with fixed bars, rail and open Scene list used about 386,000 pixels at 1280 × 960. The final 89 × 32 button occupies 2,848 pixels, 0.23% of that viewport. Opening a tool adds a click. Closing it releases its input area. At low height the camera list scrolls inside the panel. Searching must preserve the original camera indices, and text entry must never use Tab to switch camera modes.

[Before](../out/studio-before.jpg) and [after](../out/studio-live.jpg) are local client captures of the 6570 view at 1280 × 960 on the RTX 4060 Laptop GPU with DLSS RR. Camera position returned to (88.9400, 2.1700, 31.6100) to the logged precision. Scene exports continued during the comparison, so foliage and lighting are unsuitable for pixel comparisons. The updated host took 70.05 seconds to its first interactive frame including 0.77 seconds for cached pipelines. Concurrent offline rendering was present. Its impact was not isolated.

Run `python scripts/check_studio_ui.py` in the published Windows checkout. It links the existing build-fast objects under the publisher lock, then runs ImGui without a graphics device. The check clicks through the menu and both dock positions, exercises the search and guide, and checks for unintended scrolling within one pixel of rounding at 640 × 360 through 1600 × 900. Windows Segoe UI, MSVC Release, 1280 × 960, 30 warm-up frames then three batches of 300. CPU time per UI frame was 7.18, 7.11 and 7.04 microseconds idle and 33.70, 34.27 and 36.72 with 32 camera views. This excludes GPU rendering and display latency.

## Closed-book exercise

Trace how a Studio click opens Scene, how a filtered camera row reaches the engine, and how Play replaces the inspector. Which inputs bring back the full guide, the editor and a completely clear view? How would you verify that the visible desktop build picked up a change?
