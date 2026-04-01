def count_chars(text: str) -> int:
	return len(text)


def count_lines(text: str) -> int:
	if not text:
		return 0
	return len(text.splitlines())


def calculate_removed_ratio(original_text: str, cleaned_text: str) -> float:
	original_len = len(original_text)
	if original_len == 0:
		return 0.0
	return max(0.0, min(1.0, (original_len - len(cleaned_text)) / original_len))


def build_metrics(original_text: str, cleaned_text: str) -> dict:
	return {
		"original_chars": count_chars(original_text),
		"cleaned_chars": count_chars(cleaned_text),
		"original_lines": count_lines(original_text),
		"cleaned_lines": count_lines(cleaned_text),
		"removed_ratio": calculate_removed_ratio(original_text, cleaned_text),
	}


def merge_metrics_with_validation(metrics: dict, validation_result: dict) -> dict:
	merged = dict(metrics)
	merged.update(
		{
			"validation_status": validation_result.get("status"),
			"validation_flags": validation_result.get("flags", []),
		}
	)
	return merged
