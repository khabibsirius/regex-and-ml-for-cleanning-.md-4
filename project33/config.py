from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


def get_input_dir() -> Path:
	return BASE_DIR / "inputs"


def get_output_dir() -> Path:
	return BASE_DIR / "outputs"


def get_review_dir() -> Path:
	return BASE_DIR / "review"


def get_log_dir() -> Path:
	return BASE_DIR / "logs"


def get_change_log_dir() -> Path:
	return get_log_dir() / "changes"

def get_supported_extensions() -> tuple[str, ...]:
	return (".md",)

def get_basic_patterns() -> list[str]:
	return [
		r"<sup>\s*\d+\s*</sup>\s*<br\s*/?>",
		r"<sup\b[^>]*>\s*\d+\s*</sup>",
		r"<br\s*/?>",
		r"^\s*(?:https?://|www\.)\S+\s*$",
	]

def get_artifact_patterns() -> list[str]:
	return [
		r"_page_\d+_[^\s]+",
		r"\b(?:picture|figure)_\d+\b",
		r"�+",
	]

def get_suspicious_patterns() -> list[str]:
	return [
		r"_page_\d+_",
		r"!\[[^\]]*\]\([^\)]*\)",
		r"</?[A-Za-z][A-Za-z0-9]{1,}(?:\s+[^<>]*?)?>",
		r"\[[^\]]*\]\([^\)]*\.(?:jpg|jpeg|png|gif|webp|svg|html|htm)(?:\?[^\)]*)?\)",
		r"https?://\S+",
	]

def get_validation_thresholds() -> dict:
	return {
		"min_chars": 80,
		"max_removed_ratio": 0.8,
	}
