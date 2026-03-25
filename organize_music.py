#!/usr/bin/env python3
"""
Music File Organizer
Recursively scans a folder for music files and organizes them by Artist/Album.
Supports extracting music from zip and other archive formats.
"""

import os
import re
import shutil
import tempfile
import zipfile
import tarfile
import hashlib
from pathlib import Path
from mutagen import File as MutagenFile
from mutagen.easyid3 import EasyID3
from mutagen.id3 import ID3NoHeaderError

# =============================================================================
# CONFIGURATION - Edit these settings
# =============================================================================

# Source directory containing music files (and optionally archives)
SOURCE_DIR = "/Volumes/music/myClassicMusicLibrary"

# Target directory where organized music will be placed
TARGET_DIR = "/Volumes/music/organized"

# Set to True to copy files, False to move files
COPY_MODE = True

# Set to True to preview changes without actually moving/copying files
DRY_RUN = False

# Set to True to extract and process music from archive files
EXTRACT_ARCHIVES = True

# Set to True to also copy cover images to album folders
PROCESS_COVERS = True

# Set to True to scan TARGET_DIR for duplicate audio files and remove them
# Duplicates are detected by file content hash (safe: won't delete unique files)
DEDUPLICATE = False

# Set to True to rename album subfolders to standardized format:
#   Composer-WorkType_NoX-Performer  (e.g. Beethoven-Symphony_No5-Karajan)
RENAME_FOLDERS = False

# =============================================================================

# Optional archive format support
try:
    import rarfile
    HAS_RARFILE = True
except ImportError:
    HAS_RARFILE = False

try:
    import py7zr
    HAS_7Z = True
except ImportError:
    HAS_7Z = False


# Supported audio file extensions
AUDIO_EXTENSIONS = {
    '.mp3', '.flac', '.m4a', '.wav', '.ogg', '.wma', '.aac',
    '.aiff', '.aif', '.opus', '.ape', '.wv', '.mpc', '.mp4',
    '.m4b', '.m4p', '.alac', '.dsf', '.dff'
}

# Supported image extensions (for album covers)
IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp'}

# Supported archive extensions
ARCHIVE_EXTENSIONS = {'.zip', '.tar', '.tar.gz', '.tgz', '.tar.bz2', '.tbz2', '.tar.xz', '.txz'}
if HAS_RARFILE:
    ARCHIVE_EXTENSIONS.add('.rar')
if HAS_7Z:
    ARCHIVE_EXTENSIONS.add('.7z')

# =============================================================================
# Chinese to English Composer Name Mapping
# =============================================================================
COMPOSER_TRANSLATIONS = {
    # German/Austrian composers
    '贝多芬': 'Beethoven',
    '巴赫': 'Bach',
    '莫扎特': 'Mozart',
    '舒伯特': 'Schubert',
    '舒曼': 'Schumann',
    '勃拉姆斯': 'Brahms',
    '布拉姆斯': 'Brahms',
    '瓦格纳': 'Wagner',
    '华格纳': 'Wagner',
    '马勒': 'Mahler',
    '海顿': 'Haydn',
    '亨德尔': 'Handel',
    '韩德尔': 'Handel',
    '门德尔松': 'Mendelssohn',
    '孟德尔颂': 'Mendelssohn',
    '布鲁克纳': 'Bruckner',
    '理查·施特劳斯': 'Richard Strauss',
    '理查施特劳斯': 'Richard Strauss',
    '施特劳斯': 'Strauss',
    '斯特劳斯': 'Strauss',
    '韦伯': 'Weber',
    '威伯': 'Weber',
    # Russian composers
    '柴可夫斯基': 'Tchaikovsky',
    '柴科夫斯基': 'Tchaikovsky',
    '拉赫玛尼诺夫': 'Rachmaninoff',
    '拉赫曼尼諾夫': 'Rachmaninoff',
    '肖斯塔科维奇': 'Shostakovich',
    '萧斯塔科维奇': 'Shostakovich',
    '普罗科菲耶夫': 'Prokofiev',
    '斯特拉文斯基': 'Stravinsky',
    '穆索尔斯基': 'Mussorgsky',
    '里姆斯基-科萨科夫': 'Rimsky-Korsakov',
    '鲍罗丁': 'Borodin',
    '格林卡': 'Glinka',
    '斯克里亚宾': 'Scriabin',
    # French composers
    '德彪西': 'Debussy',
    '拉威尔': 'Ravel',
    '柏辽兹': 'Berlioz',
    '白辽士': 'Berlioz',
    '圣桑': 'Saint-Saens',
    '圣-桑': 'Saint-Saens',
    '福雷': 'Faure',
    '弗朗克': 'Franck',
    '比才': 'Bizet',
    '萨蒂': 'Satie',
    '梅西安': 'Messiaen',
    '布列兹': 'Boulez',
    # Italian composers
    '威尔第': 'Verdi',
    '普契尼': 'Puccini',
    '罗西尼': 'Rossini',
    '维瓦尔第': 'Vivaldi',
    '帕格尼尼': 'Paganini',
    '蒙特威尔第': 'Monteverdi',
    '斯卡拉蒂': 'Scarlatti',
    '雷斯庇基': 'Respighi',
    # Polish composers
    '肖邦': 'Chopin',
    '萧邦': 'Chopin',
    # Hungarian composers
    '李斯特': 'Liszt',
    '巴托克': 'Bartok',
    '科达伊': 'Kodaly',
    '利盖蒂': 'Ligeti',
    # Czech composers
    '德沃夏克': 'Dvorak',
    '斯美塔那': 'Smetana',
    '雅纳切克': 'Janacek',
    # Scandinavian composers
    '格里格': 'Grieg',
    '西贝柳斯': 'Sibelius',
    '尼尔森': 'Nielsen',
    # Spanish composers
    '法雅': 'Falla',
    '阿尔贝尼斯': 'Albeniz',
    '格拉纳多斯': 'Granados',
    '罗德里戈': 'Rodrigo',
    # British composers
    '埃尔加': 'Elgar',
    '布里顿': 'Britten',
    '珀塞尔': 'Purcell',
    '沃恩·威廉斯': 'Vaughan Williams',
    # American composers
    '格什温': 'Gershwin',
    '伯恩斯坦': 'Bernstein',
    '科普兰': 'Copland',
    '艾夫斯': 'Ives',
    '巴伯': 'Barber',
    # Other composers
    '勋伯格': 'Schoenberg',
    '贝尔格': 'Berg',
    '韦伯恩': 'Webern',
    '欣德米特': 'Hindemith',
    # Famous performers/conductors (often in folder names)
    '卡拉扬': 'Karajan',
    '富特文格勒': 'Furtwangler',
    '伯姆': 'Bohm',
    '阿巴多': 'Abbado',
    '切利比达克': 'Celibidache',
    '克莱伯': 'Kleiber',
    '克伦佩勒': 'Klemperer',
    '伯恩斯坦': 'Bernstein',
    '肯普夫': 'Kempff',
    '阿格里奇': 'Argerich',
    '霍洛维茨': 'Horowitz',
    '鲁宾斯坦': 'Rubinstein',
    '里赫特': 'Richter',
    '吉列尔斯': 'Gilels',
    '波利尼': 'Pollini',
    '波里尼': 'Pollini',
    '布伦德尔': 'Brendel',
    '古尔德': 'Gould',
    '海菲兹': 'Heifetz',
    '奥伊斯特拉赫': 'Oistrakh',
    '斯特恩': 'Stern',
    '朱里尼': 'Giulini',
    '约胡姆': 'Jochum',
    '普列特涅夫': 'Pletnev',
    '卡尔·里希特': 'Richter',
    '约翰·里希特': 'Richter',
    '穆拉文斯基': 'Mravinsky',
    '卡拉斯': 'Callas',
    '吉利': 'Gigli',
    '费舍尔': 'Fischer',
    '内田光子': 'Uchida',
    '内田': 'Uchida',
    '王羽佳': 'Yuja Wang',
    '郎朗': 'Lang Lang',
    '罗斯特罗波维奇': 'Rostropovich',
    '杜普蕾': 'Du Pre',
    '帕尔曼': 'Perlman',
    '穆特': 'Mutter',
    '克莱默': 'Kremer',
    '阿玛迪斯': 'Amadeus',
    # Common Chinese music terms
    '交响曲': 'Symphony',
    '交响乐': 'Symphony',
    '协奏曲': 'Concerto',
    '奏鸣曲': 'Sonata',
    '四重奏': 'Quartet',
    '五重奏': 'Quintet',
    '弦乐': 'String',
    '钢琴': 'Piano',
    '钢奏': 'Piano Sonata',
    '钢协': 'Piano Concerto',
    '小提琴': 'Violin',
    '小协': 'Violin Concerto',
    '大提琴': 'Cello',
    '大奏': 'Cello Sonata',
    '管弦乐': 'Orchestra',
    '幻想': 'Fantasy',
    '变奏曲': 'Variations',
    '变奏': 'Variations',
    '序曲': 'Overture',
    '前奏曲': 'Prelude',
    '小夜曲': 'Serenade',
    '安魂曲': 'Requiem',
    '弥撒': 'Mass',
    '叙事曲': 'Ballade',
    '谐谑曲': 'Scherzo',
    '夜曲': 'Nocturne',
    '练习曲': 'Etude',
    '圆舞曲': 'Waltz',
    '波洛奈兹': 'Polonaise',
    '马祖卡': 'Mazurka',
    '舞曲': 'Dances',
    '即兴曲': 'Impromptu',
    '狂想曲': 'Rhapsody',
    '第一': 'No.1',
    '第二': 'No.2',
    '第三': 'No.3',
    '第四': 'No.4',
    '第五': 'No.5',
    '第六': 'No.6',
    '第七': 'No.7',
    '第八': 'No.8',
    '第九': 'No.9',
    '录音': 'Recordings',
    '全集': 'Complete',
    '演奏会': 'Recital',
    '西班牙': 'Spanish',
    '匈牙利': 'Hungarian',
    '发烧': '',  # Remove audiophile marketing term
    # Short form composer names in Chinese
    '贝五': 'Beethoven 5',
    '贝六': 'Beethoven 6',
    '贝七': 'Beethoven 7',
    '贝九': 'Beethoven 9',
    '贝三': 'Beethoven 3',
    '莫五': 'Mozart 5',
    '莫六': 'Mozart 6',
}

