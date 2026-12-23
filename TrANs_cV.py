UPPER_TARGETS = set("ATFGUJNMLБИА")


def has_formatting_chars(text: str) -> bool:
    lowered = text.lower()
    return (
        any(char.upper() in UPPER_TARGETS for char in text)
        or "ss" in lowered
        or "h" in lowered
    )


def fix_format(text: str) -> str:
    result: list[str] = []
    previous = ""
    length = len(text)
    for index, char in enumerate(text):
        is_word_end = (index == length - 1) or not text[index + 1].isalnum()
        lowered = char.lower()
        if lowered == "s":
            result.append("S" if previous == "s" else "s")
        elif char == "h" and is_word_end:
            result.append("H")
        elif lowered == "d" and is_word_end:
            if len(result) >= 2 and result[-1].islower() and result[-2].islower():
                result.append("D")
            else:
                result.append(char)
        elif char.upper() in UPPER_TARGETS:
            result.append(char.upper())
        elif "a" <= lowered <= "z" or "а" <= lowered <= "я":
            result.append(lowered)
        else:
            result.append(char)
        if result:
            previous = result[-1]
    return "".join(result)
