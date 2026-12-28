# Photo Selector

Pick the best photos from a wedding, birthday or trip without dragging files around. Open a folder, press `Space` on the photos you want, then copy or move them all at once, ready to share with your photographer or friends.

It is a desktop app made with Python and Qt. It works offline, and your photos stay on your computer.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/photo-dark.png">
  <img src="docs/images/photo-light.png" alt="Photo Selector showing a selected mountain sunset with a green border, and a row of thumbnails below it">
</picture>

## Features

- **Quick to use:** go through a whole folder with the arrow keys and `Space`.
- **Two views:** one large photo with thumbnails, or a grid of all photos.
- **Safe:** files that are already in the destination folder are never replaced. A photo with the same name gets a number, like `IMG_1 (2).jpg`.
- **Remembers your selection:** close the app and go on later.
- **Fast with large folders:** photos load in the background.
- **Light and dark:** follows the setting of your system.

| All photos | Finish |
|---|---|
| <img src="docs/images/grid-light.png" alt="A grid of twelve photos, three of them selected"> | <img src="docs/images/finish-dark.png" alt="The Finish window, with the choice to copy the photos, move them or copy their names"> |

## Install

### On Windows

**[Download PhotoSelector.exe](https://github.com/mvrk33/PhotoSelector/releases/latest/download/PhotoSelector.exe)** and open it. It is one file that runs without Python and without installation.

The file is not signed, so Windows may show a warning the first time you start it.

### With Python, on Windows, macOS or Linux

You need [Python](https://www.python.org/downloads/) 3.10 or newer.

```bash
python -m pip install git+https://github.com/mvrk33/PhotoSelector.git
photo-selector
```

You can also open a folder directly: `photo-selector path/to/photos`.

## Use

1. Click **Open folder**, or drop a folder on the window.
2. Go through the photos and press `Space` on each one you want.
3. Press `Enter` or click **Finish**, and choose what to do:
   - **Copy to a folder.** The originals stay where they are.
   - **Move to a folder.**
   - **Copy the file names,** to paste into a message.

| Key | Action |
|---|---|
| `←` `→` | Previous or next photo |
| `Home` `End` | First or last photo |
| `Space` | Select the photo, or undo that |
| `Enter` | Finish |
| `G` | Switch between one photo and the grid |
| `F` | Show only the selected photos |
| `Ctrl+O` | Open a folder |

## Good to know

- The app opens JPG, PNG, GIF, BMP, WebP and TIFF files. It cannot show HEIC or RAW files, and tells you how many it left out.
- It does not look inside subfolders.
- Your selection is saved in your user folder, not next to your photos.

## Build

On Windows, in PowerShell:

```powershell
.\build.ps1
```

This runs the tests and puts everything in the `dist` folder. To build one part, add a target:

| Command | Result |
|---|---|
| `.\build.ps1 -Target windows` | `PhotoSelector.exe` |
| `.\build.ps1 -Target python` | The Python package (`.whl` and `.tar.gz`) |

If PowerShell blocks the script, use `powershell -ExecutionPolicy Bypass -File build.ps1`.

To work on the code on any system:

```bash
python -m pip install -e ".[dev]"
python PhotoSelector.py
python -m pytest
```

| Folder | What is in it |
|---|---|
| `src/photo_selector` | The app. `core.py` copies and moves the files, `window.py` is the main window |
| `tests` | The tests |
| `packaging` | The settings for the `.exe` |

## Credits

This is a fork of [ammababoi/PhotoSelector](https://github.com/ammababoi/PhotoSelector). The app uses [Qt for Python](https://doc.qt.io/qtforpython-6/) under the LGPLv3 license. The pictures in the screenshots are computer-made samples.
