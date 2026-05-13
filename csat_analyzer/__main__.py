import argparse
import io
import sys
from datetime import datetime
from pathlib import Path

from .config import load_config
from .core.llm import LLMError, analyze_case
from .core.loaders import (
    CSVValidationError,
    decode_csv_bytes,
    load_feed_items,
    load_history_events,
    load_survey_export,
)
from .core.models import CaseDossier
from .core.nps import bucket_for_score, find_nps_response
from .core.render import render_pdf
from .core.timeline import build_timeline, extract_waiting_periods


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="csat-analyzer",
        description="Generate a CSAT analysis PDF for a single closed case.",
    )
    parser.add_argument("--survey", required=True, type=Path, help="SurveyMonkey Responses CSV")
    parser.add_argument("--feed", required=True, type=Path, help="Case Feed Items CSV")
    parser.add_argument("--history", required=True, type=Path, help="Case History CSV")
    parser.add_argument("--output", type=Path, default=None, help="PDF output path (defaults under CSAT_OUTPUT_DIR)")
    args = parser.parse_args(argv)

    config = load_config()

    try:
        survey_export = load_survey_export(io.StringIO(decode_csv_bytes(args.survey.read_bytes())))
        feed = load_feed_items(io.StringIO(decode_csv_bytes(args.feed.read_bytes())))
        history = load_history_events(io.StringIO(decode_csv_bytes(args.history.read_bytes())))
    except CSVValidationError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if not config.service_description_path.exists():
        print(
            f"error: service description not found at {config.service_description_path}. "
            f"Set CSAT_SERVICE_DESCRIPTION or place the file there.",
            file=sys.stderr,
        )
        return 2

    survey = survey_export.responses
    nps = find_nps_response(survey)
    score = nps.numeric_response if nps else None
    bucket = bucket_for_score(score) if score is not None else None

    timeline = build_timeline(feed, history)
    waiting = extract_waiting_periods(history)

    case_number = (
        (survey[0].case_number if survey else None)
        or (feed[0].case_number if feed else None)
        or (history[0].case_number if history else None)
    )

    dossier = CaseDossier(
        case_number=case_number,
        case_title=survey_export.case_title,
        case_description=survey_export.case_description,
        nps_score=score,
        nps_bucket=bucket,
        survey_responses=survey,
        timeline=timeline,
        waiting_periods=waiting,
        first_contact_at=timeline[0].timestamp if timeline else None,
        last_contact_at=timeline[-1].timestamp if timeline else None,
    )

    service_description = config.service_description_path.read_text(encoding="utf-8")

    print(f"Querying {config.llm_model} at {config.llm_base_url} ...", file=sys.stderr)
    try:
        analysis = analyze_case(dossier, service_description, config)
    except LLMError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 3

    if args.output is None:
        filename = (
            f"case-{case_number or 'unknown'}-csat-"
            f"{datetime.now().strftime('%Y%m%d-%H%M%S')}.pdf"
        )
        output_path = config.output_dir / filename
    else:
        output_path = args.output

    render_pdf(dossier, analysis, output_path)
    print(f"PDF written to {output_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
