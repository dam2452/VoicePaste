import argparse
import os
from pathlib import Path
import sys
import threading
from typing import (
    Callable,
    Dict,
    List,
    Optional,
    Set,
)

DEFAULT_EXCLUDE_DIRS = {'.git', '__pycache__', 'node_modules', '.venv', 'venv', '.idea', '.vs'}
SEPARATOR_LINE = '#' * 80
DEFAULT_MAX_FILE_SIZE_KB = 500


def is_excluded(path: Path, exclude_dirs: set[str]) -> bool:
    return any(part in exclude_dirs for part in path.parts)


def _iter_source_files(root: Path, extensions: Set[str], exclude_dirs: Set[str]) -> List[Path]:
    matched: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [d for d in dirnames if d not in exclude_dirs]
        for filename in filenames:
            if os.path.splitext(filename)[1].lower() in extensions:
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


def concatenate_specific_files(  # pylint: disable=too-many-locals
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

    max_size_bytes = max_file_size_kb * 1024
    collected_files = unique_paths

    output_parts: list[str] = []
    skipped_files: list[str] = []
    processed_count = 0

    for file_path in collected_files:
        try:
            relative_path = file_path.relative_to(root) if root else Path(file_path.name)
        except ValueError:
            relative_path = file_path.name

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

        file_block = f"{SEPARATOR_LINE}\n# FILE: {relative_path}\n{SEPARATOR_LINE}\n{content}"
        if not content.endswith('\n'):
            file_block += '\n'
        output_parts.append(file_block)
        processed_count += 1

    result = '\n'.join(output_parts)

    if include_summary:
        extensions = {p.suffix.lower() for p in file_paths if p.suffix}
        summary_lines = [
            SEPARATOR_LINE,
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
        summary_lines.append(SEPARATOR_LINE)
        summary = '\n'.join(summary_lines)
        result = summary + '\n\n' + result

    return result


def concatenate_files(  # pylint: disable=too-many-locals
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
    excluded = DEFAULT_EXCLUDE_DIRS | set(exclude_dirs or [])
    max_size_bytes = max_file_size_kb * 1024

    collected_files = _iter_source_files(root, normalized_extensions, excluded)
    collected_files = sorted(set(collected_files), key=lambda p: str(p.relative_to(root)).lower())

    output_parts: list[str] = []
    skipped_files: list[str] = []
    processed_count = 0

    for file_path in collected_files:
        relative_path = file_path.relative_to(root)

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

        file_block = f"{SEPARATOR_LINE}\n# FILE: {relative_path}\n{SEPARATOR_LINE}\n{content}"
        if not content.endswith('\n'):
            file_block += '\n'
        output_parts.append(file_block)
        processed_count += 1

    result = '\n'.join(output_parts)

    if include_summary:
        summary_lines = [
            SEPARATOR_LINE,
            f"# SUMMARY: {processed_count} files concatenated",
            f"# Extensions: {', '.join(sorted(normalized_extensions))}",
            f"# Root: {root}",
        ]
        if skipped_files:
            summary_lines.append(f"# Skipped: {len(skipped_files)} files")
            for sf in skipped_files[:10]:
                summary_lines.append(f"#   - {sf}")
            if len(skipped_files) > 10:
                summary_lines.append(f"#   ... and {len(skipped_files) - 10} more")
        summary_lines.append(SEPARATOR_LINE)
        summary = '\n'.join(summary_lines)
        result = summary + '\n\n' + result

    return result


class ConcatenatorSession:
    def __init__(
        self,
        on_complete: Optional[Callable[[str], None]] = None,
        on_status: Optional[Callable[[str], None]] = None,
    ):
        self.on_complete = on_complete
        self.on_status = on_status or print
        self._lock = threading.Lock()

    def concat_paths(self, file_paths: List[Path]) -> str:
        with self._lock:
            count = len(file_paths)
            self.on_status(f"Concatenating {count} files...")
            try:
                result = concatenate_specific_files(file_paths=file_paths)
                if self.on_complete:
                    self.on_complete(result)
            except Exception as e:  # pylint: disable=broad-exception-caught
                self.on_status(f"Concatenation error: {e}")
                return f"Concatenation error: {e}"
            done = result.count("# FILE:")
            skipped = count - done
            if not done:
                message = "None of the files could be read as text"
            else:
                message = f"Done: {done} of {count} files"
                message += f" ({skipped} skipped) / " if skipped else " / "
                message += f"{len(result)} chars copied to clipboard"
            self.on_status(message)
            return message


COMMON_EXTENSIONS = (".py", ".ts", ".js", ".tsx", ".vue", ".md", ".txt", ".json", ".html", ".css")


def show_concatenator_dialog(  # pylint: disable=too-many-locals,too-many-statements
    on_result: Optional[Callable[[str], None]] = None,
    initial_folder: Optional[str] = None,
) -> None:
    from tkinter import filedialog  # pylint: disable=import-outside-toplevel

    import customtkinter as ctk  # pylint: disable=import-outside-toplevel

    from src.infrastructure.ui.dialog_utils import (  # pylint: disable=import-outside-toplevel
        ACCENT,
        BG,
        DIM,
        ERROR,
        FG,
        SURFACE,
        setup_window,
    )

    win = ctk.CTk()
    setup_window(win, "AIToys - Concatenate Folder", 640, 600)

    content = ctk.CTkFrame(win, fg_color=BG)
    content.pack(fill="both", expand=True, padx=24, pady=20)

    text = ctk.CTkFont(size=13)
    text_bold = ctk.CTkFont(size=13, weight="bold")
    label = ctk.CTkFont(size=12)

    ctk.CTkLabel(
        content, text="Concatenate folder", font=ctk.CTkFont(size=20, weight="bold"), text_color=FG,
    ).pack(anchor="w")
    ctk.CTkLabel(
        content, text="Joins the matching files into one text block you can paste into an AI chat.",
        font=label, text_color=DIM,
    ).pack(anchor="w", pady=(2, 14))

    ctk.CTkLabel(content, text="Folder", font=label, text_color=DIM, anchor="w").pack(fill="x")
    folder_row = ctk.CTkFrame(content, fg_color=BG)
    folder_row.pack(fill="x", pady=(2, 12))
    folder_entry = ctk.CTkEntry(
        folder_row, fg_color=SURFACE, border_color=SURFACE, text_color=FG,
        placeholder_text="Path to folder", font=text, height=36,
    )
    folder_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
    if initial_folder:
        folder_entry.insert(0, initial_folder)

    def browse_folder() -> None:
        path = filedialog.askdirectory(title="Choose folder", initialdir=folder_entry.get() or None)
        if path:
            folder_entry.delete(0, "end")
            folder_entry.insert(0, path)

    ctk.CTkButton(
        folder_row, text="Browse...", command=browse_folder, width=90, height=36,
        fg_color=SURFACE, text_color=FG, hover_color="#3a3a5c", font=text,
    ).pack(side="left")

    ctk.CTkLabel(content, text="File types", font=label, text_color=DIM, anchor="w").pack(fill="x")
    selected: Set[str] = {".py"}
    chips: Dict[str, ctk.CTkButton] = {}

    ext_entry = ctk.CTkEntry(
        content, fg_color=SURFACE, border_color=SURFACE, text_color=FG,
        placeholder_text=".py .md ...", font=text, height=36,
    )
    ext_entry.insert(0, ".py")

    def sync_chips() -> None:
        for ext, chip in chips.items():
            on = ext in selected
            chip.configure(fg_color=ACCENT if on else SURFACE, text_color=BG if on else FG)

    def toggle(ext: str) -> None:
        selected.symmetric_difference_update({ext})
        ext_entry.delete(0, "end")
        ext_entry.insert(0, " ".join(e for e in COMMON_EXTENSIONS if e in selected))
        sync_chips()

    def read_entry() -> None:
        selected.clear()
        selected.update(e.lower() if e.startswith(".") else f".{e}" for e in ext_entry.get().split())
        sync_chips()

    ext_entry.bind("<KeyRelease>", lambda _e: read_entry())

    chips_frame = ctk.CTkFrame(content, fg_color=BG)
    chips_frame.pack(fill="x", pady=(6, 6))
    for index, ext in enumerate(COMMON_EXTENSIONS):
        chip = ctk.CTkButton(
            chips_frame, text=ext, command=lambda e=ext: toggle(e), width=72, height=30,
            hover_color="#a8c8ff", font=text_bold, corner_radius=8,
        )
        chip.grid(row=index // 5, column=index % 5, padx=(0, 8), pady=(0, 8) if index < 5 else 0, sticky="w")
        chips[ext] = chip
    for column in range(5):
        chips_frame.grid_columnconfigure(column, weight=1)
    sync_chips()
    ext_entry.pack(fill="x", pady=(2, 14))

    options = ctk.CTkFrame(content, fg_color=SURFACE, corner_radius=10)
    options.pack(fill="x", pady=(0, 14))
    pad = {"padx": 14}
    ctk.CTkLabel(
        options, text="Options", font=label, text_color=DIM, anchor="w",
    ).pack(fill="x", pady=(10, 6), **pad)

    exclude_entry = ctk.CTkEntry(
        options, fg_color=BG, border_color=BG, text_color=FG, font=text, height=32,
        placeholder_text=".git node_modules .venv",
    )
    exclude_entry.pack(fill="x", pady=(0, 8), **pad)
    size_row = ctk.CTkFrame(options, fg_color="transparent")
    size_row.pack(fill="x", padx=14, pady=(0, 12))
    ctk.CTkLabel(size_row, text="Skip files larger than (KB)", font=label, text_color=FG, anchor="w").pack(
        side="left",
    )
    size_entry = ctk.CTkEntry(size_row, fg_color=BG, border_color=BG, text_color=FG, font=text, height=32, width=110)
    size_entry.insert(0, str(DEFAULT_MAX_FILE_SIZE_KB))
    size_entry.pack(side="right")

    checks_row = ctk.CTkFrame(content, fg_color=BG)
    checks_row.pack(fill="x", pady=(0, 10))

    def sync_save() -> None:
        on = bool(save_cb.get())
        if on:
            output_row.pack(fill="x", pady=(0, 14), before=status_label)
        else:
            output_row.pack_forget()
        run_btn.configure(text="Save to file" if on else "Copy to clipboard")

    def browse_output() -> None:
        path = filedialog.asksaveasfilename(
            title="Save output as...", defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if path:
            output_entry.delete(0, "end")
            output_entry.insert(0, path)

    summary_cb = ctk.CTkCheckBox(
        checks_row, text="Add a summary header", text_color=FG, fg_color=ACCENT, hover_color=ACCENT, font=text,
    )
    summary_cb.select()
    summary_cb.pack(side="left", padx=(0, 24))

    output_row = ctk.CTkFrame(content, fg_color=BG)
    output_row.pack(fill="x", pady=(0, 14))
    output_entry = ctk.CTkEntry(
        output_row, fg_color=SURFACE, border_color=SURFACE, text_color=FG, font=text, height=36,
        placeholder_text="Where to save the file",
    )
    output_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
    browse_output_btn = ctk.CTkButton(
        output_row, text="Browse...", command=browse_output, width=90, height=36,
        fg_color=SURFACE, text_color=FG, hover_color="#3a3a5c", font=text,
    )
    browse_output_btn.pack(side="left")
    save_cb = ctk.CTkCheckBox(
        checks_row, text="Also save to a file", command=sync_save,
        text_color=FG, fg_color=ACCENT, hover_color=ACCENT, font=text,
    )
    save_cb.pack(side="left")

    status_label = ctk.CTkLabel(content, text="", font=label, text_color=DIM, anchor="w")
    status_label.pack(fill="x", pady=(0, 10))

    def fail(message: str) -> None:
        status_label.configure(text=message, text_color=ERROR)

    def on_run() -> None:
        folder = folder_entry.get().strip()
        if not folder:
            fail("Choose a folder first.")
            return
        extensions = ext_entry.get().split()
        if not extensions:
            fail("Choose at least one file type.")
            return
        try:
            max_size = int(size_entry.get())
        except ValueError:
            fail("Max file size must be a number.")
            return
        output_path = output_entry.get().strip() if save_cb.get() else ""
        if save_cb.get() and not output_path:
            fail("Choose where to save the file.")
            return

        status_label.configure(text="Concatenating...", text_color=DIM)
        run_btn.configure(state="disabled")
        win.update()

        try:
            result = concatenate_files(
                folder_path=folder, extensions=extensions,
                exclude_dirs=exclude_entry.get().split(), max_file_size_kb=max_size,
                include_summary=bool(summary_cb.get()),
            )
            file_count = result.count("# FILE:")
            if output_path:
                Path(output_path).write_text(result, encoding="utf-8")
            if on_result:
                on_result(result)
            if not output_path:
                win.destroy()
                return
            status_label.configure(
                text=f"Saved {file_count} files to {Path(output_path).name}", text_color=FG,
            )
        except Exception as exc:  # pylint: disable=broad-exception-caught
            fail(f"Error: {exc}")
        finally:
            run_btn.configure(state="normal")
            win.update()

    btn_row = ctk.CTkFrame(content, fg_color=BG)
    btn_row.pack(fill="x")
    ctk.CTkButton(
        btn_row, text="Cancel", command=win.destroy, width=100, height=40,
        fg_color=SURFACE, text_color=FG, hover_color="#3a3a5c", font=text,
    ).pack(side="right")
    run_btn = ctk.CTkButton(
        btn_row, text="Copy to clipboard", command=on_run, width=170, height=40,
        fg_color=ACCENT, text_color=BG, hover_color="#a8c8ff", font=text_bold,
    )
    run_btn.pack(side="right", padx=(0, 8))
    sync_save()

    win.bind("<Return>", lambda _e: on_run())
    win.bind("<Escape>", lambda _e: win.destroy())
    (ext_entry if initial_folder else folder_entry).focus()
    win.mainloop()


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
        show_concatenator_dialog()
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
    main()
