#!/usr/bin/env python3
"""
generate_requirements.py

Scan a folder (and all subfolders) for Python files, find every third-party
module they import, and write a requirements.txt you can install with:

    pip install -r requirements.txt

Usage:
    python generate_requirements.py [FOLDER] [-o OUTPUT] [--pin] [--include-unresolved]

Examples:
    python generate_requirements.py                    # scan current folder
    python generate_requirements.py ~/projects/myapp   # scan another folder
    python generate_requirements.py . --pin            # add versions installed here (pkg==1.2.3)

How it works:
  * Each .py file is parsed with Python's own parser (ast), so imports inside
    comments or strings are ignored, and imports inside functions or
    try/except blocks are still found.
  * Standard-library modules (os, json, re, ...) are skipped.
  * Modules that belong to the scanned project itself (other .py files or
    package folders in it) are skipped, as are relative imports (from . import x).
  * Import names are translated to the names used on PyPI where they differ
    (e.g. "import cv2" -> opencv-python, "import yaml" -> PyYAML). If the package
    is installed in the Python running this script, its real distribution name
    is looked up automatically.

Requires Python 3.8+ (3.10+ recommended for the most accurate stdlib detection).
"""

import argparse
import ast
import os
import re
import sys
from pathlib import Path

try:
    from importlib import metadata as importlib_metadata
except ImportError:  # Python < 3.8
    importlib_metadata = None

# Folders that should never be scanned (virtual envs, caches, VCS, build output).
SKIP_DIRS = {
    ".git", ".hg", ".svn", "__pycache__", ".mypy_cache", ".pytest_cache",
    ".tox", ".nox", ".venv", "venv", "env", ".env", "virtualenv",
    "node_modules", "build", "dist", ".eggs", "site-packages", ".idea", ".vscode",
}

# Import name -> PyPI package name, for common packages where they differ.
IMPORT_TO_PACKAGE = {
    "cv2": "opencv-python",
    "PIL": "Pillow",
    "sklearn": "scikit-learn",
    "skimage": "scikit-image",
    "yaml": "PyYAML",
    "bs4": "beautifulsoup4",
    "dateutil": "python-dateutil",
    "dotenv": "python-dotenv",
    "jwt": "PyJWT",
    "serial": "pyserial",
    "usb": "pyusb",
    "Crypto": "pycryptodome",
    "OpenSSL": "pyOpenSSL",
    "MySQLdb": "mysqlclient",
    "psycopg2": "psycopg2-binary",
    "magic": "python-magic",
    "docx": "python-docx",
    "pptx": "python-pptx",
    "fitz": "PyMuPDF",
    "telegram": "python-telegram-bot",
    "discord": "discord.py",
    "github": "PyGithub",
    "gi": "PyGObject",
    "wx": "wxPython",
    "win32api": "pywin32",
    "win32con": "pywin32",
    "win32com": "pywin32",
    "win32gui": "pywin32",
    "pythoncom": "pywin32",
    "pywintypes": "pywin32",
    "attr": "attrs",
    "google.protobuf": "protobuf",
    "google.cloud.storage": "google-cloud-storage",
    "google.cloud.bigquery": "google-cloud-bigquery",
    "googleapiclient": "google-api-python-client",
    "Levenshtein": "python-Levenshtein",
    "slugify": "python-slugify",
    "socks": "PySocks",
    "zmq": "pyzmq",
    "lxml": "lxml",
    "Bio": "biopython",
    "osgeo": "GDAL",
    "OpenGL": "PyOpenGL",
    "pkg_resources": "setuptools",
    "speech_recognition": "SpeechRecognition",
    "sentencepiece": "sentencepiece",
    "tensorflow_hub": "tensorflow-hub",
    "dns": "dnspython",
    "nmap": "python-nmap",
    "ldap": "python-ldap",
    "keras": "keras",
    "markdown": "Markdown",
    "jose": "python-jose",
    "multipart": "python-multipart",
    "kafka": "kafka-python",
    "Xlib": "python-xlib",
    "pyautogui": "PyAutoGUI",
}

