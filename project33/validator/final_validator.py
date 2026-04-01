import re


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


def validate_final_output(original_text: str, candidate_text: str) -> dict:
	flags = collect_final_flags(original_text, candidate_text)
	status = assign_final_status(original_text, candidate_text)
	return {
		"status": status,
		"is_safe": is_final_text_safe(original_text, candidate_text),
		"content_loss": detect_content_loss(original_text, candidate_text),
		"structure_damage": detect_structure_damage(candidate_text),
		"flags": flags,
	}


def detect_content_loss(original_text: str, candidate_text: str) -> bool:
	if not original_text.strip():
		return False
	removed_ratio = (len(original_text) - len(candidate_text)) / max(len(original_text), 1)
	return removed_ratio > 0.85


def detect_structure_damage(candidate_text: str) -> bool:
	if not candidate_text.strip():
		return True

	lines = candidate_text.splitlines()
	if len(lines) == 1 and len(lines[0]) > 1000:
		return True

	broken_heading_count = 0
	valid_heading_pattern = re.compile(r"^#{1,6}\s+\S")
	for line in lines:
		stripped = line.strip()
		if stripped.startswith("#") and not valid_heading_pattern.match(stripped):
			broken_heading_count += 1
	return broken_heading_count >= 3


def is_final_text_safe(original_text: str, candidate_text: str) -> bool:
	if detect_content_loss(original_text, candidate_text):
		return False
	if detect_structure_damage(candidate_text):
		return False
	return True


def assign_final_status(original_text: str, candidate_text: str) -> str:
	return "safe" if is_final_text_safe(original_text, candidate_text) else "review"


def collect_final_flags(original_text: str, candidate_text: str) -> list[str]:
	flags = []
	if detect_content_loss(original_text, candidate_text):
		flags.append("possible_content_loss")
	if detect_structure_damage(candidate_text):
		flags.append("possible_structure_damage")
	if not candidate_text.strip():
		flags.append("empty_final_text")
	return flags


def detect_poetry_structure_loss(original_text: str, candidate_text: str) -> bool:
	original_blocks = split_into_blocks(original_text)
	candidate_blocks = split_into_blocks(candidate_text)

	original_poetry_indices = [
		index for index, block in enumerate(original_blocks) if classify_block(block) == "poetry"
	]
	if not original_poetry_indices:
		return False

	for index in original_poetry_indices:
		if index >= len(candidate_blocks):
			return True

		candidate_block = candidate_blocks[index]
		candidate_lines = non_empty_line_count(candidate_block)
		candidate_words = len(candidate_block.split())

		# Poetry should not collapse into a single long prose paragraph.
		if candidate_lines <= 1 and candidate_words >= 12:
			return True

	return False


def non_empty_line_count(block: str) -> int:
	return sum(1 for line in block.splitlines() if line.strip())
