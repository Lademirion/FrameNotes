# FrameNotes

**The easy EXIF editor.** A desktop program for adding camera, lens, film and other data to many photos at once. Made for film scans, and just as useful for digital photos.

![The FrameNotes window, with photos on the left and their data on the right](docs/screenshot.png)

- Works on Windows and Linux. Unzip it and run it, there is nothing to install.
- JPEG, PNG and TIFF. Sony ARW files are never changed; their data goes into an `.xmp` file next to them.
- Writes only the fields you change, shows every change first, and keeps one untouched copy of each original.
- Lists of cameras, lenses, film stocks and scanners that you can edit in the program or in a text editor.
- Knows that a film scanned with a digital camera has two cameras, and puts each in its own field.
- Adds tags and a gear list that Flickr, Immich, Lightroom and Windows can read.
- No account, no tracking. Only the map window uses the internet, and only after you allow it.

The full manual is in [packaging/README.txt](packaging/README.txt). It comes with every download.

## Why this exists

I'm Gustav, and I made FrameNotes because I couldn't find a program that solved my problem: cataloguing, tagging and changing the EXIF data of my photos, especially film negatives that I've scanned myself.

So I used Claude to build one, on top of [ExifTool](https://exiftool.org), the most capable tool I know of for this. It started out covering just what I needed, and it has grown as I've come across other uses and features that make a program like this useful. The idea and the direction are mine. Claude wrote the code, and came up with some of the features along the way.

If you've found your way here, I hope it's useful to you too, and that you enjoy using it.

You're welcome to improve it, fork it or build something new from it. If FrameNotes inspired your own project, I'd appreciate a mention and a link back here.

### If FrameNotes doesn't suit you

- **[AnalogExif](https://analogexif.sourceforge.net)** is another free, open-source metadata editor for scanned film. I hadn't heard of it when I came up with FrameNotes, but Claude chose to save the film stock and scanner in the fields that AnalogExif had already defined, rather than inventing new ones. Thanks to its author for those.
- **[ExifTool](https://exiftool.org)** can do all of this and much more on its own, if you're comfortable with the command line.

## Run it from the source code

You need Python 3.12 or newer and [ExifTool](https://exiftool.org) (`exiftool` has to work in a terminal).

```
pip install PySide6-Essentials "pyvips[binary]"
python app/main.py
```

Your lists and settings end up in a `data` folder here, which git ignores.

## Build the downloads

Both are built on 64-bit Linux. You need Python 3 with pip, `gcc`, `mingw-w64`, and `micromamba`, `mamba` or `conda`.

```
python3 packaging/get_parts.py     # downloads Python, Perl, Qt, libvips and ExifTool into parts/ (about 1.2 GB)
bash packaging/build.sh              # makes out/FrameNotes-windows.zip and out/FrameNotes-linux.tar.gz
bash tests/run.sh                    # tests the finished Linux program
```

The tests also need `xvfb`, `openbox` and `xdotool`, and `pip install numpy pillow tifffile` for the sample photos.

## What is where

| Folder | Contents |
|---|---|
| `app` | The program. Start reading in `main.py` (the window), `engine.py` (reading and writing photos) and `fields.py` (which tag each field uses) |
| `app/defaults` | The lists a new user starts with, one item per line |
| `themes`, `theme-template` | An example theme, and a starting point for your own |
| `packaging` | Everything for making the downloads |
| `tests` | Tests that use the real window with a real mouse |
| `licenses` | Licences of the programs FrameNotes is built on |

## Missing a camera, lens or film?

Add it to the right file in `app/defaults`. Mounts and brands are in `definitions.json`. Cameras go under their European name, with the American and Japanese ones in `nickname`. If you rename something, add the old name to `renamed.json`, and put new items in `news.json` too, so that people who already have FrameNotes get them. Entries that don't fit together are marked in the program under **Settings > Lists**.

## Made by

- Gustav Perslid (Lademirion): concept and project management
- Claude Opus 5.6 by Anthropic: programming and visual design

## Licence

Copyright © 2026 Lademirion

FrameNotes is free software: you can redistribute it and modify it under the terms of the [GNU General Public License](LICENSE), version 3, as published by the Free Software Foundation. It is distributed in the hope that it will be useful, but without any warranty.

It is built on ExifTool, Qt for Python, libvips, Python and others, which have [licences of their own](licenses/README.txt). Map data © OpenStreetMap contributors.
