from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from weasyprint import HTML

from .models import CaseAnalysis, CaseDossier

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"


def _fmt_dt(value: datetime | None) -> str:
    if value is None:
        return "—"
    return value.strftime("%Y-%m-%d %H:%M %Z").strip()


def _fmt_duration(hours: float | None) -> str:
    if hours is None:
        return "ongoing"
    if hours < 1:
        return f"{hours * 60:.0f}m"
    if hours < 48:
        return f"{hours:.1f}h"
    return f"{hours / 24:.1f}d"


def render_pdf(
    dossier: CaseDossier,
    analysis: CaseAnalysis,
    output_path: Path,
    generated_at: datetime | None = None,
) -> None:
    env = Environment(
        loader=FileSystemLoader(str(ASSETS_DIR)),
        autoescape=select_autoescape(["html", "html.j2"]),
    )
    env.filters["fmt_dt"] = _fmt_dt
    env.filters["fmt_duration"] = _fmt_duration
    template = env.get_template("pdf-report.html.j2")
    html = template.render(
        dossier=dossier,
        analysis=analysis,
        generated_at=generated_at or datetime.now(),
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    HTML(string=html, base_url=str(ASSETS_DIR)).write_pdf(target=str(output_path))
