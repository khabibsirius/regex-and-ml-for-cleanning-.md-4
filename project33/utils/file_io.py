from pathlib import Path


def get_md_files(folder_path: Path, supported_extensions: tuple[str, ...] = (".md",)) -> list[Path]:
    if not folder_path.exists() or not folder_path.is_dir():
        return []

    files = []
    for path in folder_path.rglob("*"):
        if path.is_file() and path.suffix.lower() in supported_extensions:
            files.append(path)
    return sorted(files)


def read_text_file(file_path: Path) -> str:
    return file_path.read_text(encoding="utf-8")


def write_text_file(file_path: Path, content: str) -> None:
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(content, encoding="utf-8")


def ensure_folder(folder_path: Path) -> None:
    folder_path.mkdir(parents=True, exist_ok=True)


def build_output_path(input_folder: Path, file_path: Path, output_folder: Path) -> Path:
    relative_path = file_path.relative_to(input_folder)
    output_path = (output_folder / relative_path).with_suffix(".md")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    return output_path
