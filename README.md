# Photo Selector

**Choose your best wedding, trip and event photos, quickly and on your own computer.**

The wedding was beautiful. Then the photographer sends 2,000 photos and asks which 100 should go in the album. Or you come home from a trip with a full memory card, and everyone is waiting for the good ones.

Photo Selector makes that part easy. Open the folder, go through the photos with the arrow keys, and press `Space` on the ones you love. When you are done, copy them all to a new folder, or copy their file names and send the list to your photographer.

**[Download for Windows](https://github.com/mvrk33/PhotoSelector/releases/latest/download/PhotoSelector.exe)** · [Install with Python](#install) · [How to use it](#use)

It is free, works offline and needs no account. Your photos are never uploaded.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/photo-dark.png">
  <img src="docs/images/photo-light.png" alt="Photo Selector showing a selected mountain sunset with a green border, and a row of thumbnails below it">
</picture>

## What people can use it for

| Event | What you can do |
|---|---|
| **Wedding** | Choose the photos for the album together, then send the photographer the file names |
| **Trip or holiday** | Pick the best of hundreds of photos and copy them to a folder to share |
| **Birthday or family party** | Collect the good ones for relatives and friends |
| **School, sports or work event** | Choose the photos for a report, a poster or a website |
| **Photography** | Give clients a simple way to choose, or make your own first selection |

### Choosing photos for a wedding album

1. Copy the photos from your photographer to your computer, and open that folder in Photo Selector.
2. Press `Space` on every photo you like. You can stop at any time: your selection is still there tomorrow.
3. Press `F` to see only the photos you selected, and take out the ones that are too many. The button at the bottom right shows how many you have.
4. Press `Enter` and choose **Copy the file names**. Paste them into an email or a message to your photographer.

## Features

- **Quick to use:** go through a whole folder with the arrow keys and `Space`.
- **A list for your photographer:** copy the file names of all the photos you selected.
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

- The app opens JPG, PNG, GIF, BMP, WebP and TIFF files. It cannot show HEIC files, which many iPhones make, or RAW files. It tells you how many it left out.
- It does not look inside subfolders. Open each folder on its own.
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

This is a fork of [ammababoi/PhotoSelector](https://github.com/ammababoi/PhotoSelector). The app is made with Python and [Qt for Python](https://doc.qt.io/qtforpython-6/), which has the LGPLv3 license. The pictures in the screenshots are computer-made samples.