# Composer name variations (English) - maps variations to canonical name
COMPOSER_ALIASES = {
    'JS Bach': 'Bach',
    'J.S. Bach': 'Bach',
    'Johann Sebastian Bach': 'Bach',
    'J S Bach': 'Bach',
    'CPE Bach': 'CPE Bach',
    'Ludwig van Beethoven': 'Beethoven',
    'W.A. Mozart': 'Mozart',
    'Wolfgang Amadeus Mozart': 'Mozart',
    'Mozart, Wolfgang Amadeus': 'Mozart',
    'Pyotr Ilyich Tchaikovsky': 'Tchaikovsky',
    'P.I. Tchaikovsky': 'Tchaikovsky',
    'Sergei Rachmaninoff': 'Rachmaninoff',
    'Sergei Rachmaninov': 'Rachmaninoff',
    'Frederic Chopin': 'Chopin',
    'Frédéric Chopin': 'Chopin',
    'Franz Schubert': 'Schubert',
    'Robert Schumann': 'Schumann',
    'Johannes Brahms': 'Brahms',
    'Franz Liszt': 'Liszt',
    'Claude Debussy': 'Debussy',
    'Maurice Ravel': 'Ravel',
    'Igor Stravinsky': 'Stravinsky',
    'Dmitri Shostakovich': 'Shostakovich',
    'Sergei Prokofiev': 'Prokofiev',
    'Gustav Mahler': 'Mahler',
    'Anton Bruckner': 'Bruckner',
    'Richard Wagner': 'Wagner',
    'Giuseppe Verdi': 'Verdi',
    'Antonin Dvorak': 'Dvorak',
    'Antonín Dvořák': 'Dvorak',
    'Edvard Grieg': 'Grieg',
    'Jean Sibelius': 'Sibelius',
    'Bela Bartok': 'Bartok',
    'Béla Bartók': 'Bartok',
    'George Gershwin': 'Gershwin',
    'Aaron Copland': 'Copland',
    'Herbert von Karajan': 'Karajan',
    'Wilhelm Furtwängler': 'Furtwangler',
    'Wilhelm Furtwangler': 'Furtwangler',
    'Leonard Bernstein': 'Bernstein',
    'Gyorgy Ligeti': 'Ligeti',
    'György Ligeti': 'Ligeti',
    'Leos Janacek': 'Janacek',
    'Leoš Janáček': 'Janacek',
    'Nicanor Zabaleta': 'Various',  # Performer, not composer
}

# Famous performers - these should not be used as primary artist for organization
# Instead, we should look for the composer in the text
PERFORMERS = {
    # Conductors
    'Karajan', 'Furtwangler', 'Bohm', 'Abbado', 'Celibidache', 'Kleiber',
    'Klemperer', 'Fricsay', 'Jochum', 'Kubelik', 'Solti', 'Haitink',
    'Barenboim', 'Bernstein', 'Giulini', 'Mravinsky', 'Szell', 'Reiner',
    'Walter', 'Toscanini', 'Monteux', 'Beecham', 'Boult', 'Barbirolli',
    'Rattle', 'Tennstedt', 'Wand', 'Blomstedt', 'Jarvi', 'Paavo Jarvi',
    'Mehta', 'Muti', 'Chailly', 'Thielemann', 'Nelsons', 'Currentzis',
    'Pletnev', 'Feidler', 'Ormandy', 'Stokowski', 'Dorati', 'Kertesz',
    # Pianists
    'Kempff', 'Argerich', 'Horowitz', 'Rubinstein', 'Richter', 'Gilels',
    'Pollini', 'Brendel', 'Gould', 'Ashkenazy', 'Perahia', 'Zimerman',
    'Pogorelich', 'Kissin', 'Trifonov', 'Sokolov', 'Lupu', 'Schiff',
    'Uchida', 'Yuja Wang', 'Lang Lang', 'Pletnev', 'Ax', 'Serkin',
    'Arrau', 'Backhaus', 'Schnabel', 'Fischer',
    # Violinists
    'Heifetz', 'Oistrakh', 'Stern', 'Perlman', 'Mutter', 'Kremer',
    'Zukerman', 'Milstein', 'Menuhin', 'Grumiaux', 'Szeryng', 'Chung',
    # Cellists
    'Rostropovich', 'Du Pre', 'Casals', 'Fournier', 'Starker', 'Ma',
    # Other
    'Amadeus Quartet', 'Zabaleta', 'Fischer-Dieskau', 'Schwarzkopf',
    'Callas', 'Gigli', 'Pavarotti', 'Domingo', 'Carreras',
}


# =============================================================================
# Folder Renaming Constants
# =============================================================================

