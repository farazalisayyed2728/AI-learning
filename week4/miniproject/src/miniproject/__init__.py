def main() -> None:
    import sys
    from pathlib import Path

    project_root = str(Path(__file__).resolve().parents[2])
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

    from Res_man_sys import run_order

    print("Welcome to the Restaurant AI Ordering System")
    while True:
        text = input("You: ").strip()
        if text.lower() in {"exit", "quit"}:
            break
        result = run_order(text)
        print(f"Assistant: {result['messages'][-1].content}")
