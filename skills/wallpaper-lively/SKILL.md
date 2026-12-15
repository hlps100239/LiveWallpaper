---
name: wallpaper-lively
description: Package and apply a finished 3D wallpaper video with Lively Wallpaper on Windows for the live-wallpaper pack - the Lively web-wallpaper folder (index.html video player that pauses when Lively pauses, LivelyInfo.json, thumbnail), the asset credits file, the zip the user can drag into Lively, applying it to every monitor with apply_lively.ps1, and the delivery folder with the phone video. Use when a wallpaper video is ready to install or hand over.
---

# Package and apply

## 1. The Lively folder (`lively/`)

| File | Content |
| --- | --- |
| `wallpaper.mp4` | From `encode.sh` |
| `index.html` | Fullscreen `<video autoplay loop muted playsinline>`; pauses on `visibilitychange` and when Lively calls `livelyWallpaperPlaybackChanged` (Lively pauses wallpapers behind fullscreen apps and games) |
| `LivelyInfo.json` | `Title`, `Desc` (what it shows plus the credits), `Author`, `License`, `Contact` (model page), `Thumbnail`, `Type: 1`, `FileName: index.html` |
| `thumbnail.jpg` | 640x360 from a good frame: the car three-quarter front with the sun |
| `README.txt` | In the user's language: what it shows, how to install it by hand, and full credits |

Make the thumbnail with `ffmpeg -i blender/frames/main_0250.png -vf scale=640:-1 -q:v 3 lively/thumbnail.jpg`.

## 2. Credits (required)

List every third-party asset with title, author, link and licence:
- **The car model.** For example "2025 Porsche 911 Targa 4 GTS" by Ddiaz Design, Sketchfab, CC BY-NC-SA 4.0. Say it was
  modified to the owner's spec. A CC BY-NC-SA source makes the wallpaper CC BY-NC-SA too: non-commercial, same licence.
- **The person.** For example "Eric Rigged 001 - Rigged 3D Business Man" by Renderpeople, Sketchfab, CC BY 4.0. Say
  that it was posed as a driver, and that the sunglasses, seatbelt and hair strands are self-made.
- **Sky and environment.** Poly Haven (CC0): list the asset ids.
- Car makers' names and logos belong to their owners. Say the wallpaper is a fan render, not affiliated with them.

## 3. Apply to every screen

```powershell
powershell -ExecutionPolicy Bypass -File .\apply_lively.ps1
```

- Run it in the user's own PowerShell or terminal tab, not in a sandboxed agent shell, where `%LOCALAPPDATA%` may be
  virtualised and the edit goes nowhere.
- What it does:
  1. finds the Store Lively package;
  2. copies `lively\` into a new random folder under `Library\wallpapers`;
  3. stops Lively and repoints every screen in `WallpaperLayout.json` to the new folder;
  4. restarts Lively and prints how many screens point at it.
- "Screens pointing at it" should equal the number of monitors. Lively may rewrite the file a moment later, so re-read
  it after a few seconds. If a monitor is off, there may be only one `Lively.Player.WebView2` process; that is normal.
- First time, when no screen has a library wallpaper yet: open Lively, drag the zip in, and pick it on each screen.
  Later versions can use the script.
- Apply without asking only if the user said so. Otherwise ask first, because it changes their desktop.

## 4. Deliver

Make a delivery folder for the user (for example on the Desktop) with:
- `<Name>-Lively.zip`: `LivelyInfo.json`, `index.html`, `thumbnail.jpg`, `wallpaper.mp4` at the zip root (drag into
  Lively, or press "+" and choose it);
- `preview.mp4` (the same video, playable anywhere or in other wallpaper apps);
- `README.txt`;
- `phone-9x16.mp4`: set it as a video or live wallpaper with the phone's own wallpaper settings or an app such as
  Wallpaper Engine for Android or video-wallpaper apps.

Overwrite a previous delivery's files only after the new ones are checked (write the zip to a temp name, then rename).
Tell the user where everything is and what changed.