# Work type keywords → canonical name (multi-word first, then single-word)
WORK_TYPE_KEYWORDS = [
    # Instrument + type — plurals first, then singular
    ('String Quartets',    'StringQuartet'),
    ('String Quartet',     'StringQuartet'),
    ('String Quintets',    'StringQuintet'),
    ('String Quintet',     'StringQuintet'),
    ('String Trio',        'StringTrio'),
    ('Piano Concertos',    'PianoConcerto'),
    ('Piano Concerto',     'PianoConcerto'),
    ('Violin Concertos',   'ViolinConcerto'),
    ('Violin Concerto',    'ViolinConcerto'),
    ('Cello Concertos',    'CelloConcerto'),
    ('Cello Concerto',     'CelloConcerto'),
    ('Clarinet Concerto',  'ClarinetConcerto'),
    ('Flute Concerto',     'FluteConcerto'),
    ('Horn Concerto',      'HornConcerto'),
    ('Oboe Concerto',      'OboeConccerto'),
    ('Piano Sonatas',      'PianoSonata'),
    ('Piano Sonata',       'PianoSonata'),
    ('Violin Sonatas',     'ViolinSonata'),
    ('Violin Sonata',      'ViolinSonata'),
    ('Cello Sonatas',      'CelloSonata'),
    ('Cello Sonata',       'CelloSonata'),
    ('Piano Trios',        'PianoTrio'),
    ('Piano Trio',         'PianoTrio'),
    ('Piano Quartet',      'PianoQuartet'),
    ('Piano Quintet',      'PianoQuintet'),
    ('Piano Works',        'PianoWorks'),
    ('Organ Works',        'OrganWorks'),
    ('Hungarian Dances',   'HungarianDances'),
    ('Slavonic Dances',    'SlavonicDances'),
    # Plural forms before singular (avoid partial match)
    ('Symphonies',  'Symphony'),
    ('Symphonie',   'Symphony'),
    ('Sinfonie',    'Symphony'),
    ('Sinfonia',    'Symphony'),
    ('Symphony',    'Symphony'),
    ('Concertos',   'Concerto'),
    ('Concerto',    'Concerto'),
    ('Sonatas',     'Sonata'),
    ('Sonata',      'Sonata'),
    ('Quartets',    'Quartet'),
    ('Quartet',     'Quartet'),
    ('Quintets',    'Quintet'),
    ('Quintet',     'Quintet'),
    ('Overtures',   'Overture'),
    ('Overture',    'Overture'),
    ('Serenades',   'Serenade'),
    ('Serenade',    'Serenade'),
    ('Variations',  'Variations'),
    ('Preludes',    'Prelude'),
    ('Prelude',     'Prelude'),
    ('Etudes',      'Etude'),
    ('Etude',       'Etude'),
    ('Nocturnes',   'Nocturne'),
    ('Nocturne',    'Nocturne'),
    ('Ballades',    'Ballade'),
    ('Ballade',     'Ballade'),
    ('Waltzes',     'Waltz'),
    ('Waltz',       'Waltz'),
    ('Mazurkas',    'Mazurka'),
    ('Mazurka',     'Mazurka'),
    ('Polonaises',  'Polonaise'),
    ('Polonaise',   'Polonaise'),
    ('Impromptus',  'Impromptu'),
    ('Impromptu',   'Impromptu'),
    ('Rhapsodies',  'Rhapsody'),
    ('Rhapsody',    'Rhapsody'),
    ('Scherzos',    'Scherzo'),
    ('Scherzo',     'Scherzo'),
    ('Fantasias',   'Fantasia'),
    ('Fantasia',    'Fantasia'),
    ('Fantasy',     'Fantasia'),
    ('Suites',      'Suite'),
    ('Suite',       'Suite'),
    ('Requiem',     'Requiem'),
    ('Mass',        'Mass'),
    ('Passion',     'Passion'),
    ('Cantatas',    'Cantata'),
    ('Cantata',     'Cantata'),
    ('Recital',     'Recital'),
    ('Works',       'Works'),
]

# When only a bare number is present (e.g. "Beethoven 5"), default work type
COMPOSER_BARE_NUMBER_DEFAULT = {
    'Beethoven':    'Symphony',
    'Mozart':       'Symphony',
    'Schubert':     'Symphony',
    'Schumann':     'Symphony',
    'Brahms':       'Symphony',
    'Bruckner':     'Symphony',
    'Mahler':       'Symphony',
    'Haydn':        'Symphony',
    'Tchaikovsky':  'Symphony',
    'Dvorak':       'Symphony',
    'Sibelius':     'Symphony',
    'Shostakovich': 'Symphony',
    'Prokofiev':    'Symphony',
    'Nielsen':      'Symphony',
    'Elgar':        'Symphony',
    'Gorecki':      'Symphony',
    'Rachmaninoff': 'Symphony',
}

# Words to strip as label/format/edition noise
_LABEL_NOISE_RE = re.compile(
    r'\b(DG|EMI|Decca|Philips|RCA|CBS|Sony|SACD|HDCD|LP|'
    r'\d+CD|Boxset|Box\s*Set|Remaster(?:ed)?|\bRM\b|Digital|Stereo|Mono|'
    r'Vol(?:ume)?\.?\s*\d*)\b',
    re.IGNORECASE
)

# Words never to treat as performer names
_NON_PERFORMER_WORDS = {
    'st', 'saint', 'matthew', 'luke', 'john', 'mark', 'christmas',
    'minor', 'major', 'op', 'opus', 'bwv', 'hwv', 'kv', 'woo',
    'piano', 'violin', 'cello', 'organ', 'flute', 'oboe', 'horn',
    'string', 'chamber', 'complete', 'anniversary', 'tribute', 'edition',
    'disc', 'vol', 'volume', 'live', 'studio', 'arr', 'trans',
    'berlin', 'vienna', 'london', 'paris', 'new', 'york', 'great',
    'royal', 'national', 'philharmonic', 'philharmoniker', 'orchestra',
    'ensemble', 'quartet', 'quintet', 'trio', 'duo', 'recital',
    'recordings', 'recording', 'interview', 'interviews',
    # Venue / place words
    'hall', 'carnegie', 'theater', 'theatre', 'auditorium', 'center',
    'avenue', 'abbey', 'road', 'garden', 'gardens', 'palace',
}


def translate_chinese(text: str) -> str:
    """Translate Chinese composer/performer names and music terms to English."""
    result = text
    for chinese, english in COMPOSER_TRANSLATIONS.items():
        result = result.replace(chinese, english)
    return result


def normalize_composer(name: str) -> str:
    """Normalize composer name to canonical form."""
    name = name.strip()
    # Check aliases
    for alias, canonical in COMPOSER_ALIASES.items():
        if alias.lower() == name.lower():
            return canonical
    # Remove common suffixes
    name = re.sub(r'\s+(Piano|Violin|Cello|Symphony|Concerto|Sonata|Quartet|Quintet|String|Works|Complete).*$', '', name, flags=re.IGNORECASE)
    return name.strip()


