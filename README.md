# Music File Organizer

A Python tool to organize classical music files by composer/artist and album, with support for Chinese metadata translation and cover image handling.

## Features

- **Recursive scanning**: Scans source folder and all subfolders for music files
- **Composer detection**: Automatically detects composer names from folder names and file metadata
- **Chinese translation**: Translates Chinese composer names and music terms to English
- **Cover image support**: Copies album artwork (jpg, png, etc.) to organized folders
- **Archive extraction**: Extracts music from zip, tar, rar, and 7z files
- **Dry run mode**: Preview changes before executing
- **Flexible organization**: Organizes files into `Composer/Album/` structure

## Supported Formats

### Audio Files
`.mp3`, `.flac`, `.m4a`, `.wav`, `.ogg`, `.wma`, `.aac`, `.aiff`, `.opus`, `.ape`, `.wv`, `.mpc`, `.mp4`, `.m4b`, `.dsf`, `.dff`

### Image Files (Covers)
`.jpg`, `.jpeg`, `.png`, `.gif`, `.bmp`, `.webp`

### Archive Files
- Built-in: `.zip`, `.tar`, `.tar.gz`, `.tar.bz2`, `.tar.xz`
- Optional: `.rar` (requires `rarfile`), `.7z` (requires `py7zr`)

## Installation

```bash
# Install required dependencies
pip install mutagen

# Optional: for RAR support
pip install rarfile

# Optional: for 7z support
pip install py7zr
```

## Configuration

Edit the configuration section at the top of `organize_music.py`:

```python
# Source directory containing music files
SOURCE_DIR = "/path/to/your/music"

# Target directory where organized music will be placed
TARGET_DIR = "/path/to/organized/music"

# Set to True to copy files, False to move files
COPY_MODE = True

# Set to True to preview changes without making them
DRY_RUN = False

# Set to True to extract music from archive files
EXTRACT_ARCHIVES = True

# Set to True to also copy cover images to album folders
PROCESS_COVERS = True
```

## Usage

### Basic Usage

```bash
python organize_music.py
```

### Recommended Workflow

1. **First, do a dry run** to preview what will happen:
   ```python
   DRY_RUN = True
   ```
   ```bash
   python organize_music.py
   ```

2. **Review the output** to ensure files are being organized correctly

3. **Run for real** with copy mode (preserves originals):
   ```python
   DRY_RUN = False
   COPY_MODE = True
   ```
   ```bash
   python organize_music.py
   ```

4. **Or move files** (removes originals, saves space):
   ```python
   COPY_MODE = False
   ```

## How It Works

### 1. Metadata Extraction

The script first tries to read metadata (artist, album) from the audio file using the `mutagen` library. This works well for files with proper ID3 tags.

### 2. Folder Name Parsing

For files without metadata (common with CD images like `CDImage.ape`), the script parses the folder name:

**Example folder name:**
```
[大禾花][447400-2]Beethoven Symphony No. 5 & 7 by C. Kleiber
```

**Parsing steps:**
1. Remove bracket prefixes: `[大禾花]`, `[447400-2]`
2. Remove catalog numbers: `447400-2`
3. Detect composer: `Beethoven`
4. Result: `Beethoven/Beethoven Symphony No. 5 & 7 by C. Kleiber/`

### 3. Chinese Translation

Chinese composer names and music terms are automatically translated:

| Chinese | English |
|---------|---------|
| 贝多芬 | Beethoven |
| 莫扎特 | Mozart |
| 巴赫 | Bach |
| 柴可夫斯基 | Tchaikovsky |
| 交响曲 | Symphony |
| 协奏曲 | Concerto |
| 钢琴 | Piano |
| 小提琴 | Violin |

**Full translation table includes 100+ entries** covering:
- Major composers (German, Russian, French, Italian, etc.)
- Famous performers/conductors
- Musical terms and work types

### 4. Multi-CD Album Handling

For albums with multiple CDs in subfolders:
```
Album Name/
  CD 1/
    CDImage.ape
  CD 2/
    CDImage.ape
```

The script detects `CD 1`, `CD 2`, `Disc 1`, etc. patterns and uses the parent folder name for organization.

### 5. Composer Detection

The script recognizes 100+ composers including:

**By nationality:**
- **German/Austrian**: Bach, Beethoven, Mozart, Brahms, Wagner, Mahler, Schubert, Schumann, Haydn, Handel, Mendelssohn, Bruckner, Strauss
- **Russian**: Tchaikovsky, Rachmaninoff, Shostakovich, Prokofiev, Stravinsky, Mussorgsky
- **French**: Debussy, Ravel, Berlioz, Saint-Saens, Bizet, Boulez
- **Italian**: Verdi, Puccini, Rossini, Vivaldi, Paganini
- **Polish**: Chopin
- **Hungarian**: Liszt, Bartok, Ligeti
- **Czech**: Dvorak, Smetana, Janacek
- **And many more...**

### 6. Cover Image Processing

After organizing music files, the script can copy cover images:
- Scans source folders for image files
- Maps each folder to its organized destination
- Copies images to the corresponding album folder

## Output Structure

```
/organized/
  Beethoven/
    Beethoven Symphony No. 5 & 7 by C. Kleiber/
      CDImage.ape
      Cover.jpg
      Back.jpg
    Piano Sonatas/
      CDImage.flac
      folder.jpg
  Mozart/
    Symphony No. 40/
      ...
  Bach/
    ...
  Classical/          # Fallback for undetected composers
    ...
```

## Example Results

From a test run with 314 music files:

| Composer | Albums | | Composer | Albums |
|----------|--------|---|----------|--------|
| Beethoven | 34 | | Mahler | 7 |
| Mozart | 26 | | Strauss | 6 |
| Brahms | 20 | | Prokofiev | 6 |
| Bach | 19 | | Mendelssohn | 6 |
| Tchaikovsky | 13 | | Haydn | 6 |
| Schubert | 13 | | Bruckner | 6 |
| Janacek | 10 | | Bartok | 6 |
| Wagner | 9 | | Shostakovich | 5 |
| Chopin | 9 | | Schumann | 5 |
| Verdi | 8 | | + 30 more... | |

**Detection rate: 87%** (274 of 314 files correctly identified)

## Troubleshooting

### Files going to "Classical" folder

This happens when the composer cannot be detected. Common causes:
- Folder name doesn't contain composer name
- Chinese text not in translation table
- Unusual naming format

**Solution:** Add missing translations to `COMPOSER_TRANSLATIONS` dictionary.

### Cover images not copying

Images are only copied if the destination album folder exists. This can happen if:
- The album wasn't organized (no music files found)
- Different folder name parsing for images vs music

### Encoding errors

Some APE files may have metadata encoding issues. The script falls back to folder name parsing in these cases.

## Extending the Script

### Adding New Composers

Add to `COMPOSER_TRANSLATIONS`:
```python
'新作曲家': 'New Composer',
```

And to `known_composers` list in `detect_composer()`.

### Adding New Chinese Terms

Add to `COMPOSER_TRANSLATIONS`:
```python
'新术语': 'New Term',
```

### Custom Organization Logic

Modify `parse_folder_name()` to change how folder names are parsed and composers are extracted.

## Files

- `organize_music.py` - Main script
- `requirements.txt` - Python dependencies
- `README.md` - This documentation

## License

Free to use and modify.
