"""
CV Analyzer - Flask Application
Main application entry point with all routes.
"""

import os
from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, jsonify
)
from werkzeug.utils import secure_filename

import database as db
import nlp_processor as nlp

# ── App Configuration ────────────────────────────────────────────────────────

app = Flask(__name__)
app.secret_key = "cv_analyzer_secret_key_2026"

UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
ALLOWED_EXTENSIONS = {"pdf", "docx"}

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB max


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


# ── Authentication Routes ────────────────────────────────────────────────────

@app.route("/", methods=["GET"])
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()

        user = db.authenticate_user(email, password)
        if user:
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_role"] = user["role"]
            flash("Login successful!", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid email or password.", "error")
            return redirect(url_for("login"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "success")
    return redirect(url_for("login"))


# ── Dashboard ────────────────────────────────────────────────────────────────

@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    total_candidates = db.get_total_candidates()
    total_jobs = db.get_total_jobs()
    top_candidates = db.get_top_candidates(limit=5)

    return render_template(
        "dashboard.html",
        total_candidates=total_candidates,
        total_jobs=total_jobs,
        top_candidates=top_candidates,
        user_name=session.get("user_name", ""),
    )


# ── CV Upload ────────────────────────────────────────────────────────────────

@app.route("/upload", methods=["GET", "POST"])
def upload_cv():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        if "cv_file" not in request.files:
            flash("No file selected.", "error")
            return redirect(url_for("upload_cv"))

        file = request.files["cv_file"]
        if file.filename == "":
            flash("No file selected.", "error")
            return redirect(url_for("upload_cv"))

        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            # Make filename unique
            base, ext = os.path.splitext(filename)
            import time
            unique_filename = f"{base}_{int(time.time())}{ext}"
            file_path = os.path.join(app.config["UPLOAD_FOLDER"], unique_filename)
            file.save(file_path)

            # Process CV with NLP
            result = nlp.process_cv(file_path)

            # Store in database
            skills_str = ", ".join(result["skills"]) if result["skills"] else ""
            candidate_id = db.insert_candidate(
                name=result["name"],
                email=result["email"],
                cv_file=unique_filename,
                extracted_skills=skills_str,
                experience_years=result["experience_years"],
                education=result["education"],
            )

            if candidate_id:
                # Score against all existing jobs
                jobs = db.get_all_jobs()
                for job in jobs:
                    required_skills = [
                        s.strip() for s in job["required_skills"].split(",") if s.strip()
                    ]
                    job_desc = job.get("description", "") or ""
                    scores = nlp.calculate_combined_score(
                        result["skills"],
                        required_skills,
                        result.get("raw_text", ""),
                        job_desc,
                    )
                    db.insert_or_update_score(
                        candidate_id, job["id"], scores["combined_score"]
                    )
                    db.update_rankings(job["id"])

                flash(
                    f"CV uploaded and processed successfully! Candidate: {result['name']}",
                    "success",
                )
            else:
                flash("Error saving candidate to database.", "error")

            return redirect(url_for("upload_cv"))
        else:
            flash("Invalid file type. Only PDF and DOCX allowed.", "error")
            return redirect(url_for("upload_cv"))

    return render_template("upload_cv.html")


# ── Job Postings ─────────────────────────────────────────────────────────────

@app.route("/jobs", methods=["GET", "POST"])
def job_posting():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        job_title = request.form.get("job_title", "").strip()
        required_skills = request.form.get("required_skills", "").strip()
        description = request.form.get("description", "").strip()

        if not job_title or not required_skills:
            flash("Job title and required skills are mandatory.", "error")
            return redirect(url_for("job_posting"))

        job_id = db.insert_job(job_title, required_skills, description)

        if job_id:
            # Score all existing candidates against this new job
            candidates = db.get_all_candidates()
            req_skills_list = [s.strip() for s in required_skills.split(",") if s.strip()]

            for candidate in candidates:
                cand_skills = (
                    [s.strip() for s in candidate["extracted_skills"].split(",")]
                    if candidate["extracted_skills"]
                    else []
                )
                # Read CV text for TF-IDF
                cv_path = os.path.join(
                    app.config["UPLOAD_FOLDER"], candidate["cv_file"]
                )
                cv_text = nlp.extract_text(cv_path) if os.path.exists(cv_path) else ""
                scores = nlp.calculate_combined_score(
                    cand_skills, req_skills_list, cv_text, description
                )
                db.insert_or_update_score(
                    candidate["id"], job_id, scores["combined_score"]
                )

            db.update_rankings(job_id)
            flash(f"Job '{job_title}' posted successfully!", "success")
        else:
            flash("Error saving job to database.", "error")

        return redirect(url_for("job_posting"))

    jobs = db.get_all_jobs()
    return render_template("job_posting.html", jobs=jobs)


@app.route("/jobs/delete/<int:job_id>", methods=["POST"])
def delete_job(job_id):
    if "user_id" not in session:
        return redirect(url_for("login"))
    db.delete_job(job_id)
    flash("Job deleted.", "success")
    return redirect(url_for("job_posting"))


# ── Candidates List & Ranking ────────────────────────────────────────────────

@app.route("/candidates")
def candidates():
    if "user_id" not in session:
        return redirect(url_for("login"))

    job_id = request.args.get("job_id", type=int)
    jobs = db.get_all_jobs()

    if job_id:
        ranked = db.get_scores_for_job(job_id)
        selected_job = db.get_job_by_id(job_id)
    else:
        ranked = []
        selected_job = None

    all_candidates = db.get_all_candidates()

    return render_template(
        "candidates.html",
        candidates=all_candidates,
        ranked=ranked,
        jobs=jobs,
        selected_job=selected_job,
        selected_job_id=job_id,
    )


@app.route("/candidates/delete/<int:candidate_id>", methods=["POST"])
def delete_candidate(candidate_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    candidate = db.get_candidate_by_id(candidate_id)
    if candidate:
        # Delete the file
        file_path = os.path.join(app.config["UPLOAD_FOLDER"], candidate["cv_file"])
        if os.path.exists(file_path):
            os.remove(file_path)
        db.delete_candidate(candidate_id)
        flash("Candidate deleted.", "success")

    return redirect(url_for("candidates"))


# ── Candidate Analysis ──────────────────────────────────────────────────────

@app.route("/analysis/<int:candidate_id>")
def analysis(candidate_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    candidate = db.get_candidate_by_id(candidate_id)
    if not candidate:
        flash("Candidate not found.", "error")
        return redirect(url_for("candidates"))

    scores = db.get_scores_for_candidate(candidate_id)

    # Parse skills
    cand_skills = (
        [s.strip() for s in candidate["extracted_skills"].split(",")]
        if candidate["extracted_skills"]
        else []
    )

    # Read raw CV text for flexible skill matching
    cv_path = os.path.join(app.config["UPLOAD_FOLDER"], candidate["cv_file"])
    cv_text = nlp.extract_text(cv_path) if os.path.exists(cv_path) else ""

    # For each job score, compute matching details
    job_matches = []
    for s in scores:
        req_skills = (
            [sk.strip() for sk in s["required_skills"].split(",")]
            if s["required_skills"]
            else []
        )
        match_detail = nlp.get_matching_skills(cand_skills, req_skills, cv_text)
        job_matches.append({
            "job_title": s["job_title"],
            "score": s["score"],
            "ranking": s["ranking"],
            "matched": match_detail["matched"],
            "missing": match_detail["missing"],
            "extra": match_detail["extra"],
        })

    return render_template(
        "analysis.html",
        candidate=candidate,
        skills=cand_skills,
        job_matches=job_matches,
    )


# ── API Endpoints (optional JSON) ───────────────────────────────────────────

@app.route("/api/rescore", methods=["POST"])
def rescore_all():
    """Re-score all candidates against all jobs."""
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    jobs = db.get_all_jobs()
    candidates_list = db.get_all_candidates()

    for job in jobs:
        req_skills = [s.strip() for s in job["required_skills"].split(",") if s.strip()]
        job_desc = job.get("description", "") or ""

        for candidate in candidates_list:
            cand_skills = (
                [s.strip() for s in candidate["extracted_skills"].split(",")]
                if candidate["extracted_skills"]
                else []
            )
            cv_path = os.path.join(app.config["UPLOAD_FOLDER"], candidate["cv_file"])
            cv_text = nlp.extract_text(cv_path) if os.path.exists(cv_path) else ""

            scores = nlp.calculate_combined_score(
                cand_skills, req_skills, cv_text, job_desc
            )
            db.insert_or_update_score(
                candidate["id"], job["id"], scores["combined_score"]
            )

        db.update_rankings(job["id"])

    return jsonify({"message": "All candidates re-scored successfully."})


# ── Main ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Ensure uploads folder exists
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    # Initialize database
    db.init_db()
    # Run the app
    app.run(debug=True, host="0.0.0.0", port=5000)