def detect_composer(text: str) -> str | None:
    """
    Detect composer name from text using multiple strategies.
    Returns the canonical composer name or None if not found.
    """
    # First, translate any Chinese to English
    translated = translate_chinese(text)

    # Normalize separators: replace underscores and dots with spaces
    normalized = re.sub(r'[_.]', ' ', translated)

    # Also check inside brackets like [Shostakovich] or [Mahler]
    bracket_match = re.search(r'\[([A-Za-z]+)\]', normalized)
    if bracket_match:
        normalized = normalized + ' ' + bracket_match.group(1)

    # Handle concatenated names like "BeethovenPiano" -> "Beethoven Piano"
    normalized = re.sub(r'([a-z])([A-Z])', r'\1 \2', normalized)
    # Handle "Chopin24" -> "Chopin 24" or "Mozart40" -> "Mozart 40"
    normalized = re.sub(r'([a-zA-Z])(\d)', r'\1 \2', normalized)
    # Handle "24Preludes" -> "24 Preludes"
    normalized = re.sub(r'(\d)([a-zA-Z])', r'\1 \2', normalized)

    # List of known composers to search for (sorted by length descending to match longer names first)
    known_composers = [
        # Multi-word composers first
        'Vaughan Williams', 'Rimsky-Korsakov', 'Saint-Saens',
        'Hugo Wolf', 'Carl Orff', 'Richard Strauss', 'Johann Strauss',
        # Single name composers
        'Bach', 'Beethoven', 'Mozart', 'Schubert', 'Schumann', 'Brahms',
        'Wagner', 'Mahler', 'Haydn', 'Handel', 'Mendelssohn', 'Bruckner',
        'Strauss', 'Weber', 'Tchaikovsky', 'Rachmaninoff', 'Rachmaninov',
        'Shostakovich', 'Prokofiev', 'Stravinsky', 'Mussorgsky', 'Borodin',
        'Scriabin', 'Debussy', 'Ravel', 'Berlioz', 'Faure', 'Franck',
        'Bizet', 'Satie', 'Messiaen', 'Boulez', 'Verdi', 'Puccini',
        'Rossini', 'Vivaldi', 'Paganini', 'Monteverdi', 'Scarlatti', 'Respighi',
        'Chopin', 'Liszt', 'Bartok', 'Kodaly', 'Ligeti', 'Dvorak', 'Smetana',
        'Janacek', 'Grieg', 'Sibelius', 'Nielsen', 'Falla', 'Albeniz',
        'Granados', 'Rodrigo', 'Elgar', 'Britten', 'Purcell', 'Gershwin',
        'Bernstein', 'Copland', 'Ives', 'Barber', 'Schoenberg', 'Berg',
        'Webern', 'Hindemith', 'Wolf', 'Orff',
        # Italian opera composers
        'Leoncavallo', 'Mascagni', 'Donizetti', 'Bellini', 'Ponchielli',
        # French composers
        'Lalo', 'Massenet', 'Offenbach', 'Gounod', 'Chabrier', 'Dukas',
        'Poulenc', 'Milhaud', 'Honegger', 'Ibert',
        # Other composers
        'Bruch', 'Gluck', 'Telemann', 'Buxtehude', 'Pachelbel', 'Corelli',
        'Albinoni', 'Boccherini', 'Clementi', 'Czerny', 'Hummel',
        'Spohr', 'Raff', 'Loewe', 'Pfitzner', 'Reger', 'Zemlinsky',
        'Korngold', 'Weill', 'Kreisler', 'Sarasate', 'Wieniawski',
        'Vieuxtemps', 'Ysaye', 'Enescu', 'Szymanowski', 'Penderecki',
        'Gorecki', 'Part', 'Glass', 'Reich', 'Adams', 'Cage',
        'Messiaen', 'Dutilleux', 'Lutoslawski', 'Berio', 'Nono',
        'Stockhausen', 'Xenakis', 'Takemitsu', 'Tan Dun',
    ]

    # Search for known composers in the normalized text
    for composer in known_composers:
        # Match composer name with word boundaries, Chinese chars, or at string edges
        # Use looser matching since text might have Chinese characters adjacent
        pattern = r'(?:^|[\s\-_.,\u4e00-\u9fff])' + re.escape(composer) + r'(?:[\s\-_.,\u4e00-\u9fff]|$)'
        if re.search(pattern, normalized, re.IGNORECASE):
            # Return canonical name (first word for multi-word, or as-is)
            if composer in ['Hugo Wolf']:
                return 'Wolf'
            elif composer in ['Carl Orff']:
                return 'Orff'
            elif composer in ['Richard Strauss', 'Johann Strauss']:
                return 'Strauss'
            return composer

    # Also try simple substring match for common composers (fallback)
    simple_composers = ['Bach', 'Beethoven', 'Mozart', 'Brahms', 'Schubert',
                       'Schumann', 'Chopin', 'Liszt', 'Tchaikovsky', 'Dvorak',
                       'Mahler', 'Wagner', 'Verdi', 'Debussy', 'Ravel',
                       'Prokofiev', 'Shostakovich', 'Stravinsky']
    for composer in simple_composers:
        if composer.lower() in normalized.lower():
            return composer

    return None


def parse_folder_name(folder_name: str) -> tuple[str, str]:
    """
    Parse folder name to extract artist and album info.
    Handles patterns like:
      [大禾花][447400-2]Beethoven Symphony No. 5 & 7 by C. Kleiber
      [大黄标]138964 幻想交响乐 卡拉扬
    Returns (artist, album) tuple.
    """
    # Remove bracket prefixes like [大禾花], [447400-2], [大黄标]
    cleaned = re.sub(r'^\[.*?\]\s*', '', folder_name)
    # Remove any remaining bracket prefixes (may have multiple)
    while re.match(r'^\[.*?\]', cleaned):
        cleaned = re.sub(r'^\[.*?\]\s*', '', cleaned)
    # Remove leading catalog numbers like "138964 " or "447400-2 " or "284-2 " or "439 693-2"
    # Handle compound numbers like "439 693-2" first
    cleaned = re.sub(r'^[\d]+\s+[\d]+-[\d]+\s*', '', cleaned)
    # Then single catalog numbers
    cleaned = re.sub(r'^[\d]+-[\d]+\s*', '', cleaned)
    cleaned = re.sub(r'^[\d]+\s+', '', cleaned)

    # If there's a bracketed composer name like "[Shostakovich]", extract it
    bracket_composer = re.search(r'\[([A-Za-z]+)\]', cleaned)
    if bracket_composer:
        # Remove the bracket but keep the name
        cleaned = re.sub(r'\[([A-Za-z]+)\]', r'\1', cleaned)

    # Remove date suffixes like "(1756-1791)"
    cleaned = re.sub(r'\s*\(\d{4}-\d{4}\)', '', cleaned)

    # Handle "Composer, Full Name" format -> extract first part
    if ', ' in cleaned and not any(kw in cleaned for kw in ['Symphony', 'Concerto', 'Sonata', 'Quartet']):
        parts = cleaned.split(', ')
        if len(parts) == 2 and len(parts[0]) < 20:
            # Likely "Mozart, Wolfgang Amadeus" format
            cleaned = parts[0] + ' ' + parts[1]

    cleaned = cleaned.strip()

    if not cleaned:
        return ('Unknown Artist', folder_name)

    # Translate Chinese to English
    translated = translate_chinese(cleaned)

    # Try to detect composer using our comprehensive detection
    composer = detect_composer(translated)

    if composer:
        # Create a clean album name
        album = sanitize_filename(translated)
        return (composer, album)

    # Fallback: Common classical music keywords to help identify composer
    composer_works = [
        'Symphony', 'Symphonie', 'Concerto', 'Concertos', 'Sonata', 'Sonatas',
        'Quartet', 'Quartets', 'Quintet', 'Quintets', 'Piano', 'Violin', 'Cello',
        'Organ', 'Orchestra', 'Orchestral', 'Mass', 'Messe', 'Overture', 'Suite',
        'Variations', 'Works', 'Complete', 'No.', 'String', 'Chamber'
    ]

    # Try to extract composer (usually first word before work type)
    artist = None
    for keyword in composer_works:
        pattern = r'\b' + re.escape(keyword) + r'\b'
        match = re.search(pattern, translated, re.IGNORECASE)
        if match:
            idx = match.start()
            potential_artist = translated[:idx].strip()
            # Clean up common patterns like "Beethoven_" or "Brahms." or "Beethoven &"
            potential_artist = re.sub(r'[_.\-&,]+$', '', potential_artist).strip()
            if potential_artist and len(potential_artist) > 2:
                artist = normalize_composer(potential_artist)
                break

    # If no composer found, try splitting by common separators
    if not artist:
        # Try "by" separator (e.g., "... by Karajan")
        if ' by ' in translated.lower():
            parts = re.split(r'\s+by\s+', translated, flags=re.IGNORECASE)
            if len(parts) >= 2:
                # The part before "by" might contain the composer
                before_by = parts[0]
                composer_in_before = detect_composer(before_by)
                if composer_in_before:
                    artist = composer_in_before
                else:
                    # Use performer after "by" as artist
                    artist = normalize_composer(parts[-1].strip())
        # Try dash separator
        elif ' - ' in translated:
            parts = translated.split(' - ')
            first_part = parts[0].strip()
            composer_in_first = detect_composer(first_part)
            if composer_in_first:
                artist = composer_in_first
            else:
                artist = normalize_composer(first_part)

    if not artist:
        artist = 'Classical'

    album = sanitize_filename(translated)
    artist = sanitize_filename(artist)

    return (artist, album)


