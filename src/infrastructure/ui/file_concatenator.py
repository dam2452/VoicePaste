import argparse
import importlib
import os
from pathlib import Path
import sys
import threading
from typing import (
    Callable,
    List,
    Optional,
    Set,
)

_DEFAULT_EXCLUDE_DIRS = {'.git', '__pycache__', 'node_modules', '.venv', 'venv', '.idea', '.vs'}
_SEPARATOR_LINE = '#' * 80
DEFAULT_MAX_FILE_SIZE_KB = 500


def _iter_source_files(root: Path, extensions: Set[str], exclude_dirs: Set[str]) -> List[Path]:
    matched: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [d for d in dirnames if d not in exclude_dirs]
        for filename in filenames:
            if os.path.splitext(filename)[1].lower() not in extensions:
                continue
            candidate = Path(dirpath) / filename
            try:
                if candidate.is_file():
                    matched.append(candidate)
            except OSError:
                continue
    return matched


def read_file_safe(file_path: Path) -> Optional[str]:
    for encoding in ('utf-8', 'utf-8-sig', 'latin-1'):
        try:
            return file_path.read_text(encoding=encoding)
        except (UnicodeDecodeError, LookupError):
            continue
        except OSError:
            return None
    return None


def _render_output(
    collected: list[tuple[Path, Path]],
    root: Optional[Path],
    extensions: Set[str],
    max_size_bytes: int,
    include_summary: bool,
) -> str:
    output_parts: list[str] = []
    skipped_files: list[str] = []
    processed_count = 0

    for file_path, relative_path in collected:
        try:
            file_size = file_path.stat().st_size
        except OSError as e:
            skipped_files.append(f"{relative_path} (not accessible: {e.strerror or e})")
            continue

        if file_size > max_size_bytes:
            skipped_files.append(f"{relative_path} (too large)")
            continue

        content = read_file_safe(file_path)
        if content is None:
            skipped_files.append(f"{relative_path} (encoding error)")
            continue

        file_block = f"{_SEPARATOR_LINE}\n# FILE: {relative_path}\n{_SEPARATOR_LINE}\n{content}"
        if not content.endswith('\n'):
            file_block += '\n'
        output_parts.append(file_block)
        processed_count += 1

    result = '\n'.join(output_parts)

    if include_summary:
        summary_lines = [
            _SEPARATOR_LINE,
            f"# SUMMARY: {processed_count} files concatenated",
            f"# Extensions: {', '.join(sorted(extensions))}",
            f"# Root: {root}",
        ]
        if skipped_files:
            summary_lines.append(f"# Skipped: {len(skipped_files)} files")
            for sf in skipped_files[:10]:
                summary_lines.append(f"#   - {sf}")
            if len(skipped_files) > 10:
                summary_lines.append(f"#   ... and {len(skipped_files) - 10} more")
        summary_lines.append(_SEPARATOR_LINE)
        summary = '\n'.join(summary_lines)
        result = summary + '\n\n' + result

    return result


def concatenate_specific_files(
    file_paths: List[Path],
    root: Optional[Path] = None,
    max_file_size_kb: int = DEFAULT_MAX_FILE_SIZE_KB,
    include_summary: bool = True,
) -> str:
    if not file_paths:
        return ""

    unique_paths = list({p.resolve(): p for p in file_paths}.values())

    if root is None:
        try:
            root = Path(os.path.commonpath([str(p) for p in unique_paths]))
        except ValueError:
            root = None
        else:
            if root.is_file():
                root = root.parent

    collected: list[tuple[Path, Path]] = []
    for file_path in unique_paths:
        try:
            relative_path = file_path.relative_to(root) if root else Path(file_path.name)
        except ValueError:
            relative_path = file_path.name
        collected.append((file_path, relative_path))

    extensions = {p.suffix.lower() for p in file_paths if p.suffix}
    return _render_output(collected, root, extensions, max_file_size_kb * 1024, include_summary)


