from pathlib import Path
import html
import re
from typing import Optional

import config
from utils.file_io import build_output_path, get_md_files, read_text_file, write_text_file
from utils.logger import (
    log_change_overview,
    log_error,
    log_file_result,
    log_file_start,
    log_pipeline_start,
    log_pipeline_summary,
    log_review_files,
    setup_logger,
)
from utils.metrics import build_metrics, merge_metrics_with_validation
from utils.change_log import write_detailed_change_log
from validator.final_validator import validate_final_output
from validator.validator import validate_cleaning


# ─── Constants & compiled patterns ──────────────────────────────────────────

SENTENCE_ENDINGS = (".", "!", "?", ":", '"', "'")
IMAGE_LINE_PATTERN = re.compile(r"^\s*!\[[^\]]*\]\([^\)]*\)?\s*$")
HTML_TAG_PATTERN = re.compile(r"<[^>]+>")
SUP_TAG_PATTERN = re.compile(r"<\s*sup\b[^>]*>(.*?)<\s*/\s*sup\s*>", flags=re.IGNORECASE)
MULTISPACE_PATTERN = re.compile(r"\s+")
HTML_ATTR_FRAGMENT_PATTERN = re.compile(r'^[A-Za-z_:\-]+\s*=\s*\"[^\"]*\">\s*', flags=re.IGNORECASE)
ORPHAN_CLOSING_TAG_PATTERN = re.compile(r"\b/[A-Za-z][A-Za-z0-9]{1,}>", flags=re.IGNORECASE)

DEFAULT_BASIC_PATTERNS = [
    r"<sup>\s*\d+\s*</sup>\s*<br\s*/?>",
    r"<sup\b[^>]*>\s*\d+\s*</sup>",
    r"<br\s*/?>",
    r"^\s*(?:https?://|www\.)\S+\s*$",
]

DEFAULT_ARTIFACT_PATTERNS = [
    r"_page_\d+_[^\s]+",
    r"\b(?:picture|figure)_\d+\b",
    r"�+",
]


# ─── Cleaning helper functions ──────────────────────────────────────────────

def is_heading(line: str) -> bool:
    return line.startswith("#")


def is_caret_footnote(line: str) -> bool:
    """Check if a line is a markdown caret footnote like '^ Footnote text'."""
    return bool(re.match(r'^\s*\^\s+\S', line))


def split_into_blocks(text: str) -> list[str]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    blocks = []
    current = []

    for line in lines:
        if line.strip():
            current.append(line.rstrip())
        elif current:
            blocks.append("\n".join(current).strip("\n"))
            current = []

    if current:
        blocks.append("\n".join(current).strip("\n"))

    return blocks


def classify_block(block: str) -> str:
    lines = [line.strip() for line in block.splitlines() if line.strip()]
    if not lines:
        return "prose"

    if len(lines) == 1 and lines[0].startswith("#"):
        return "heading"

    if len(lines) <= 3 and any(re.match(r"^[A-Za-z_\- ]+\s*:\s*\S+", line) for line in lines):
        return "metadata"

    short_lines = sum(1 for line in lines if len(line) <= 50)
    poetry_ratio = short_lines / len(lines)
    if len(lines) >= 3 and poetry_ratio >= 0.8:
        return "poetry"

    return "prose"


def merge_blocks(blocks: list[str]) -> str:
    return "\n\n".join(block.strip("\n") for block in blocks if block.strip())


def decode_entities(text: str, rounds: int = 2) -> str:
    decoded = text
    for _ in range(rounds):
        next_value = html.unescape(decoded)
        if next_value == decoded:
            break
        decoded = next_value
    return decoded


def strip_html_tags_keep_text(text: str) -> str:
    # Keep the inside content of sup tags before generic tag removal.
    normalized = SUP_TAG_PATTERN.sub(r" \1 ", text)
    normalized = HTML_TAG_PATTERN.sub(" ", normalized)
    normalized = MULTISPACE_PATTERN.sub(" ", normalized)
    return normalized.strip()


