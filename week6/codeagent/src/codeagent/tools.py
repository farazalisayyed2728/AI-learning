from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[2]
CPP_SUFFIXES = {".cpp", ".cc", ".cxx", ".h", ".hpp"}
CONTEXT_LINES = 2


def _project_file(file: str) -> tuple[Path | None, str | None]:
    if not isinstance(file, str) or not file.strip():
        return None, "Error: file must be a non-empty path."

    target = (PROJECT_DIR / file).resolve()
    try:
        target.relative_to(PROJECT_DIR.resolve())
    except ValueError:
        return None, f"Error: File is outside the project: {file}"

    if target.suffix.lower() not in CPP_SUFFIXES:
        return None, f"Error: File must be a C++ source or header: {file}"
    if not target.is_file():
        return None, f"Error: File does not exist: {file}"
    return target, None


def _query_terms(query: str) -> list[str]:
    return [
        term.lower()
        for term in query.replace("(", " ").replace(")", " ").split()
        if len(term) > 2
    ]


def search_files(query: str) -> str:
    print(f"[TOOL] search_files called - find source files related to {query!r}")
    if not isinstance(query, str):
        return "Error: query must be a string."

    terms = _query_terms(query)
    paths = [
        path
        for path in PROJECT_DIR.rglob("*")
        if path.is_file()
        and ".venv" not in path.parts
        and "__pycache__" not in path.parts
        and path.suffix.lower() in CPP_SUFFIXES
    ]
    paths.sort(key=lambda path: (path.suffix.lower() != ".cpp", str(path).lower()))

    matches: list[str] = []
    for path in paths:
        try:
            content = path.read_text(encoding="utf-8").lower()
        except (OSError, UnicodeError) as error:
            matches.append(
                f"Could not read {path.relative_to(PROJECT_DIR).as_posix()}: {error}"
            )
            continue

        if not terms or any(term in content for term in terms):
            matches.append(path.relative_to(PROJECT_DIR).as_posix())

    return "\n".join(matches) if matches else "No related C++ files found."


def search_lines(file: str, query: str) -> str:
    print(
        f"[TOOL] search_lines called - inspect {file!r} for {query!r}"
    )
    if not isinstance(query, str):
        return "Error: query must be a string."

    target, error = _project_file(file)
    if error:
        return error
    if target is None:
        return "Error: Could not resolve the requested file."

    try:
        lines = target.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as read_error:
        return f"Error reading {file}: {read_error}"

    terms = _query_terms(query)
    matching_indexes = [
        index
        for index, line in enumerate(lines)
        if not terms or any(term in line.lower() for term in terms)
    ]
    if not matching_indexes:
        return "No relevant lines found."

    context_ranges: list[tuple[int, int]] = []
    for index in matching_indexes:
        start = max(0, index - CONTEXT_LINES)
        end = min(len(lines) - 1, index + CONTEXT_LINES)
        if context_ranges and start <= context_ranges[-1][1] + 1:
            context_ranges[-1] = (
                context_ranges[-1][0],
                max(context_ranges[-1][1], end),
            )
        else:
            context_ranges.append((start, end))

    sections = []
    for start, end in context_ranges:
        sections.append(
            "\n".join(
                f"{index + 1}: {lines[index]}" for index in range(start, end + 1)
            )
        )
    return "\n...\n".join(sections)


def replace_code(file: str, old_code: str, new_code: str) -> str:
    print(f"[TOOL] replace_code called - replace exact code in {file!r}")
    if not isinstance(old_code, str) or not old_code:
        return "Error: old_code must be a non-empty string."
    if not isinstance(new_code, str):
        return "Error: new_code must be a string."

    target, error = _project_file(file)
    if error:
        return error
    if target is None:
        return "Error: Could not resolve the requested file."

    try:
        content = target.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as read_error:
        return f"Error reading {file}: {read_error}"

    occurrences = content.count(old_code)
    if occurrences == 0:
        return "Error: Exact old_code was not found. The file was not changed."
    if occurrences > 1:
        return (
            f"Error: Exact old_code matches {occurrences} locations. "
            "The file was not changed; provide a more specific code block."
        )

    updated_content = content.replace(old_code, new_code, 1)
    try:
        target.write_text(updated_content, encoding="utf-8")
    except OSError as write_error:
        return f"Error writing {file}: {write_error}"

    return f"Code successfully replaced in {file}."


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_files",
            "description": (
                "Search the project for relevant C++ source and header files. "
                "Return matching project-relative paths."
            ),
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_lines",
            "description": (
                "Search a C++ file for relevant code and return matching lines "
                "with line numbers and surrounding context."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "file": {"type": "string"},
                    "query": {"type": "string"},
                },
                "required": ["file", "query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "replace_code",
            "description": (
                "Replace one unique exact code block in a C++ file. "
                "If the old code is absent or ambiguous, do not change the file."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "file": {"type": "string"},
                    "old_code": {"type": "string"},
                    "new_code": {"type": "string"},
                },
                "required": ["file", "old_code", "new_code"],
            },
        },
    },
]