def concatenate_files(
    folder_path: str,
    extensions: List[str],
    exclude_dirs: Optional[List[str]] = None,
    max_file_size_kb: int = DEFAULT_MAX_FILE_SIZE_KB,
    include_summary: bool = True,
) -> str:
    root = Path(folder_path).resolve()
    if not root.is_dir():
        raise ValueError(f"Folder does not exist: {folder_path}")

    normalized_extensions = {ext if ext.startswith('.') else f'.{ext}' for ext in extensions}
    excluded = _DEFAULT_EXCLUDE_DIRS | set(exclude_dirs or [])

    collected_files = _iter_source_files(root, normalized_extensions, excluded)
    collected = [
        (file_path, file_path.relative_to(root))
        for file_path in sorted(set(collected_files), key=lambda p: str(p.relative_to(root)).lower())
    ]

    return _render_output(collected, root, normalized_extensions, max_file_size_kb * 1024, include_summary)


class ConcatenatorSession:
    def __init__(
        self,
        on_complete: Optional[Callable[[str], None]] = None,
        on_status: Optional[Callable[[str], None]] = None,
    ):
        self.__on_complete = on_complete
        self.__on_status = on_status or print
        self.__lock = threading.Lock()

    def concat_paths(self, file_paths: List[Path]) -> str:
        with self.__lock:
            count = len(file_paths)
            self.__on_status(f"Concatenating {count} files...")
            try:
                result = concatenate_specific_files(file_paths=file_paths)
                if self.__on_complete:
                    self.__on_complete(result)
            except Exception as e:  # pylint: disable=broad-exception-caught
                self.__on_status(f"Concatenation error: {e}")
                return f"Concatenation error: {e}"
            done = result.count("# FILE:")
            skipped = count - done
            if not done:
                message = "None of the files could be read as text"
            else:
                message = f"Done: {done} of {count} files"
                message += f" ({skipped} skipped) / " if skipped else " / "
                message += f"{len(result)} chars copied to clipboard"
            self.__on_status(message)
            return message


def main():
    parser = argparse.ArgumentParser(
        description='Concatenate files from a folder with ASCII separators for LLM context.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  python file_concatenator.py ./src .py .js
  python file_concatenator.py ./project .py .ts --exclude dist build
  python file_concatenator.py ./code .py --max-size 1000 --output context.txt
  python file_concatenator.py --gui
''',
    )
    parser.add_argument('folder', nargs='?', help='Path to the folder to scan')
    parser.add_argument('extensions', nargs='*', help='File extensions to include (e.g., .py .js .ts)')
    parser.add_argument('--gui', '-g', action='store_true', help='Open GUI dialog')
    parser.add_argument('--exclude', '-e', nargs='*', default=[], help='Additional directories to exclude')
    parser.add_argument(
        '--max-size', '-m', type=int, default=DEFAULT_MAX_FILE_SIZE_KB,
        help=f'Maximum file size in KB (default: {DEFAULT_MAX_FILE_SIZE_KB})',
    )
    parser.add_argument('--output', '-o', help='Output file path (default: stdout)')
    parser.add_argument('--no-summary', action='store_true', help='Omit the summary header')
    parser.add_argument('--clipboard', '-c', action='store_true', help='Copy result to clipboard')

    args = parser.parse_args()

    if args.gui:
        # keep the gui import lazy and the module-level import graph acyclic
        dialog = importlib.import_module("src.infrastructure.ui.file_concatenator_dialog")
        dialog.show_concatenator_dialog()
        return

    if not args.folder:
        parser.error("folder is required (or use --gui)")
    if not args.extensions:
        parser.error("at least one extension is required (or use --gui)")

    try:
        result = concatenate_files(
            folder_path=args.folder,
            extensions=args.extensions,
            exclude_dirs=args.exclude,
            max_file_size_kb=args.max_size,
            include_summary=not args.no_summary,
        )
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    if args.output:
        Path(args.output).write_text(result, encoding='utf-8')
        print(f"Output written to: {args.output}")
    else:
        print(result)

    if args.clipboard:
        try:
            import pyperclip  # pylint: disable=import-outside-toplevel
            pyperclip.copy(result)
            print("(Copied to clipboard)", file=sys.stderr)
        except ImportError:
            print("Warning: pyperclip not installed, clipboard copy skipped", file=sys.stderr)


if __name__ == '__main__':
    _ROOT = Path(__file__).parents[3]
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    main()