def collapse_repeated_ascii_chunks(line: str) -> str:
    words = line.split()
    if len(words) < 20:
        return line

    joined_lower = " ".join(words).lower()
    if not re.search(r"[a-z]", joined_lower):
        return line

    best_start = None
    best_chunk_size = 0
    best_repetitions = 0

    for chunk_size in range(1, 5):
        limit = len(words) - chunk_size
        for start in range(0, limit + 1):
            chunk = words[start : start + chunk_size]
            pos = start + chunk_size
            repetitions = 1

            while pos + chunk_size <= len(words) and words[pos : pos + chunk_size] == chunk:
                repetitions += 1
                pos += chunk_size

            if repetitions > best_repetitions:
                best_start = start
                best_chunk_size = chunk_size
                best_repetitions = repetitions

    if best_start is None or best_repetitions < 8:
        return line

    prefix = words[:best_start]
    chunk = words[best_start : best_start + best_chunk_size]
    suffix = words[best_start + best_chunk_size * best_repetitions :]
    collapsed = prefix + chunk + suffix
    return " ".join(collapsed)


def normalize_ocr_line(raw_line: str) -> str:
    line = decode_entities(raw_line.strip())
    if not line:
        return ""

    # Drop split opening-tag fragments like '<BODY BGcolor="#ff00ff"'.
    if line.startswith("<") and ">" not in line:
        tagish = line[1:].strip()
        if tagish and re.match(r"^/?[A-Za-z]", tagish):
            return ""

    # Remove split attribute fragments like 'TEXT="#0000ff">'.
    line = HTML_ATTR_FRAGMENT_PATTERN.sub("", line)

    if IMAGE_LINE_PATTERN.match(line):
        return ""

    line = strip_html_tags_keep_text(line)
    line = ORPHAN_CLOSING_TAG_PATTERN.sub(" ", line)
    line = collapse_repeated_ascii_chunks(line)
    line = MULTISPACE_PATTERN.sub(" ", line).strip()

    # Drop single Latin-character debris lines like "w".
    if re.fullmatch(r"[A-Za-z]", line):
        return ""

    return line


# ─── Main cleaning function ────────────────────────────────────────────────

def clean_markdown_text(
    text: str,
    basic_patterns: Optional[list[str]] = None,
    artifact_patterns: Optional[list[str]] = None
) -> str:
    if basic_patterns is None:
        basic_patterns = DEFAULT_BASIC_PATTERNS
    if artifact_patterns is None:
        artifact_patterns = DEFAULT_ARTIFACT_PATTERNS

    # Step 1: Apply regex-based cleaning (sup tags, br tags, URLs)
    for pattern in basic_patterns:
        text = re.sub(pattern, " ", text, flags=re.IGNORECASE)
    for pattern in artifact_patterns:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE)

    # Clean up broken inline image artifacts left behind by filename stripping
    text = re.sub(r"!\[\s*\]\(\s*\)?", "", text)

    # Step 2: Process line-by-line — preserve structure, only clean content
    lines = text.splitlines()
    result = []
    i = 0

    while i < len(lines):
        raw_line = lines[i]

        # Preserve blank lines (paragraph separators)
        if not raw_line.strip():
            result.append("")
            i += 1
            continue

        line = normalize_ocr_line(raw_line)

        # If normalize_ocr_line emptied the line (image, tag fragment), skip it
        if not line:
            i += 1
            continue

        # Drop only image-only lines, "Page N" markers, and caret footnotes
        if IMAGE_LINE_PATTERN.match(line):
            i += 1
            continue
        if re.match(r"^\s*Page\s+\d+\s*$", line, re.IGNORECASE):
            i += 1
            continue
        if is_caret_footnote(line):
            i += 1
            continue

        # Keep joining lines as long as we find continuations (either hyphen or broken sentences)
        while True:
            # Fix hyphen word breaks
            if line.endswith("-") and not line.endswith("--"):
                j = i + 1
                while j < len(lines) and not lines[j].strip():
                    j += 1
                if j < len(lines) and lines[j].strip():
                    next_line = normalize_ocr_line(lines[j])
                    if next_line and next_line[0].islower():
                        line = line[:-1] + next_line
                        i = j
                        continue
            
            # Fix OCR broken sentences (line doesn't end with punctuation, next line starts lowercase)
            if not line.endswith(SENTENCE_ENDINGS) and not is_caret_footnote(line):
                j = i + 1
                while j < len(lines) and not lines[j].strip():
                    j += 1
                if j < len(lines) and lines[j].strip():
                    next_line = normalize_ocr_line(lines[j])
                    if next_line and next_line[0].islower():
                        line = line + " " + next_line
                        i = j
                        continue
            break

        result.append(line)
        i += 1

    # Clean up: collapse runs of 3+ blank lines to 2
    final = []
    blank_count = 0
    for line in result:
        if line == "":
            blank_count += 1
            if blank_count <= 2:
                final.append(line)
        else:
            blank_count = 0
            final.append(line)

    output = "\n".join(final).strip()
    return output + "\n" if output else ""