def get_metadata(file_path: Path) -> tuple[str, str]:
    """
    Extract artist and album metadata from an audio file.
    Falls back to parsing folder name if metadata not found.
    Returns (artist, album) tuple.
    """
    artist = None
    album = None

    try:
        audio = MutagenFile(file_path, easy=True)
        if audio is not None:
            # Try to get artist (various tag names depending on format)
            for tag in ['artist', 'albumartist', 'performer']:
                if tag in audio:
                    artist = audio[tag][0] if audio[tag] else None
                    if artist:
                        break

            # Try to get album
            if 'album' in audio:
                album = audio['album'][0] if audio['album'] else None

    except Exception as e:
        pass  # Will fall back to folder name

    # If metadata missing, try to parse from folder name
    if not artist or not album or artist == 'Unknown Artist' or album == 'Unknown Album':
        folder_name = file_path.parent.name

        # Check if this is a CD/Disc subfolder (e.g., "CD 1", "Disc 2", "CD1", "CD 1 - Piano")
        # If so, use the grandparent folder name instead
        cd_pattern = r'^(CD|Disc|DISC|cd)\s*\d+(\s*[-_].*)?$'
        if re.match(cd_pattern, folder_name, re.IGNORECASE):
            grandparent = file_path.parent.parent.name
            # Make sure grandparent isn't the root source folder
            if grandparent and not grandparent.startswith('/') and grandparent != 'myClassicMusicLibrary':
                folder_name = grandparent

        folder_artist, folder_album = parse_folder_name(folder_name)

        if not artist:
            artist = folder_artist
        if not album:
            album = folder_album

    artist = sanitize_filename(artist) if artist else 'Unknown Artist'
    album = sanitize_filename(album) if album else 'Unknown Album'

    return (artist, album)


def sanitize_filename(name: str) -> str:
    """
    Remove or replace characters that are not allowed in file/folder names.
    """
    # Characters not allowed in Windows filenames
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        name = name.replace(char, '_')

    # Remove leading/trailing whitespace and dots
    name = name.strip().strip('.')

    # Limit length
    if len(name) > 200:
        name = name[:200]

    return name if name else 'Unknown'


def is_audio_file(file_path: Path) -> bool:
    """Check if a file is a supported audio file."""
    return file_path.suffix.lower() in AUDIO_EXTENSIONS


def is_archive_file(file_path: Path) -> bool:
    """Check if a file is a supported archive file."""
    name = file_path.name.lower()
    # Check for compound extensions like .tar.gz
    for ext in ARCHIVE_EXTENSIONS:
        if name.endswith(ext):
            return True
    return False


def get_archive_type(file_path: Path) -> str:
    """Determine the type of archive."""
    name = file_path.name.lower()
    if name.endswith('.zip'):
        return 'zip'
    elif name.endswith(('.tar.gz', '.tgz')):
        return 'tar.gz'
    elif name.endswith(('.tar.bz2', '.tbz2')):
        return 'tar.bz2'
    elif name.endswith(('.tar.xz', '.txz')):
        return 'tar.xz'
    elif name.endswith('.tar'):
        return 'tar'
    elif name.endswith('.rar'):
        return 'rar'
    elif name.endswith('.7z'):
        return '7z'
    return None


def extract_archive(archive_path: Path, extract_dir: Path) -> bool:
    """
    Extract an archive to the specified directory.
    Returns True if successful, False otherwise.
    """
    archive_type = get_archive_type(archive_path)

    try:
        if archive_type == 'zip':
            with zipfile.ZipFile(archive_path, 'r') as zf:
                zf.extractall(extract_dir)
            return True

        elif archive_type in ('tar', 'tar.gz', 'tar.bz2', 'tar.xz'):
            mode = 'r'
            if archive_type == 'tar.gz':
                mode = 'r:gz'
            elif archive_type == 'tar.bz2':
                mode = 'r:bz2'
            elif archive_type == 'tar.xz':
                mode = 'r:xz'
            with tarfile.open(archive_path, mode) as tf:
                tf.extractall(extract_dir)
            return True

        elif archive_type == 'rar':
            if not HAS_RARFILE:
                print(f"  Warning: rarfile not installed. Cannot extract {archive_path.name}")
                print("  Install with: pip install rarfile")
                return False
            with rarfile.RarFile(archive_path, 'r') as rf:
                rf.extractall(extract_dir)
            return True

        elif archive_type == '7z':
            if not HAS_7Z:
                print(f"  Warning: py7zr not installed. Cannot extract {archive_path.name}")
                print("  Install with: pip install py7zr")
                return False
            with py7zr.SevenZipFile(archive_path, 'r') as sz:
                sz.extractall(extract_dir)
            return True

    except Exception as e:
        print(f"  Error extracting {archive_path.name}: {e}")
        return False

    return False


def scan_archives(source_dir: Path) -> list[Path]:
    """Recursively scan directory for archive files."""
    archives = []
    for root, dirs, files in os.walk(source_dir):
        for file in files:
            file_path = Path(root) / file
            if is_archive_file(file_path):
                archives.append(file_path)
    return archives


def scan_music_files(source_dir: Path) -> list[Path]:
    """Recursively scan directory for music files."""
    music_files = []
    for root, dirs, files in os.walk(source_dir):
        for file in files:
            file_path = Path(root) / file
            if is_audio_file(file_path):
                music_files.append(file_path)
    return music_files


def is_image_file(file_path: Path) -> bool:
    """Check if a file is a supported image file."""
    return file_path.suffix.lower() in IMAGE_EXTENSIONS


def scan_image_files(source_dir: Path) -> list[Path]:
    """Recursively scan directory for image files."""
    image_files = []
    for root, dirs, files in os.walk(source_dir):
        for file in files:
            file_path = Path(root) / file
            if is_image_file(file_path):
                image_files.append(file_path)
    return image_files


