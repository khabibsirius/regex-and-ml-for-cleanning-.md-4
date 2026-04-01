import difflib
from datetime import datetime
from pathlib import Path


def build_change_log_path(input_dir: Path, file_path: Path, change_log_dir: Path) -> Path:
    relative_path = file_path.relative_to(input_dir)
    log_path = (change_log_dir / relative_path).with_suffix(".changes.log")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    return log_path


def write_detailed_change_log(
    input_dir: Path,
    file_path: Path,
    output_path: Path,
    change_log_dir: Path,
    original_text: str,
    cleaned_text: str,
    status: str,
) -> Path:
    change_log_path = build_change_log_path(input_dir, file_path, change_log_dir)
    report = _build_change_report(file_path, output_path, original_text, cleaned_text, status)
    change_log_path.write_text(report, encoding="utf-8")
    return change_log_path


def _build_change_report(
    file_path: Path,
    output_path: Path,
    original_text: str,
    cleaned_text: str,
    status: str,
) -> str:
    original_lines = original_text.splitlines()
    cleaned_lines = cleaned_text.splitlines()

    matcher = difflib.SequenceMatcher(a=original_lines, b=cleaned_lines)

    deleted_entries: list[str] = []
    changed_entries: list[str] = []
    inserted_entries: list[str] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue

        if tag == "delete":
            for index in range(i1, i2):
                deleted_entries.append(f"- L{index + 1}: {original_lines[index]}")
            continue

        if tag == "insert":
            for index in range(j1, j2):
                inserted_entries.append(f"+ L{index + 1}: {cleaned_lines[index]}")
            continue

        if tag == "replace":
            old_chunk = original_lines[i1:i2]
            new_chunk = cleaned_lines[j1:j2]
            max_len = max(len(old_chunk), len(new_chunk))

            for offset in range(max_len):
                old_line_num = i1 + offset + 1
                new_line_num = j1 + offset + 1
                old_value = old_chunk[offset] if offset < len(old_chunk) else ""
                new_value = new_chunk[offset] if offset < len(new_chunk) else ""

                changed_entries.append(
                    f"~ OLD L{old_line_num}: {old_value}\n"
                    f"  NEW L{new_line_num}: {new_value}"
                )

    deleted_count = len(deleted_entries)
    changed_count = len(changed_entries)
    inserted_count = len(inserted_entries)

    lines: list[str] = [
        "DETAILED CHANGE LOG",
        f"generated_at: {datetime.now().isoformat(timespec='seconds')}",
        f"source_file: {file_path}",
        f"output_file: {output_path}",
        f"status: {status}",
        f"confirmation: PENDING_REVIEW",
        "",
        "SUMMARY",
        f"deleted_rows: {deleted_count}",
        f"changed_rows: {changed_count}",
        f"inserted_rows: {inserted_count}",
        "",
        "DELETED ROWS",
    ]

    if deleted_entries:
        lines.extend(deleted_entries)
    else:
        lines.append("- none")

    lines.extend(["", "CHANGED ROWS"])
    if changed_entries:
        lines.extend(changed_entries)
    else:
        lines.append("- none")

    lines.extend(["", "INSERTED ROWS"])
    if inserted_entries:
        lines.extend(inserted_entries)
    else:
        lines.append("- none")

    lines.extend(["", "REVIEW CHECKLIST", "[ ] I have reviewed this file-level change log."])

    return "\n".join(lines) + "\n"