# ─── Pipeline functions ─────────────────────────────────────────────────────

def main() -> None:
    input_dir = config.get_input_dir()
    output_dir = config.get_output_dir()
    run_pipeline(input_dir, output_dir)


def run_pipeline(input_dir: Path, output_dir: Path) -> list[dict]:
    logger = setup_logger(config.get_log_dir() / "pipeline.log")
    log_pipeline_start(logger, input_dir)

    files = get_md_files(input_dir, config.get_supported_extensions())
    results = []

    for file_path in files:
        log_file_start(logger, file_path)
        try:
            result = process_file(file_path, output_dir, input_dir, config.get_change_log_dir())
            results.append(result)
            log_change_overview(logger, file_path, result["metrics"])
            log_file_result(logger, file_path, result)
        except Exception as error:
            log_error(logger, file_path, error)
            results.append(
                {
                    "file": str(file_path),
                    "status": "error",
                    "error": str(error),
                }
            )

    print_pipeline_summary(results)
    log_pipeline_summary(
        logger,
        {
            "total": len(results),
            "cleaned": sum(1 for r in results if r.get("status") == "cleaned"),
        },
    )

    review_files = [r["file"] for r in results if r.get("status") == "review"]
    log_review_files(logger, review_files)

    return results


def process_file(file_path: Path, output_dir: Path, input_dir: Path, change_log_dir: Path) -> dict:
    original_text = read_text_file(file_path)
    cleaned_text = clean_markdown(original_text)

    validation = validate_file(original_text, cleaned_text)
    final_validation = validate_final_output(original_text, cleaned_text)

    output_path = save_cleaned_file(file_path, cleaned_text, output_dir)
    metrics = build_metrics(original_text, cleaned_text)
    report = merge_metrics_with_validation(metrics, validation)

    result_status = "cleaned"
    if validation.get("status") != "cleaned" or final_validation.get("status") != "safe":
        result_status = "review"

    write_detailed_change_log(
        input_dir=input_dir,
        file_path=file_path,
        output_path=output_path,
        change_log_dir=change_log_dir,
        original_text=original_text,
        cleaned_text=cleaned_text,
        status=result_status,
    )

    return {
        "file": str(file_path),
        "output": str(output_path),
        "status": result_status,
        "validation": validation,
        "final_validation": final_validation,
        "metrics": report,
    }


def clean_markdown(text: str) -> str:
    return clean_markdown_text(
        text,
        basic_patterns=config.get_basic_patterns(),
        artifact_patterns=config.get_artifact_patterns(),
    )


def validate_file(original_text: str, cleaned_text: str) -> dict:
    result = validate_cleaning(original_text, cleaned_text)
    thresholds = config.get_validation_thresholds()

    if len(cleaned_text.strip()) < thresholds["min_chars"]:
        result["status"] = "review"
        if "too_short_after_cleaning" not in result["flags"]:
            result["flags"].append("too_short_after_cleaning")

    if result["removed_ratio"] > thresholds["max_removed_ratio"]:
        result["status"] = "review"
        if "too_much_content_removed" not in result["flags"]:
            result["flags"].append("too_much_content_removed")

    return result


def save_cleaned_file(file_path: Path, cleaned_text: str, output_dir: Path) -> Path:
    output_path = build_output_path(config.get_input_dir(), file_path, output_dir)
    write_text_file(output_path, cleaned_text)
    return output_path


def print_pipeline_summary(results: list[dict]) -> None:
    total = len(results)
    cleaned = sum(1 for item in results if item.get("status") == "cleaned")
    review = sum(1 for item in results if item.get("status") == "review")
    errors = sum(1 for item in results if item.get("status") == "error")

    print("Pipeline summary")
    print(f"Total files: {total}")
    print(f"Cleaned: {cleaned}")
    print(f"Review: {review}")
    print(f"Errors: {errors}")


if __name__ == "__main__":
    main()