def get_folder_destination(folder_path: Path, source_root: Path) -> tuple[str, str]:
    """
    Determine the artist/album destination for a source folder.
    Uses the same logic as music file organization.
    """
    # Get the relative folder name from source root
    folder_name = folder_path.name

    # Check if this is a CD/Disc subfolder
    cd_pattern = r'^(CD|Disc|DISC|cd)\s*\d+(\s*[-_].*)?$'
    if re.match(cd_pattern, folder_name, re.IGNORECASE):
        # Use parent folder instead
        parent = folder_path.parent
        if parent != source_root:
            folder_name = parent.name

    return parse_folder_name(folder_name)


def process_cover_images(source_dir: str, output_dir: str, copy_mode: bool = True, dry_run: bool = False):
    """
    Copy/move cover images from source folders to their corresponding organized album folders.
    """
    source_path = Path(source_dir).resolve()
    output_path = Path(output_dir).resolve()

    if not source_path.exists():
        print(f"Error: Source directory '{source_path}' does not exist.")
        return

    print(f"\nScanning for cover images in: {source_path}")
    image_files = scan_image_files(source_path)

    if not image_files:
        print("No cover images found.")
        return

    print(f"Found {len(image_files)} image file(s).\n")

    action = "copy" if copy_mode else "move"
    if dry_run:
        print(f"[DRY RUN] Showing what would be {action}d:\n")

    success_count = 0
    error_count = 0

    # Group images by their parent folder
    folder_images = {}
    for img_path in image_files:
        parent = img_path.parent
        if parent not in folder_images:
            folder_images[parent] = []
        folder_images[parent].append(img_path)

    for folder, images in folder_images.items():
        artist, album = get_folder_destination(folder, source_path)

        dest_dir = output_path / artist / album

        for img_path in images:
            dest_file = dest_dir / img_path.name

            # Handle duplicate filenames
            if dest_file.exists() and not dry_run:
                base_name = dest_file.stem
                extension = dest_file.suffix
                counter = 1
                while dest_file.exists():
                    dest_file = dest_dir / f"{base_name}_{counter}{extension}"
                    counter += 1

            if dry_run:
                print(f"  {img_path.name}")
                print(f"    -> {artist}/{album}/\n")
                success_count += 1
            else:
                try:
                    # Only copy if destination directory exists (album was organized)
                    if dest_dir.exists():
                        if copy_mode:
                            shutil.copy2(img_path, dest_file)
                        else:
                            shutil.move(str(img_path), str(dest_file))
                        print(f"  {action.capitalize()}d: {img_path.name} -> {artist}/{album}/")
                        success_count += 1
                    else:
                        # Skip if album folder doesn't exist
                        pass
                except Exception as e:
                    print(f"  Error processing {img_path.name}: {e}")
                    error_count += 1

    print(f"\n{'='*50}")
    print("Cover Images Summary:")
    print(f"  Images processed: {success_count}")
    if error_count > 0:
        print(f"  Errors: {error_count}")


def process_music_files(music_files: list[Path], output_path: Path, copy_mode: bool, dry_run: bool) -> tuple[int, int]:
    """
    Process a list of music files and organize them.
    Returns (success_count, error_count) tuple.
    """
    action = "copy" if copy_mode else "move"
    success_count = 0
    error_count = 0

    for file_path in music_files:
        artist, album = get_metadata(file_path)

        # Create destination path: output_dir/Artist/Album/filename
        dest_dir = output_path / artist / album
        dest_file = dest_dir / file_path.name

        # Handle duplicate filenames
        if dest_file.exists() and not dry_run:
            base_name = dest_file.stem
            extension = dest_file.suffix
            counter = 1
            while dest_file.exists():
                dest_file = dest_dir / f"{base_name}_{counter}{extension}"
                counter += 1

        if dry_run:
            print(f"  {file_path}")
            print(f"    -> {dest_file}\n")
            success_count += 1
        else:
            try:
                # Create destination directory
                dest_dir.mkdir(parents=True, exist_ok=True)

                if copy_mode:
                    shutil.copy2(file_path, dest_file)
                else:
                    shutil.move(str(file_path), str(dest_file))

                print(f"  {action.capitalize()}d: {file_path.name}")
                print(f"    -> {artist}/{album}/")
                success_count += 1

            except Exception as e:
                print(f"  Error processing {file_path.name}: {e}")
                error_count += 1

    return success_count, error_count


def organize_music(source_dir: str, output_dir: str, copy_mode: bool = False, dry_run: bool = False, extract_archives: bool = True):
    """
    Organize music files from source_dir into output_dir by Artist/Album structure.

    Args:
        source_dir: Source directory to scan for music files
        output_dir: Destination directory for organized files
        copy_mode: If True, copy files instead of moving them
        dry_run: If True, only show what would be done without making changes
        extract_archives: If True, extract and process music from archive files
    """
    source_path = Path(source_dir).resolve()
    output_path = Path(output_dir).resolve()

    if not source_path.exists():
        print(f"Error: Source directory '{source_path}' does not exist.")
        return

    if not source_path.is_dir():
        print(f"Error: '{source_path}' is not a directory.")
        return

    # Statistics
    total_success = 0
    total_errors = 0
    archives_processed = 0

    # First, scan for regular music files
    print(f"Scanning for music files in: {source_path}")
    music_files = scan_music_files(source_path)
    print(f"Found {len(music_files)} music file(s).")

    # Scan for archives if enabled
    archives = []
    if extract_archives:
        archives = scan_archives(source_path)
        if archives:
            print(f"Found {len(archives)} archive(s) to extract.")

    print()

    action = "copy" if copy_mode else "move"
    if dry_run:
        print(f"[DRY RUN] Showing what would be {action}d:\n")

    # Process regular music files
    if music_files:
        print("Processing music files...")
        success, errors = process_music_files(music_files, output_path, copy_mode, dry_run)
        total_success += success
        total_errors += errors

    # Process archives
    if archives and extract_archives:
        print("\nProcessing archives...")
        for archive_path in archives:
            print(f"\nExtracting: {archive_path.name}")

            if dry_run:
                print(f"  [DRY RUN] Would extract and process music from {archive_path.name}")
                archives_processed += 1
                continue

            # Create a temporary directory for extraction
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_path = Path(temp_dir)

                # Extract the archive
                if extract_archive(archive_path, temp_path):
                    # Scan for music files in extracted content
                    extracted_music = scan_music_files(temp_path)

                    if extracted_music:
                        print(f"  Found {len(extracted_music)} music file(s) in archive.")
                        # Always copy from temp dir (since it will be deleted)
                        success, errors = process_music_files(extracted_music, output_path, copy_mode=True, dry_run=False)
                        total_success += success
                        total_errors += errors
                        archives_processed += 1
                    else:
                        print(f"  No music files found in archive.")

                    # Check for nested archives
                    nested_archives = scan_archives(temp_path)
                    if nested_archives:
                        print(f"  Warning: Found {len(nested_archives)} nested archive(s). Nested extraction not supported.")

    # Print summary
    print(f"\n{'='*50}")
    print("Summary:")
    total_files = len(music_files) + total_success - len(music_files) if archives else len(music_files)
    print(f"  Music files processed: {total_success}")
    if archives:
        print(f"  Archives processed: {archives_processed}/{len(archives)}")
    if total_errors > 0:
        print(f"  Errors: {total_errors}")


def file_hash(file_path: Path, block_size: int = 65536) -> str:
    """Compute MD5 hash of a file's contents."""
    h = hashlib.md5()
    with open(file_path, 'rb') as f:
        for block in iter(lambda: f.read(block_size), b''):
            h.update(block)
    return h.hexdigest()


