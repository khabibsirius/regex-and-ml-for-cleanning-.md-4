import logging
from pathlib import Path


def setup_logger(log_path: Path) -> logging.Logger:
	log_path.parent.mkdir(parents=True, exist_ok=True)

	logger = logging.getLogger("pipeline")
	logger.setLevel(logging.INFO)
	logger.handlers.clear()

	formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")

	file_handler = logging.FileHandler(log_path, encoding="utf-8")
	file_handler.setFormatter(formatter)
	logger.addHandler(file_handler)

	stream_handler = logging.StreamHandler()
	stream_handler.setFormatter(formatter)
	logger.addHandler(stream_handler)

	return logger


def log_pipeline_start(logger: logging.Logger, input_dir: Path) -> None:
	logger.info("Pipeline started: input_dir=%s", input_dir)


def log_file_start(logger: logging.Logger, file_path: Path) -> None:
	logger.info("Processing file: %s", file_path)


def log_file_result(logger: logging.Logger, file_path: Path, result: dict) -> None:
	logger.info("Result for %s: %s", file_path, result)


def log_change_overview(logger: logging.Logger, file_path: Path, metrics: dict) -> None:
	original_chars = metrics.get("original_chars", 0)
	cleaned_chars = metrics.get("cleaned_chars", 0)
	original_lines = metrics.get("original_lines", 0)
	cleaned_lines = metrics.get("cleaned_lines", 0)
	removed_chars = max(0, original_chars - cleaned_chars)
	removed_lines = max(0, original_lines - cleaned_lines)
	changed = removed_chars > 0 or removed_lines > 0

	logger.info(
		"Change overview for %s | changed=%s | removed_chars=%d | removed_lines=%d | removed_ratio=%.4f",
		file_path,
		changed,
		removed_chars,
		removed_lines,
		metrics.get("removed_ratio", 0.0),
	)


def log_review_files(logger: logging.Logger, review_files: list[str]) -> None:
	if not review_files:
		logger.info("Review files: none")
		return

	logger.info("Review files (%d): %s", len(review_files), ", ".join(review_files))


def log_pipeline_summary(logger: logging.Logger, summary: dict) -> None:
	logger.info("Pipeline summary: %s", summary)


def log_error(logger: logging.Logger, file_path: Path, error: Exception) -> None:
	logger.exception("Failed to process %s: %s", file_path, error)