# Fallback list of standard-library modules for Python < 3.10
# (3.10+ uses sys.stdlib_module_names, which is exact).
_FALLBACK_STDLIB = set("""
__future__ _thread abc aifc argparse array ast asynchat asyncio asyncore atexit
audioop base64 bdb binascii bisect builtins bz2 calendar cgi cgitb chunk cmath cmd
code codecs codeop collections colorsys compileall concurrent configparser
contextlib contextvars copy copyreg cProfile crypt csv ctypes curses dataclasses
datetime dbm decimal difflib dis distutils doctest email encodings ensurepip enum
errno faulthandler fcntl filecmp fileinput fnmatch fractions ftplib functools gc
getopt getpass gettext glob graphlib grp gzip hashlib heapq hmac html http imaplib
imghdr imp importlib inspect io ipaddress itertools json keyword lib2to3 linecache
locale logging lzma mailbox mailcap marshal math mimetypes mmap modulefinder msilib
msvcrt multiprocessing netrc nis nntplib ntpath numbers opcode operator optparse os
ossaudiodev pathlib pdb pickle pickletools pipes pkgutil platform plistlib poplib
posix posixpath pprint profile pstats pty pwd py_compile pyclbr pydoc queue quopri
random re readline reprlib resource rlcompleter runpy sched secrets select
selectors shelve shlex shutil signal site smtpd smtplib sndhdr socket socketserver
spwd sqlite3 sre_compile sre_constants sre_parse ssl stat statistics string
stringprep struct subprocess sunau symtable sys sysconfig syslog tabnanny tarfile
telnetlib tempfile termios textwrap threading time timeit tkinter token tokenize
tomllib trace traceback tracemalloc tty turtle turtledemo types typing
unicodedata unittest urllib uu uuid venv warnings wave weakref webbrowser winreg
winsound wsgiref xdrlib xml xmlrpc zipapp zipfile zipimport zlib zoneinfo
urllib2 urlparse httplib cPickle cStringIO StringIO ConfigParser Queue Tkinter
HTMLParser commands thread SocketServer SimpleHTTPServer BaseHTTPServer cookielib
""".split())  # last two lines: Python 2 standard-library names

STDLIB = set(getattr(sys, "stdlib_module_names", ())) | _FALLBACK_STDLIB | set(sys.builtin_module_names)


def iter_python_files(root: Path):
    """Yield every .py / .pyw file under root, skipping venvs, caches, etc."""
    for dirpath, dirnames, filenames in os.walk(root):
        # Prune in place so os.walk doesn't descend into skipped folders.
        dirnames[:] = [
            d for d in dirnames
            if d not in SKIP_DIRS
            and not d.endswith(".egg-info")
            and not (Path(dirpath, d) / "pyvenv.cfg").exists()  # any virtualenv
        ]
        for name in filenames:
            if name.endswith((".py", ".pyw")):
                yield Path(dirpath, name)


def find_local_modules(root: Path, files):
    """Names that refer to the project's own modules/packages (not to install)."""
    local = set()
    for f in files:
        local.add(f.stem)  # module.py -> "module"
        # Every folder between root and the file could be an importable package.
        for parent in f.relative_to(root).parents:
            if parent.name:
                local.add(parent.name)
    return local


_IMPORT_RE = re.compile(r"^[ \t]*(?:from[ \t]+([\w.]+)[ \t]+import|import[ \t]+([\w.,\t ]+))", re.M)


def read_source(path: Path) -> str:
    for encoding in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return ""


def extract_imports(path: Path):
    """Return the set of full dotted module names imported by one file."""
    source = read_source(path)
    names = set()
    try:
        tree = ast.parse(source, filename=str(path))
    except (SyntaxError, ValueError):
        # e.g. Python 2 code: fall back to a simple line-based regex.
        for match in _IMPORT_RE.finditer(source):
            if match.group(1):
                names.add(match.group(1))
            else:
                for part in match.group(2).split(","):
                    part = part.strip().split(" as ")[0].strip()
                    if part:
                        names.add(part)
        return names, False

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:  # skip relative imports
                # Keep "module.name" so e.g. "from google.cloud import storage"
                # can be matched to google-cloud-storage.
                for alias in node.names:
                    names.add(node.module if alias.name == "*" else f"{node.module}.{alias.name}")
    return names, True


