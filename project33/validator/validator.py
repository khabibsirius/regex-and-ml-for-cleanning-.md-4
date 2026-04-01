import re


def validate_cleaning(original_text: str, cleaned_text: str) -> dict:
	config = {
		"min_chars": 80,
		"max_removed_ratio": 0.8,
		"suspicious_patterns": [
			r"_page_\d+_",
			r"<sup\b[^>]*>.*?</sup>",
			r"<br\s*/?>",
			r"!\[\s*\]\(\s*\)",
			r"\[([^\]]*)\]\([^\)]*\.(?:jpg|jpeg|png|gif|webp|svg|html|htm)(?:\?[^\)]*)?[^\)]*\)",
			r"^\s*https?://\S+\s*$",
		],
	}

	flags = collect_validation_flags(original_text, cleaned_text, config)
	status = assign_validation_status(original_text, cleaned_text, config)

	return {
		"status": status,
		"removed_ratio": calculate_removed_ratio(original_text, cleaned_text),
		"is_empty": is_text_empty(cleaned_text),
		"is_too_short": is_text_too_short(cleaned_text, config["min_chars"]),
		"leftover_artifacts": detect_leftover_artifacts(cleaned_text, config["suspicious_patterns"]),
		"flags": flags,
	}


def calculate_removed_ratio(original_text: str, cleaned_text: str) -> float:
	original_len = len(original_text)
	if original_len == 0:
		return 0.0
	return max(0.0, min(1.0, (original_len - len(cleaned_text)) / original_len))


def is_text_empty(text: str) -> bool:
	return not text.strip()


def is_text_too_short(text: str, min_chars: int) -> bool:
	return len(text.strip()) < min_chars


def count_suspicious_patterns(text: str, patterns: list[str]) -> int:
	total = 0
	for pattern in patterns:
		total += len(re.findall(pattern, text, flags=re.IGNORECASE))
	return total


def detect_leftover_artifacts(text: str, patterns: list[str]) -> bool:
	return count_suspicious_patterns(text, patterns) > 0


def assign_validation_status(original_text: str, cleaned_text: str, config: dict) -> str:
	removed_ratio = calculate_removed_ratio(original_text, cleaned_text)
	too_short = is_text_too_short(cleaned_text, config.get("min_chars", 80))
	empty = is_text_empty(cleaned_text)
	has_leftovers = detect_leftover_artifacts(cleaned_text, config.get("suspicious_patterns", []))

	if empty or too_short:
		return "review"
	if removed_ratio > config.get("max_removed_ratio", 0.8):
		return "review"
	if has_leftovers:
		return "review"
	return "cleaned"


def collect_validation_flags(original_text: str, cleaned_text: str, config: dict) -> list[str]:
	flags = []
	removed_ratio = calculate_removed_ratio(original_text, cleaned_text)

	if is_text_empty(cleaned_text):
		flags.append("empty_after_cleaning")
	if is_text_too_short(cleaned_text, config.get("min_chars", 80)):
		flags.append("too_short_after_cleaning")
	if removed_ratio > config.get("max_removed_ratio", 0.8):
		flags.append("too_much_content_removed")
	if detect_leftover_artifacts(cleaned_text, config.get("suspicious_patterns", [])):
		flags.append("leftover_artifacts_detected")

	return flags
