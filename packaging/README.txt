Lademirion's FrameNotes 2.0.2
The easy EXIF editor
===========================
Batch-edits photo metadata (JPEG, PNG, TIFF, Sony ARW), for film scans and digital photos.
Nothing to install. Keep the whole folder together; you can move it anywhere you can write to.

START
  Windows:  double-click FrameNotes.exe
            Windows may warn about an unknown program, because it isn't signed.
            Choose "More info", then "Run anyway".
  Linux:    double-click FrameNotes, or run ./FrameNotes in a terminal

HOW IT WORKS
  1. Choose a folder with Browse.
  2. Select photos: click, Ctrl+click, Shift+click, or drag a box. Ctrl+A selects all, and the arrow keys work too.
  3. Fill in fields on the right.
  4. Press Apply, check the list of changes, and write.

  Only the fields you change are written, and only to the photos that were selected when you changed them.
  You can fill in one photo after another and press Apply once at the end. A small dot marks photos with
  changes that aren't written yet. Revert undoes them for the selected photos; Edit > Revert all photos for all.
  A toggle that is on means the field is in the photo. Turning it off removes the field when you press Apply.
  Originals are copied to the folder "_originals" next to the photos.
  File > Restore selected photos from backup puts them back.

YOUR LISTS (Settings > Lists, or Ctrl+L)
  Cameras, lenses, film stocks, scanners, photographers and everything else in the drop-downs, with search,
  filters and favourites. Anything with a fixed set of answers, such as mount or film format, is a drop-down.
  Order: your own (drag the rows, or Alt+Up and Alt+Down), alphabetical, or by series, so that all SR-T come
  together. The drop-downs in the main window follow it. The series is what comes before the number in the name.
  If that is wrong for something, fill in its "Series". Brands always come in alphabetical order.
  Every list is also a text file in the folder "data", one item per line. Use whichever you like, even both at
  once: FrameNotes reads your edits when you go back to its window, and keeps changes from both places.

  cameras.json  lenses.json  films.json  scanners.json  photographers.json  labs.json  developers.json
  values.json        the short lists (ISO, aperture, filters ...)
  definitions.json   the rules: all mounts, which mounts each camera and lens brand makes, which other mounts
                     fit with the usual adapter, film formats, processes and scanner types

  The editor follows the rules: a Sony camera can only get a Sony mount. If you write something else in the text
  file, it still works. The editor marks it with a dot, says what is wrong, and can add it to the rules for you.

  Camera:  "type" is "film" or "digital". "mount" decides which lenses are offered; "Fixed" is a built-in lens.
           "adapts" lists mounts that only this camera takes, besides those in definitions.json, e.g. ["M42"].
           "nickname" is what else it is known as: one name or several with commas, e.g. "XD-11, XD" for XD-7.
           You can search for all of them, and photos that have one of them are recognised.
  Lens:    "mount" can be one mount or several: ["Canon EF", "Nikon F"]. For "Fixed", list its cameras in "fits_cameras".
  Film:    "tags" are the keywords for the film, one or several: ["CineStill 800T", "800T"]. Empty uses the name.
           "nickname" works as for cameras: Lucky 200 is also known as C200.
  Anything except "name" can be left out, and the order doesn't matter. Extra data of your own is kept.
  If you make a typing mistake, FrameNotes tells you the line and leaves your file alone.
  To get a starter list back, delete the file and start FrameNotes again.

  Compare with included (the button at the bottom left of the list editor) shows what the lists that come with
  FrameNotes have and yours don't: new items, items with a new name, empty data, and data that is different.
  Tick what you want, take it over, and press Save. Favourites stay. Where yours is different nothing is ticked.

OTHER TEXT FILES IN "data" (made the first time you start)
  fields.json      which fields show, in which order, and your own fields
  presets/field presets.txt    presets that fill in several fields
  presets/descriptions.txt     presets for the description
  presets/file names.txt       presets for file names
  settings.json    everything else. Close FrameNotes before editing this one.
  Each preset file explains its format at the top. Settings > Open the presets folder takes you there.

WHERE THINGS ARE STORED IN THE PHOTO
  Camera            EXIF Make, Model
  Lens              EXIF LensMake, LensModel
  ISO, aperture, shutter speed, date      EXIF ISO, FNumber, ExposureTime, DateTimeOriginal
  Photographer      EXIF Artist, XMP dc:creator
  Title             XMP dc:title
  Description       XMP dc:description, the first place Flickr looks. Not EXIF ImageDescription, because Windows
                    shows that as Subject. For photos written by 1.3 or older:
                    File > Take descriptions out of Windows' Subject field
                    Windows shows the description as Title when a photo has no title.
  Keywords          XMP dc:subject (Flickr, Lightroom, and Tags in Windows) and the same list in IPTC Keywords (Immich).
                    Lists that Lightroom or digiKam made are kept in step. For raw files: dc:subject and digiKam TagsList.
                    For photos from older versions: File > Update photos edited earlier
  Notes             EXIF UserComment
  GPS               EXIF GPS tags
  Film stock        XMP AnalogExif:Film and FilmMaker, plus the gear list in the description
  Scanner           XMP AnalogExif:Scanner and ScannerMaker
  Scanner lens      XMP FrameNotes:ScannerLens and ScannerLensMaker (namespace urn:framenotes:1.0/)
  Hold the mouse over a field's name to see its tag.

LOCATION
  The pin next to GPS position opens a map. The position goes only to the selected photos.
  City, region and country are filled in from a list inside FrameNotes, without the internet. In large towns
  and close to borders the nearest town can be wrong, so check it in the preview.
  With the map allowed, OpenStreetMap also gives the exact place. The map window can turn this off.