def deduplicate_music(target_dir: str, dry_run: bool = False):
    """
    Scan target_dir for files created by the duplicate-rename logic (e.g. song_1.flac).
    For each such file, check if the original (song.flac) exists in the same folder.
    If both hash identically, delete the suffixed copy.
    Only hashes the small set of suffixed files and their originals — fast.
    """
    target_path = Path(target_dir).resolve()
    if not target_path.exists():
        print(f"Error: Target directory '{target_path}' does not exist.")
        return

    print(f"\nScanning for duplicates in: {target_path}")
    if dry_run:
        print("[DRY RUN] No files will be deleted.\n")

    # Find all audio files whose stem ends with _<number>
    suffix_pattern = re.compile(r'^(.+)_(\d+)$')
    suffixed = [
        p for p in target_path.rglob('*')
        if p.is_file()
        and p.suffix.lower() in AUDIO_EXTENSIONS
        and suffix_pattern.match(p.stem)
    ]

    if not suffixed:
        print("No suffixed duplicate candidates found.")
        return

    print(f"Found {len(suffixed)} candidate file(s) with numeric suffixes.\n")

    total_removed = 0
    total_bytes_saved = 0

    for dup in suffixed:
        m = suffix_pattern.match(dup.stem)
        original_stem = m.group(1)
        original = dup.parent / (original_stem + dup.suffix)

        if not original.exists():
            # Original is gone; this file is the only copy — skip
            continue

        try:
            if file_hash(dup) == file_hash(original):
                size = dup.stat().st_size
                rel = dup.relative_to(target_path)
                orig_rel = original.relative_to(target_path)
                print(f"  KEEP:   {orig_rel}")
                print(f"  DELETE: {rel}  ({size / 1024 / 1024:.1f} MB)")
                if not dry_run:
                    dup.unlink()
                total_removed += 1
                total_bytes_saved += size
                print()
            else:
                print(f"  SKIP (different content): {dup.relative_to(target_path)}")
        except Exception as e:
            print(f"  Warning: Could not compare {dup.name}: {e}")

    print(f"{'='*50}")
    print("Deduplication Summary:")
    print(f"  Duplicate files {'would be ' if dry_run else ''}removed: {total_removed}")
    print(f"  Space {'freed' if not dry_run else 'that would be freed'}: {total_bytes_saved / 1024 / 1024:.1f} MB")