def installed_distributions():
    """Map top-level import name -> list of installed distribution names."""
    if importlib_metadata is None or not hasattr(importlib_metadata, "packages_distributions"):
        return {}
    try:
        return importlib_metadata.packages_distributions()
    except Exception:
        return {}


def resolve_package(module: str, installed: dict):
    """Turn a dotted import name into a PyPI package name. Returns (name, resolved?)."""
    top = module.split(".")[0]
    # Most specific explicit mapping wins (e.g. google.cloud.storage).
    parts = module.split(".")
    for i in range(len(parts), 0, -1):
        candidate = ".".join(parts[:i])
        if candidate in IMPORT_TO_PACKAGE:
            return IMPORT_TO_PACKAGE[candidate], True
    # Namespace packages (google, azure) are shared by many distributions,
    # so only trust the installed lookup when it gives a single answer.
    if top in installed and len(set(installed[top])) == 1:
        return installed[top][0], True
    return top, False


def installed_version(package: str):
    if importlib_metadata is None:
        return None
    try:
        return importlib_metadata.version(package)
    except Exception:
        return None


def main():
    parser = argparse.ArgumentParser(
        description="Generate requirements.txt from the imports in a folder of Python files."
    )
    parser.add_argument("folder", nargs="?", default=".", help="Folder to scan (default: current folder)")
    parser.add_argument("-o", "--output", default=None,
                        help="Output file (default: requirements.txt inside the scanned folder)")
    parser.add_argument("--pin", action="store_true",
                        help="Pin versions installed in this Python environment (pkg==x.y.z)")
    parser.add_argument("-q", "--quiet", action="store_true", help="Only print errors")
    args = parser.parse_args()

    root = Path(args.folder).expanduser().resolve()
    if not root.is_dir():
        sys.exit(f"Error: {root} is not a folder.")
    output = Path(args.output).expanduser() if args.output else root / "requirements.txt"

    files = list(iter_python_files(root))
    if not files:
        sys.exit(f"No Python files found in {root}.")

    local_modules = find_local_modules(root, files)
    installed = installed_distributions()

    packages = {}          # package name (lowercase key) -> display name
    used_by = {}           # package key -> set of files (for the summary)
    unparsed = []

    for f in files:
        imports, parsed_ok = extract_imports(f)
        if not parsed_ok:
            unparsed.append(f)
        for module in imports:
            top = module.split(".")[0]
            if not top or top in STDLIB or top in local_modules or top.startswith("_"):
                continue
            name, _ = resolve_package(module, installed)
            key = name.lower().replace("_", "-")
            packages.setdefault(key, name)
            used_by.setdefault(key, set()).add(f.relative_to(root))

    lines = []
    for key in sorted(packages):
        name = packages[key]
        if args.pin:
            version = installed_version(name)
            lines.append(f"{name}=={version}" if version else name)
        else:
            lines.append(name)

    output.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

    if not args.quiet:
        print(f"Scanned {len(files)} Python file(s) in {root}")
        if unparsed:
            print(f"Note: {len(unparsed)} file(s) couldn't be parsed as Python 3; "
                  "imports were read with a simpler fallback:")
            for f in unparsed:
                print(f"  - {f.relative_to(root)}")
        if lines:
            print(f"Found {len(lines)} third-party package(s):")
            for key in sorted(packages):
                files_list = ", ".join(sorted(str(p) for p in used_by[key])[:3])
                more = len(used_by[key]) - 3
                suffix = f" (+{more} more)" if more > 0 else ""
                print(f"  {packages[key]:<28} used in {files_list}{suffix}")
        else:
            print("No third-party packages found (only standard library / local imports).")
        print(f"\nWrote {output}")
        print(f"Install with:  pip install -r \"{output}\"")


if __name__ == "__main__":
    main()
