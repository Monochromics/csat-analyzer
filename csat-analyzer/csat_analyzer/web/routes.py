import io
from datetime import datetime

from flask import (
    Blueprint,
    current_app,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from ..core.llm import LLMError, analyze_case
from ..core.loaders import (
    CSVValidationError,
    decode_csv_bytes,
    load_feed_items,
    load_history_events,
    load_survey_export,
)
from ..core.models import CaseDossier
from ..core.nps import bucket_for_score, find_nps_response
from ..core.render import render_pdf
from ..core.timeline import build_timeline, extract_waiting_periods
from .jobs import JobState

bp = Blueprint("csat", __name__)

REQUIRED_FILES = ("survey", "feed", "history")


@bp.get("/")
def upload():
    return render_template("upload.html.j2")


@bp.post("/analyze")
def analyze():
    missing = [
        f for f in REQUIRED_FILES
        if f not in request.files or not request.files[f].filename
    ]
    if missing:
        labels = {
            "survey": "SurveyMonkey Responses",
            "feed": "Case Feed Items",
            "history": "Case History",
        }
        names = ", ".join(labels[f] for f in missing)
        return (
            render_template(
                "upload.html.j2",
                error=f"Please upload all three files. Missing: {names}.",
            ),
            400,
        )

    payload = {f: decode_csv_bytes(request.files[f].read()) for f in REQUIRED_FILES}

    config = current_app.config["CSAT_CONFIG"]
    registry = current_app.config["JOB_REGISTRY"]
    job = registry.create()

    def work() -> None:
        registry.update(job.id, state=JobState.PARSING, message="Parsing uploaded CSVs")
        try:
            survey_export = load_survey_export(io.StringIO(payload["survey"]))
            feed = load_feed_items(io.StringIO(payload["feed"]))
            history = load_history_events(io.StringIO(payload["history"]))
        except CSVValidationError as exc:
            registry.update(job.id, state=JobState.FAILED, error=str(exc), finished_at=datetime.now())
            return

        survey = survey_export.responses
        registry.update(
            job.id,
            state=JobState.BUILDING_TIMELINE,
            message="Merging case feed and history into a timeline",
        )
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
        registry.update(job.id, case_number=case_number)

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

        registry.update(
            job.id,
            state=JobState.QUERYING_MODEL,
            message=f"Querying {config.llm_model} at {config.llm_base_url}",
        )
        try:
            if not config.service_description_path.exists():
                raise LLMError(
                    f"Service description not found at {config.service_description_path}"
                )
            service_description = config.service_description_path.read_text(encoding="utf-8")
            analysis = analyze_case(dossier, service_description, config)
        except LLMError as exc:
            registry.update(job.id, state=JobState.FAILED, error=str(exc), finished_at=datetime.now())
            return

        registry.update(job.id, state=JobState.RENDERING_PDF, message="Rendering PDF report")
        config.output_dir.mkdir(parents=True, exist_ok=True)
        filename = (
            f"case-{case_number or 'unknown'}-csat-"
            f"{datetime.now().strftime('%Y%m%d-%H%M%S')}.pdf"
        )
        pdf_path = config.output_dir / filename
        render_pdf(dossier, analysis, pdf_path)
        registry.update(
            job.id,
            state=JobState.DONE,
            message="Report ready",
            pdf_path=pdf_path,
            finished_at=datetime.now(),
        )

    registry.run_async(job.id, work)
    return redirect(url_for("csat.job_status_page", job_id=job.id))


@bp.get("/jobs/<job_id>")
def job_status_page(job_id: str):
    registry = current_app.config["JOB_REGISTRY"]
    job = registry.get(job_id)
    if not job:
        return render_template("upload.html.j2", error=f"Job {job_id} not found."), 404
    if job.state == JobState.DONE:
        return redirect(url_for("csat.results_page", job_id=job_id))
    return render_template("processing.html.j2", job=job)


@bp.get("/jobs/<job_id>/status")
def job_status_json(job_id: str):
    registry = current_app.config["JOB_REGISTRY"]
    job = registry.get(job_id)
    if not job:
        return jsonify({"error": "not found"}), 404
    return jsonify(
        {
            "state": job.state.value,
            "message": job.message,
            "error": job.error,
            "results_url": (
                url_for("csat.results_page", job_id=job_id)
                if job.state == JobState.DONE
                else None
            ),
        }
    )


@bp.get("/jobs/<job_id>/results")
def results_page(job_id: str):
    registry = current_app.config["JOB_REGISTRY"]
    job = registry.get(job_id)
    if not job:
        return render_template("upload.html.j2", error=f"Job {job_id} not found."), 404
    if job.state != JobState.DONE:
        return redirect(url_for("csat.job_status_page", job_id=job_id))
    return render_template(
        "results.html.j2",
        job=job,
        pdf_url=url_for("csat.download_pdf", job_id=job_id),
    )


@bp.get("/jobs/<job_id>/pdf")
def download_pdf(job_id: str):
    registry = current_app.config["JOB_REGISTRY"]
    job = registry.get(job_id)
    if not job or not job.pdf_path:
        return jsonify({"error": "not ready"}), 404
    return send_file(
        str(job.pdf_path),
        as_attachment=True,
        download_name=job.pdf_path.name,
        mimetype="application/pdf",
    )
