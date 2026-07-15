from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

from rich.console import Console as RichConsole
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from rich.text import Text

_console = RichConsole()

_json_mode = False


def set_json_mode(enabled: bool) -> None:
    global _json_mode
    _json_mode = enabled


def print_json(data: Any) -> None:
    import json

    _console.print(json.dumps(data, indent=2, default=str))


def print_info(*args: Any, sep: str = " ") -> None:
    if _json_mode:
        return
    _console.print(*args, sep=sep, style="bold blue")


def print_success(*args: Any, sep: str = " ") -> None:
    if _json_mode:
        return
    _console.print(*args, sep=sep, style="bold green")


def print_warning(*args: Any, sep: str = " ") -> None:
    if _json_mode:
        return
    _console.print(*args, sep=sep, style="bold yellow")


def print_error(*args: Any, sep: str = " ") -> None:
    if _json_mode:
        return
    _console.print(*args, sep=sep, style="bold red")


def print_table(columns: list[str], rows: list[list[Any]]) -> None:
    if _json_mode:
        return
    table = Table(show_header=True, header_style="bold magenta")
    for col in columns:
        table.add_column(col)
    for row in rows:
        table.add_row(*[str(c) for c in row])
    _console.print(table)


def print_panel(title: str, content: str, style: str = "cyan") -> None:
    if _json_mode:
        return
    _console.print(Panel(content, title=title, border_style=style))


def print_recommendation(action: str, reason: str) -> None:
    action_styles = {
        "KEEP": "bold green",
        "EVALUATE": "bold yellow",
        "WATCH": "bold cyan",
        "FUSE": "bold red",
        "INSUFFICIENT_DATA": "dim",
    }
    style = action_styles.get(action, "white")
    if _json_mode:
        import json

        _console.print(json.dumps({"action": action, "reason": reason}))
    else:
        _console.print(f"  Recommendation: [{style}]{action}[/]")
        _console.print(f"  Reason:         {reason}")


def confirm(prompt: str, default: bool = False) -> bool:
    suffix = " (Y/n)" if default else " (y/N)"
    choice = input(f"{prompt}{suffix}: ").strip().lower()
    if choice == "":
        return default
    return choice == "y"


@contextmanager
def spinner(message: str = "Working...") -> Generator[None, None, None]:
    if _json_mode:
        yield
        return
    progress = Progress(SpinnerColumn(), TextColumn("{task.description}"), transient=True)
    task_id = progress.add_task(message, total=None)
    with progress:
        try:
            yield
        finally:
            progress.update(task_id, visible=False)


def print_result(
    name: str,
    score: float,
    prob: float,
    action: str,
    reason: str,
    action_key: str | None = None,
) -> None:
    if _json_mode:
        import json

        _console.print(
            json.dumps(
                {
                    "name": name,
                    "score": score,
                    "probability": prob,
                    "action": action,
                    "reason": reason,
                }
            )
        )
        return
    action_styles: dict[str, str] = {
        "KEEP": "bold green",
        "EVALUATE": "bold yellow",
        "WATCH": "bold cyan",
        "FUSE": "bold red",
    }
    action_text = Text(action, style=action_styles.get(action_key or action, "white"))
    _console.print(f"\n[bold cyan]{name}[/]")
    _console.print(f"  Potential Score:      {score}/100")
    _console.print(f"  Upgrade Probability:  {prob * 100:.1f}%")
    _console.print("  Recommendation:       ", end="")
    _console.print(action_text)
    _console.print(f"  Reason:               {reason}")


def print_detailed_result(
    name: str,
    scores: dict[str, float] | None = None,
    efootball_data: dict[str, object] | None = None,
    prediction: dict[str, object] | None = None,
) -> None:
    if _json_mode:
        import json

        data: dict[str, object] = {"name": name}
        if scores:
            data["scores"] = scores
        if efootball_data:
            data["efootball_data"] = efootball_data
        if prediction:
            data["prediction"] = prediction
        _console.print(json.dumps(data, indent=2, default=str))
        return

    _console.print(f"\n[bold cyan]{name}[/]")

    if scores:
        _console.print("\n[bold]REAL-WORLD DATA (SportScore)[/]")
        _console.print(f"  Form:           {scores.get('form_score', 0.5):.3f}")
        _console.print(f"  Performance:    {scores.get('performance_score', 0.5):.3f}")
        _console.print(f"  Consistency:    {scores.get('consistency_score', 0.5):.3f}")
        _console.print(f"  Sentiment:      {scores.get('sentiment_score', 0.5):.3f}")

    if efootball_data:
        _console.print("\n[bold]eFOOTBALL DATA (pesdb.net)[/]")
        _console.print(f"  Overall Rating: {efootball_data.get('ovr', 'N/A')}/100")
        _console.print(f"  Position:       {efootball_data.get('position', 'N/A')}")
        _console.print(f"  Team:           {efootball_data.get('team', 'N/A')}")
        age = efootball_data.get("age")
        height = efootball_data.get("height", "")
        weight = efootball_data.get("weight", "")
        if age is not None:
            _console.print(f"  Age:            {age}  |  {height}  |  {weight}")
        else:
            _console.print(f"  Height/Weight:  {height}  |  {weight}")

    if prediction:
        _console.print("\n[bold]PREDICTION (Hybrid)[/]")
        raw_score = prediction.get("score", prediction.get("potential_score", 0))
        raw_prob = prediction.get("probability", prediction.get("upgrade_probability", 0))
        score_val = raw_score if isinstance(raw_score, (int, float)) else 0.0
        prob_val = raw_prob if isinstance(raw_prob, (int, float)) else 0.0
        action = str(prediction.get("action", ""))
        reason = str(prediction.get("reason", ""))
        _console.print(f"  Potential Score:      {float(score_val)}/100")
        _console.print(f"  Upgrade Probability:  {float(prob_val) * 100:.1f}%")
        action_styles: dict[str, str] = {
            "KEEP": "bold green",
            "EVALUATE": "bold yellow",
            "WATCH": "bold cyan",
            "FUSE": "bold red",
        }
        action_text = Text(action, style=action_styles.get(action, "white"))
        _console.print("  Recommendation:       ", end="")
        _console.print(action_text)
        _console.print(f"  Reason:               {reason}")

    _console.print()
