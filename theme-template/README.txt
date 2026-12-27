FRAMENOTES THEME TEMPLATE
=========================
A working theme to copy and change. You need a text editor, and any image
program if you want to change the pictures.

GET STARTED
  1. In FrameNotes, open Settings > Appearance and press "Open the themes folder".
  2. Copy this whole folder there, and rename it, for example to "Night train".
  3. Press "Look for new themes" and choose "My theme" in the list.
  4. Open theme.toml in a text editor. Change a colour and save.
     The FrameNotes window updates straight away.

WHAT IS IN THE FOLDER
  theme.toml   all settings, with an explanation next to each one
  map.png      a picture of the window showing which name belongs to which part
  images/      background, buttons, switches and the start screen picture
  icons/       one example icon
  README.txt   this file (you can delete it, and map.png, from your own theme)

A GOOD ORDER TO WORK IN
  1. Set the four main colours: window, surface, ink and accent.
  2. Look at it with photos open, with a field changed and with a mistake in a
     field (write "abc" as shutter speed).
  3. Fine-tune other colours only where you want something different.
  4. Add pictures last.

WORTH KEEPING IN MIND
  Reading      Text needs clear contrast. Settings > Appearance warns when two
               colours are too close. Aim for 4.5 or more.
               It can't judge pictures, so look at text on top of them yourself.
  Photos       Keep the area behind the photos (well) a neutral grey. Strong
               colours there change how you see your photos.
  Pictures     Window pictures of about 1920 x 1200 are enough. Keep each file
               under 1 MB or so, to keep the program quick.
  Large and    People use different window sizes, so keep the important part of
  small        a background near the edge or corner you chose with "anchor".
  File names   Use only a-z, 0-9, - and _. Capital letters matter on Linux:
               "Button.png" and "button.png" are different files.
  Rights       If you share a theme, only use pictures and fonts you may share.

SHARING A THEME
  Zip the folder. The ZIP works as it is: put it in the themes folder, no need to
  unpack it. Edit themes as a folder, and share them as a ZIP.

IF SOMETHING DOESN'T WORK
  Settings > Appearance lists what is wrong, such as a missing file or a
  misspelled name. A typing mistake in theme.toml is shown with its line number,
  and FrameNotes uses its normal look until it is fixed. Common ones:
    - a missing " at the end of a text
    - a missing # in front of a note
    - the same [section] written twice