MOVING TO A NEW VERSION
  Copy the folder "data" from the old FrameNotes folder into the new one. That is all.
  It holds everything you add or change: lists, photographers, favourites, own fields, presets and settings.
  The download has no "data" folder of its own, so unzipping never overwrites yours.
  New starter cameras, lenses, films and scanners are added to your lists. Your own entries stay.
  For corrected names, new keywords and so on: Settings > Lists > Compare with included.
  Then File > Update photos edited earlier gives your older photos the new film names and tags.

NAMES AND DESCRIPTIONS (Settings > Names and descriptions)
  Description: adds your gear when film stock, camera, lens or scanner is written, for example
      Gear:
      Minolta XD-5
      CineStill 400D
    Lines without data are left out. When the gear changes, only that part is replaced. Your own text stays.
    To recognise its part again, FrameNotes keeps a copy in the tag XMP FrameNotes:DescriptionBlock.
  File names: #YYYY#_#MM#_#DD#_#ORD# becomes 2026_01_24_01. Turn on "Rename photos when changes are written",
    or use File > Rename selected photos (F2) to change only the names.
    Photos that already fit the template keep their name. Nothing is ever overwritten.
    #ORD# counts by date taken, then frame number, then the old name. #ORD3# gives 001.
  Lightroom loses track of photos that are renamed outside it, so rename before you import.

FILM SCANNED WITH A DIGITAL CAMERA
  Choose the film stock, or the film camera under Camera. The digital camera moves to Scanner, and its lens to Scanner lens.
  ISO, aperture and shutter speed are cleared, because they describe the scan. The date stays.
  You see it in the fields straight away. The undo arrow next to a field leaves that one alone.
  Settings > General turns this off.
  The film and scanner fields are off for digital photos. The text above them turns them on or off.

TAGS AND FOCAL LENGTH
  Tags: camera, lens and film stock are added to the keywords when you write them. Flickr turns those into tags.
  Choose which ones, or add fixed words, under Settings > Names and descriptions.
  #FILM# gives Film, the brand and the film's own tags: Kodak Gold 200 becomes Film, Kodak and Gold 200.
  Each film has its own tags in the list. Change them under Settings > Lists > Film stocks.
  A tag is never added twice: if a photo already has "film", it becomes "Film".
  Tags of any other film stock are removed. The brands of the photo's camera and lens stay.
  ISO follows the film stock when you choose one. Your own value always wins.
  Focal length follows the lens: a 50mm lens gives 50. For a zoom it stays if it fits the lens, otherwise it is
  removed, because nobody can know it. Settings > General turns this off.
  For photos you edited earlier: File > Update photos edited earlier.

BACKUPS
  Each original is copied once, untouched and under its original name. Renaming or changing data again
  never makes another copy. Only if another program changes the picture itself is that version kept too.
  Restoring a photo also gives it its old name back.

RAW FILES (Sony ARW)
  The ARW file is never changed. Data goes into an .xmp file next to it, as Lightroom does.
  Other programs may ignore a changed camera, lens or exposure there.

LOOKING AT PHOTOS
  Double-click a photo, or press Enter, for the full size. Your selection stays as it was.
    Mouse wheel or + and -  zoom        drag  move        0  fit        1  100%
    Left and right arrows   other photos        I  show or hide the photo data
    F  whole screen         Esc  close
  Rest the mouse on a photo for a larger preview.
  Settings > Display: turn it off, change its size, and choose which data is shown.

THEMES
  Settings > Appearance: light, dark, your system's own colours, or a theme from the "themes" folder.
  A theme is a folder or a ZIP file. FrameNotes-theme-template.zip (separate download) is a working
  theme with instructions, for making your own.

INTERNET
  Only the map window uses it, and only after you allow it. It downloads map images from openstreetmap.org
  and sends the places you search for and the position you choose there. Photos are never sent.

IF SOMETHING GOES WRONG
  Look in data/error-log.txt.

WHY THIS EXISTS
  I'm Gustav, and I made FrameNotes because I couldn't find a program that solved my problem: cataloguing, tagging
  and changing the EXIF data of my photos, especially film negatives that I've scanned myself. So I used Claude to
  build one, on top of ExifTool, the most capable tool I know of for this. It started out covering just what I
  needed, and it has grown as I've come across other uses and features that make a program like this useful.
  The idea and the direction are mine. Claude wrote the code, and came up with some of the features along the way.
  I hope it's useful to you too, and that you enjoy using it.

  You're welcome to improve it, fork it or build something new from it. If FrameNotes inspired your own project,
  I'd appreciate a mention.

  If FrameNotes doesn't suit you, have a look at:
    AnalogExif   https://analogexif.sourceforge.net   Another free metadata editor for scanned film. I hadn't
                 heard of it when I came up with FrameNotes, but Claude chose to save the film stock and scanner
                 in the fields that AnalogExif had already defined. Thanks to its author for those.
    ExifTool     https://exiftool.org   Does all of this and much more, if you're comfortable with a command line.

MADE BY
  Gustav Perslid (Lademirion): concept and project management
  Claude Opus 5.6 by Anthropic: programming and visual design

LICENCE
  Copyright (C) 2026 Lademirion. FrameNotes is free software: you may use, share and change it under the
  GNU General Public License, version 3. It comes without any warranty. The full text is in
  program/licenses/FrameNotes-GPL-3.txt. The programs it is built on have licences of their own, in the same folder.
