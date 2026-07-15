from __future__ import annotations

from typing import Any

AUTO_SELECT_THRESHOLD = 0.7


def _format_result(item: Any) -> str:
    team = getattr(item, "team", None) or "No team"
    pos = getattr(item, "position", None) or "?"
    return f"{getattr(item, 'name', '?')} ({team}, {pos})"


def select_from_api(results: list[Any]) -> Any | None:
    if not results:
        return None
    selected = results[0]
    if len(results) == 1 or selected.confidence >= AUTO_SELECT_THRESHOLD:
        if selected.confidence >= 0.6:
            label = _format_result(selected)
            print(f"  -> {label} — confidence: {selected.confidence:.0%}")
            if len(results) > 1 and results[1].confidence >= 0.5:
                others = ", ".join(r.name for r in results[1:4])
                print(f"     (also matched: {others})")
    else:
        print("\nMultiple players found. Please select:")
        for i, r in enumerate(results[:10]):
            print(f"  [{i}] {_format_result(r)}")
        print("  [q] Cancel")
        choice = input("\nEnter number: ").strip().lower()
        if choice == "q":
            return None
        try:
            idx = int(choice)
            if idx < 0 or idx >= min(len(results), 10):
                print("Invalid selection")
                return None
            return results[idx]
        except (ValueError, IndexError):
            print("Invalid selection")
            return None

    return selected


def select_from_resolved(results: list[Any]) -> Any | None:
    if not results:
        return None
    selected = results[0]
    if len(results) == 1 or selected.confidence >= AUTO_SELECT_THRESHOLD:
        if selected.confidence >= 0.6:
            label = _format_result(selected)
            print(f"  -> {label} — confidence: {selected.confidence:.0%}")
    else:
        print("\nMultiple players found. Please select:")
        for i, r in enumerate(results[:10]):
            print(f"  [{i}] {_format_result(r)}")
        print("  [q] Cancel")

        choice = input("\nEnter number: ").strip().lower()
        if choice == "q":
            return None
        try:
            idx = int(choice)
            if idx < 0 or idx >= min(len(results), 10):
                print("Invalid selection")
                return None
            return results[idx]
        except (ValueError, IndexError):
            print("Invalid selection")
            return None

    return selected