def extract_work_info(folder_name: str, composer: str) -> tuple:
    """
    Parse a folder name and extract structured info for renaming.
    Returns (work_type, numbers, performers, year, is_complete).

    Pipeline:
      translate Chinese → split CamelCase → strip noise/labels → extract year
      → remove composer → detect 'Complete' → detect work type → extract numbers
      → apply bare-number default → detect performers from remainder
    """
    # 1. Translate Chinese text to English
    text = translate_chinese(folder_name)

    # 2. Strip bracket prefixes like [大禾花] and catalog numbers
    text = re.sub(r'\[.*?\]', ' ', text)
    text = re.sub(r'^[\d]+\s+[\d]+-[\d]+\s*', '', text)
    text = re.sub(r'^[\d]+-[\d]+\s*', '', text)
    text = re.sub(r'^[\d]{3,}\s+', '', text)

    # 3. Split CamelCase (e.g. BeethovenSymphony → Beethoven Symphony)
    text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)
    text = re.sub(r'([A-Z])([A-Z][a-z])', r'\1 \2', text)

    # 4. Normalize underscores/dots to spaces
    text = re.sub(r'[_.]', ' ', text)

    # 5. Strip label/format noise BEFORE digit-letter split so "6CD" / "CD1" match whole
    text = re.sub(r'\bCD\s*\d+\b', ' ', text, flags=re.IGNORECASE)   # CD1, CD 2, etc.
    text = _LABEL_NOISE_RE.sub(' ', text)

    # 6. Split digit-letter boundaries (e.g. "Sonata8"→"Sonata 8", "4Symphony"→"4 Symphony")
    text = re.sub(r'([a-zA-Z])(\d)', r'\1 \2', text)
    text = re.sub(r'(\d)([a-zA-Z])', r'\1 \2', text)

    # 7. Strip Chinese count measure words (e.g. "21首" = "21 pieces") before
    #    non-ASCII removal so the number isn't left as a false work number
    text = re.sub(r'\d+首', ' ', text)
    # Strip remaining untranslated Chinese/non-ASCII characters (replace with space)
    text = re.sub(r'[^\x00-\x7F]+', ' ', text)

    # 6. Extract year (keep for output, remove from text)
    year = None
    year_m = re.search(r'\b(19\d{2}|20\d{2})\b', text)
    if year_m:
        year = year_m.group(1)
        text = text[:year_m.start()] + text[year_m.end():]

    # 7. Remove composer name from text
    if composer and composer not in ('Classical', 'Unknown Artist', 'Unknown'):
        text = re.sub(r'\b' + re.escape(composer) + r'\b', ' ', text, flags=re.IGNORECASE)

    # 8. Check for "Complete" modifier
    is_complete = bool(re.search(r'\bComplete\b', text, re.IGNORECASE))
    text = re.sub(r'\bComplete\b', ' ', text, flags=re.IGNORECASE)

    # 9. Strip opus/catalog number patterns BEFORE work type detection
    #    No left word-boundary so "Sonataop38" and "op 38" are both caught
    text = re.sub(r'op(?:us)?\.?\s*\d+(?:[\s,]+\d+)*', ' ', text, flags=re.IGNORECASE)
    text = re.sub(r'\b(?:BWV|HWV|KV?|D\.?|Hob)[.\s]*\d+\b', ' ', text, flags=re.IGNORECASE)
    # Strip standalone "CD" remaining after digit-letter split
    text = re.sub(r'\bCD\b', ' ', text, flags=re.IGNORECASE)

    text = re.sub(r'\s+', ' ', text).strip()

    # 10. Detect work type — multi-word keywords checked first
    work_type = None
    for keyword, canonical in WORK_TYPE_KEYWORDS:
        pattern = r'\b' + re.escape(keyword) + r'\b'
        if re.search(pattern, text, re.IGNORECASE):
            work_type = canonical
            text = re.sub(pattern, ' ', text, flags=re.IGNORECASE)
            break

    # 11. Extract work numbers (No.5, No 5, No5)
    numbers = []
    for m in re.finditer(r'\bNo[.\s]*(\d+)\b', text, re.IGNORECASE):
        numbers.append(m.group(1))
    text = re.sub(r'\bNo[.\s]*\d+\b', ' ', text, flags=re.IGNORECASE)

    # Bare 1–2 digit numbers if no "No." form was found
    if not numbers:
        bare = re.findall(r'(?<![.\d])\b(\d{1,2})\b(?![.\d])', text)
        if bare:
            numbers = bare
            text = re.sub(r'(?<![.\d])\b\d{1,2}\b(?![.\d])', ' ', text)

    # 11. Apply per-composer default work type for bare numbers
    if not work_type and numbers and not is_complete:
        work_type = COMPOSER_BARE_NUMBER_DEFAULT.get(composer)

    # 12. Detect performers from whatever text remains
    # Strip common filler words first
    for filler in ('by', 'with', 'and', 'the', 'von', 'van', 'de', 'at',
                   'in', 'for', 'op', 'opp', 'arr', 'live', 'nos', 'no'):
        text = re.sub(r'\b' + filler + r'\b', ' ', text, flags=re.IGNORECASE)
    text = re.sub(r'[\-,&]+', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()

    performers = []
    if text:
        # Prefer exact matches against known PERFORMERS (longest match first)
        remaining = text
        for perf in sorted(PERFORMERS, key=len, reverse=True):
            pattern = r'\b' + re.escape(perf) + r'\b'
            if re.search(pattern, remaining, re.IGNORECASE):
                performers.append(perf)
                remaining = re.sub(pattern, ' ', remaining, flags=re.IGNORECASE)

        # Build extended blocklist: non-performer words + all work type canonical names
        work_type_names = {canonical.lower() for _, canonical in WORK_TYPE_KEYWORDS}
        extended_blocklist = _NON_PERFORMER_WORDS | work_type_names

        # Any leftover capitalized tokens not in the blocklist are potential names
        for token in re.split(r'\s+', remaining):
            token = token.strip()
            if (len(token) >= 3
                    and token[0].isupper()
                    and token.lower() not in extended_blocklist):
                performers.append(token)

    return (work_type, numbers, performers, year, is_complete)


def generate_folder_name(composer: str, work_type: str | None, numbers: list,
                         performers: list, year: str | None,
                         is_complete: bool) -> str:
    """
    Assemble the standardized album folder name.
    Format: Composer-WorkType_NoX_NoY-Performer_Conductor_Year
    """
    parts = [composer]

    # Work segment: WorkType_NoX  or  WorkType_Complete
    work_seg = ''
    if work_type:
        work_seg = work_type
        if is_complete:
            work_seg += '_Complete'
        elif numbers:
            # Format: WorkType_No8_13_14 (single "No" prefix, rest joined with _)
            work_seg += '_No' + '_'.join(numbers)
    elif is_complete:
        work_seg = 'Complete'
    elif numbers:
        work_seg = 'No' + '_'.join(numbers)

    if work_seg:
        parts.append(work_seg)

    # Performer segment: Perf1_Perf2_Year
    if performers:
        perf_seg = '_'.join(performers)
        if year:
            perf_seg += f'_{year}'
        parts.append(perf_seg)
    elif year:
        parts.append(year)

    return '-'.join(parts)


def rename_album_folders(target_dir: str, dry_run: bool = False):
    """
    Walk TARGET_DIR/Composer/Album and rename each album subfolder to the
    standardized format: Composer-WorkType_NoX-Performer
    """
    target_path = Path(target_dir).resolve()
    if not target_path.exists():
        print(f"Error: Target directory '{target_path}' does not exist.")
        return

    print(f"\nRenaming album folders in: {target_path}")
    if dry_run:
        print("[DRY RUN] No folders will be renamed.\n")

    renamed = 0
    unchanged = 0
    errors = 0

    for composer_dir in sorted(target_path.iterdir()):
        if not composer_dir.is_dir():
            continue

        composer = composer_dir.name
        print(f"\n{composer}/")

        for album_dir in sorted(composer_dir.iterdir()):
            if not album_dir.is_dir():
                continue

            old_name = album_dir.name

            # Bare disc folders (CD1, CD2, Disc 1 …) — preserve the disc number
            bare_disc = re.match(r'^(?:CD|Disc)\s*(\d+)$', old_name, re.IGNORECASE)
            if bare_disc:
                new_name = sanitize_filename(f"{composer}-CD{bare_disc.group(1)}")
                if new_name != old_name:
                    new_path = composer_dir / new_name
                    if dry_run:
                        print(f"  {old_name}")
                        print(f"  → {new_name}")
                        renamed += 1
                    else:
                        try:
                            if not new_path.exists():
                                album_dir.rename(new_path)
                                print(f"  {old_name}  →  {new_name}")
                                renamed += 1
                            else:
                                print(f"  SKIP (name conflict): {new_name}")
                                unchanged += 1
                        except Exception as e:
                            print(f"  Error renaming '{old_name}': {e}")
                            errors += 1
                continue

            # For catch-all "Classical" folder try to detect real composer/artist
            effective_composer = composer
            if composer in ('Classical', 'Unknown Artist', 'Unknown'):
                translated = translate_chinese(old_name)
                detected = detect_composer(translated)
                if not detected:
                    # Also check against known performers (e.g. Horowitz folder)
                    for perf in sorted(PERFORMERS, key=len, reverse=True):
                        if re.search(r'\b' + re.escape(perf) + r'\b', translated, re.IGNORECASE):
                            detected = perf
                            break
                if detected:
                    effective_composer = detected

            work_type, numbers, performers, year, is_complete = extract_work_info(
                old_name, effective_composer
            )
            new_name = generate_folder_name(
                effective_composer, work_type, numbers, performers, year, is_complete
            )
            new_name = sanitize_filename(new_name)

            if new_name == old_name:
                unchanged += 1
                continue

            new_path = composer_dir / new_name

            if dry_run:
                print(f"  {old_name}")
                print(f"  → {new_name}")
                renamed += 1
            else:
                try:
                    if new_path.exists():
                        print(f"  SKIP (name conflict): {new_name}")
                        unchanged += 1
                        continue
                    album_dir.rename(new_path)
                    print(f"  {old_name}")
                    print(f"  → {new_name}")
                    renamed += 1
                except Exception as e:
                    print(f"  Error renaming '{old_name}': {e}")
                    errors += 1

    print(f"\n{'='*50}")
    print("Folder Rename Summary:")
    print(f"  Renamed:   {renamed}")
    print(f"  Unchanged: {unchanged}")
    if errors:
        print(f"  Errors:    {errors}")


def main():
    """Run the music organizer with configured settings."""
    print("=" * 50)
    print("Music File Organizer")
    print("=" * 50)
    print(f"\nSource directory: {SOURCE_DIR}")
    print(f"Target directory: {TARGET_DIR}")
    print(f"Mode: {'Copy' if COPY_MODE else 'Move'} files")
    print(f"Extract archives: {'Yes' if EXTRACT_ARCHIVES else 'No'}")
    print(f"Process covers: {'Yes' if PROCESS_COVERS else 'No'}")
    print(f"Deduplicate: {'Yes' if DEDUPLICATE else 'No'}")
    print(f"Rename folders: {'Yes' if RENAME_FOLDERS else 'No'}")
    if DRY_RUN:
        print("*** DRY RUN MODE - No changes will be made ***")

    # Print supported archive formats
    print("\nSupported archive formats: .zip, .tar, .tar.gz, .tar.bz2, .tar.xz", end="")
    if HAS_RARFILE:
        print(", .rar", end="")
    if HAS_7Z:
        print(", .7z", end="")
    print("\n")

    organize_music(
        source_dir=SOURCE_DIR,
        output_dir=TARGET_DIR,
        copy_mode=COPY_MODE,
        dry_run=DRY_RUN,
        extract_archives=EXTRACT_ARCHIVES
    )

    # Process cover images if enabled
    if PROCESS_COVERS:
        process_cover_images(
            source_dir=SOURCE_DIR,
            output_dir=TARGET_DIR,
            copy_mode=COPY_MODE,
            dry_run=DRY_RUN
        )

    # Deduplicate organized files if enabled
    if DEDUPLICATE:
        deduplicate_music(target_dir=TARGET_DIR, dry_run=DRY_RUN)

    # Rename album folders to standardized format if enabled
    if RENAME_FOLDERS:
        rename_album_folders(target_dir=TARGET_DIR, dry_run=DRY_RUN)


if __name__ == '__main__':
    main()
