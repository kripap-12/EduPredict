/* Student Portal Frontend Logic for EDUPREDICT */

let currentStudentInputs = null;
let gapsChartInstance = null;
let simulatorChartInstance = null;
let historyChartInstance = null;

function showStudentSection(sectionId, btnEl) {
    document.querySelectorAll(".student-section").forEach((sec) => {
        sec.classList.toggle("d-none", sec.id !== sectionId);
    });
    document.querySelectorAll(".sidebar-link[data-section]").forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.section === sectionId);
    });
}

function getFormPayload() {
    return {
        student_id: document.getElementById("student_id").value.trim(),
        student_name: document.getElementById("student_name").value.trim(),
        previous_cgpa: document.getElementById("previous_cgpa").value,
        attendance_percentage: document.getElementById("attendance_percentage").value,
        internal_marks: document.getElementById("internal_marks").value,
        study_hours: document.getElementById("study_hours").value,
        previous_performance: document.getElementById("previous_performance").value,
        department: document.getElementById("department").value.trim() || "CSE",
        semester: document.getElementById("semester").value.trim() || "S7",
    };
}

function validateFormClient(p) {
    const errors = [];
    if (!p.student_id) errors.push("Student ID is required.");
    if (!p.student_name) errors.push("Student Name is required.");

    const checks = [
        ["previous_cgpa", "Previous Semester CGPA", 0, 10],
        ["attendance_percentage", "Attendance Percentage", 0, 100],
        ["internal_marks", "Internal Assessment Marks", 0, 100],
        ["study_hours", "Daily Study Hours", 0, 16],
    ];
    for (const [key, label, minVal, maxVal] of checks) {
        const val = parseFloat(p[key]);
        if (p[key] === "" || Number.isNaN(val)) {
            errors.push(`${label} must be a valid number.`);
        } else if (val < minVal || val > maxVal) {
            errors.push(`${label} must be between ${minVal} and ${maxVal}.`);
        }
    }
    if (!p.previous_performance) {
        errors.push("Previous Academic Performance is required.");
    }
    return errors;
}

function populateForm(student, record) {
    if (student) {
        document.getElementById("student_id").value = student.student_id || "";
        document.getElementById("student_name").value = student.student_name || "";
        document.getElementById("department").value = student.department || "CSE";
        document.getElementById("semester").value = student.semester || "S7";
    }
    if (record) {
        document.getElementById("previous_cgpa").value = record.previous_cgpa;
        document.getElementById("attendance_percentage").value = record.attendance_percentage;
        document.getElementById("internal_marks").value = record.internal_marks;
        document.getElementById("study_hours").value = record.study_hours;
        document.getElementById("previous_performance").value = record.previous_performance;

        currentStudentInputs = {
            previous_cgpa: Number(record.previous_cgpa),
            attendance_percentage: Number(record.attendance_percentage),
            internal_marks: Number(record.internal_marks),
            study_hours: Number(record.study_hours),
            previous_performance: record.previous_performance,
        };
        syncSimulatorToCurrent();
    }
}

function renderPredictionResult(student, inputs, prediction) {
    document.getElementById("resPredictedCgpa").textContent = `${Number(prediction.predicted_cgpa).toFixed(2)} / 10`;
    document.getElementById("resStudentLabel").textContent = `${student.student_id} — ${student.student_name}`;
    document.getElementById("resCategoryBadge").innerHTML = EduUtils.renderCategoryBadge(prediction.performance_category);
    document.getElementById("resModelName").textContent = prediction.model_used;
    document.getElementById("resPrevCgpa").textContent = `${Number(inputs.previous_cgpa).toFixed(2)} / 10`;
    document.getElementById("topModelBadge").textContent = `Active Model: ${prediction.model_used}`;
}

function renderLearningGaps(gapsData) {
    if (!gapsData || !gapsData.ranked_gaps) return;
    document.getElementById("gapBenchmarkSource").textContent = gapsData.benchmark_source || "";
    document.getElementById("gapScopeNote").textContent = gapsData.scope_note || "";

    const tbody = document.getElementById("gapsTableBody");
    tbody.innerHTML = gapsData.ranked_gaps
        .map((g) => {
            const statusBadge =
                g.status === "Gap Identified"
                    ? `<span class="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle">Gap Identified</span>`
                    : `<span class="badge bg-success-subtle text-success border border-success-subtle">Meets Benchmark</span>`;
            return `
                <tr>
                    <td><span class="badge bg-dark rounded-pill">#${g.rank}</span></td>
                    <td class="fw-semibold">${EduUtils.escapeHtml(g.label)}</td>
                    <td>${g.current_value} <small class="text-muted">${EduUtils.escapeHtml(g.unit)}</small></td>
                    <td>${g.benchmark_value} <small class="text-muted">${EduUtils.escapeHtml(g.unit)}</small></td>
                    <td class="${g.relative_gap_pct > 0 ? "text-danger fw-semibold" : "text-success"}">${g.relative_gap_pct > 0 ? `-${g.relative_gap_pct}%` : "0%"}</td>
                    <td>${(g.feature_importance * 100).toFixed(1)}%</td>
                    <td>${statusBadge}</td>
                </tr>
            `;
        })
        .join("");

    // Normalize values to percentage of benchmark for clean visual comparison
    const labels = gapsData.ranked_gaps.map((g) => g.label);
    const currentPct = gapsData.ranked_gaps.map((g) =>
        g.benchmark_value > 0 ? Math.min(130, Math.round((g.current_value / g.benchmark_value) * 100)) : 100
    );
    const benchmarkPct = gapsData.ranked_gaps.map(() => 100);

    gapsChartInstance = EduUtils.upsertChart(gapsChartInstance, "gapsChart", {
        type: "bar",
        data: {
            labels,
            datasets: [
                {
                    label: "Student (% of Benchmark)",
                    data: currentPct,
                    backgroundColor: "#2563eb",
                    borderRadius: 6,
                },
                {
                    label: "High-Performer Benchmark (100%)",
                    data: benchmarkPct,
                    backgroundColor: "#94a3b8",
                    borderRadius: 6,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: {
                    beginAtZero: true,
                    max: 130,
                    title: { display: true, text: "% of Benchmark" },
                },
            },
        },
    });
}

function renderRecommendations(recData) {
    if (!recData || !recData.recommendations) return;
    document.getElementById("recDisclaimer").textContent = recData.disclaimer || "";
    const container = document.getElementById("recommendationsList");

    container.innerHTML = recData.recommendations
        .map((rec) => {
            const deltaText =
                rec.estimated_delta_cgpa > 0
                    ? `+${rec.estimated_delta_cgpa.toFixed(2)} CGPA`
                    : `${rec.estimated_delta_cgpa.toFixed(2)} CGPA`;
            const badgeClass =
                rec.estimated_delta_cgpa > 0 ? "bg-success-subtle text-success" : "bg-secondary-subtle text-secondary";
            return `
                <div class="col-md-4">
                    <div class="border rounded-3 p-3 h-100 bg-white d-flex flex-column justify-content-between">
                        <div>
                            <div class="d-flex justify-content-between align-items-center mb-2">
                                <span class="badge bg-primary-subtle text-primary">Priority #${rec.priority_rank}</span>
                                <span class="badge ${badgeClass} fw-semibold">${deltaText}</span>
                            </div>
                            <h6 class="fw-bold mb-2">${EduUtils.escapeHtml(rec.title)}</h6>
                            <p class="small text-muted mb-3">${EduUtils.escapeHtml(rec.action_text)}</p>
                        </div>
                        <div class="border-top pt-2 d-flex justify-content-between small">
                            <span class="text-muted">Projected CGPA:</span>
                            <span class="fw-bold">${Number(rec.estimated_new_cgpa).toFixed(2)} / 10</span>
                        </div>
                    </div>
                </div>
            `;
        })
        .join("");
}

function renderHistory(historyList) {
    const tbody = document.getElementById("historyTableBody");
    if (!historyList || historyList.length === 0) {
        tbody.innerHTML = `<tr><td colspan="7" class="text-center text-muted py-4">No prediction history found.</td></tr>`;
        return;
    }

    tbody.innerHTML = historyList
        .map(
            (h) => `
            <tr>
                <td class="small text-muted">${EduUtils.escapeHtml(h.created_at)}</td>
                <td>${Number(h.previous_cgpa).toFixed(2)}</td>
                <td>${Number(h.attendance_percentage).toFixed(1)}%</td>
                <td>${Number(h.internal_marks).toFixed(1)}</td>
                <td>${Number(h.study_hours).toFixed(1)}h</td>
                <td class="fw-bold text-primary">${Number(h.predicted_cgpa).toFixed(2)}</td>
                <td>${EduUtils.renderCategoryBadge(h.performance_category)}</td>
            </tr>
        `
        )
        .join("");

    const chronological = [...historyList].reverse();
    historyChartInstance = EduUtils.upsertChart(historyChartInstance, "historyChart", {
        type: "line",
        data: {
            labels: chronological.map((_, i) => `Run ${i + 1}`),
            datasets: [
                {
                    label: "Predicted CGPA",
                    data: chronological.map((h) => h.predicted_cgpa),
                    borderColor: "#2563eb",
                    backgroundColor: "rgba(37, 99, 235, 0.12)",
                    fill: true,
                    tension: 0.25,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: { min: 0, max: 10 },
            },
        },
    });
}

function updateSliderLabels() {
    document.getElementById("simAttendanceVal").textContent = `${document.getElementById("simAttendance").value}%`;
    document.getElementById("simInternalVal").textContent = `${document.getElementById("simInternal").value} / 100`;
    document.getElementById("simStudyVal").textContent = `${document.getElementById("simStudy").value} hrs/day`;
}

function syncSimulatorToCurrent() {
    const base = currentStudentInputs || {
        attendance_percentage: Number(document.getElementById("attendance_percentage").value) || 80,
        internal_marks: Number(document.getElementById("internal_marks").value) || 75,
        study_hours: Number(document.getElementById("study_hours").value) || 3,
    };
    document.getElementById("simAttendance").value = Math.round(base.attendance_percentage);
    document.getElementById("simInternal").value = Math.round(base.internal_marks);
    document.getElementById("simStudy").value = base.study_hours;
    updateSliderLabels();
}

async function runSimulation() {
    const payload = getFormPayload();
    const errors = validateFormClient({ ...payload, student_id: payload.student_id || "TEMP", student_name: payload.student_name || "Student" });
    if (errors.length > 0) {
        EduUtils.showAlert("studentAlertBox", "Please complete valid baseline academic inputs in Section 1 before simulating: " + errors[0], "warning");
        return;
    }

    const simPayload = {
        student_id: payload.student_id,
        original: {
            previous_cgpa: payload.previous_cgpa,
            attendance_percentage: payload.attendance_percentage,
            internal_marks: payload.internal_marks,
            study_hours: payload.study_hours,
            previous_performance: payload.previous_performance,
        },
        simulated: {
            attendance_percentage: Number(document.getElementById("simAttendance").value),
            internal_marks: Number(document.getElementById("simInternal").value),
            study_hours: Number(document.getElementById("simStudy").value),
        },
    };

    try {
        EduUtils.showAlert("studentAlertBox", "");
        const res = await EduUtils.apiRequest("/api/student/simulate", {
            method: "POST",
            body: JSON.stringify(simPayload),
        });
        const sim = res.simulation;

        document.getElementById("simOrigCgpa").textContent = Number(sim.original_cgpa).toFixed(2);
        document.getElementById("simOrigCat").innerHTML = EduUtils.renderCategoryBadge(sim.original_category);
        document.getElementById("simNewCgpa").textContent = Number(sim.simulated_cgpa).toFixed(2);
        document.getElementById("simNewCat").innerHTML = EduUtils.renderCategoryBadge(sim.simulated_category);

        const deltaEl = document.getElementById("simDeltaCgpa");
        const sign = sim.delta_cgpa > 0 ? "+" : "";
        deltaEl.textContent = `${sign}${Number(sim.delta_cgpa).toFixed(2)}`;
        deltaEl.className = `fs-3 fw-bold ${sim.delta_cgpa > 0 ? "text-success" : sim.delta_cgpa < 0 ? "text-danger" : "text-dark"}`;
        document.getElementById("simModelUsed").textContent = sim.model_used;

        simulatorChartInstance = EduUtils.upsertChart(simulatorChartInstance, "simulatorChart", {
            type: "bar",
            data: {
                labels: ["Original Prediction", "Simulated Prediction"],
                datasets: [
                    {
                        label: "Predicted CGPA (0–10)",
                        data: [sim.original_cgpa, sim.simulated_cgpa],
                        backgroundColor: ["#64748b", "#2563eb"],
                        borderRadius: 8,
                        barThickness: 56,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: { min: 0, max: 10 },
                },
            },
        });
    } catch (err) {
        EduUtils.showAlert("studentAlertBox", err.message, "danger");
    }
}

async function loadExistingStudentProfile(customStudentId = null) {
    const sid = customStudentId || document.getElementById("student_id").value.trim() || window.EDUPREDICT_USER.linked_student_id || "PG23CSB01";
    try {
        const res = await EduUtils.apiRequest(`/api/student/profile?student_id=${encodeURIComponent(sid)}`);
        if (!res.summary) {
            EduUtils.showAlert("studentAlertBox", `No saved record found for Student ID '${sid}'. Enter details and click Predict to create one.`, "info");
            return;
        }
        const { student, latest_record, latest_prediction, prediction_history } = res.summary;
        populateForm(student, latest_record);
        if (latest_prediction) {
            renderPredictionResult(student, latest_record, latest_prediction);
            renderLearningGaps(latest_prediction.learning_gaps);
            renderRecommendations(latest_prediction.recommendations);
        }
        renderHistory(prediction_history);
    } catch (err) {
        EduUtils.showAlert("studentAlertBox", err.message, "danger");
    }
}

document.addEventListener("DOMContentLoaded", () => {
    ["simAttendance", "simInternal", "simStudy"].forEach((id) => {
        document.getElementById(id).addEventListener("input", updateSliderLabels);
    });

    document.getElementById("predictionForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        const payload = getFormPayload();
        const errors = validateFormClient(payload);
        if (errors.length > 0) {
            EduUtils.showAlert("studentAlertBox", errors.join(" "), "danger");
            return;
        }

        const btn = document.getElementById("btnPredictSubmit");
        btn.disabled = true;
        btn.textContent = "Running ML Prediction...";
        try {
            EduUtils.showAlert("studentAlertBox", "");
            const res = await EduUtils.apiRequest("/api/student/predict", {
                method: "POST",
                body: JSON.stringify(payload),
            });

            currentStudentInputs = res.inputs;
            syncSimulatorToCurrent();
            renderPredictionResult(res.student, res.inputs, res.prediction);
            renderLearningGaps(res.learning_gaps);
            renderRecommendations(res.recommendations);
            renderHistory(res.prediction_history);
            EduUtils.showAlert("studentAlertBox", `Prediction saved for ${res.student.student_id} (${res.student.student_name}).`, "success");
        } catch (err) {
            EduUtils.showAlert("studentAlertBox", err.message, "danger");
        } finally {
            btn.disabled = false;
            btn.textContent = "Predict Future CGPA";
        }
    });

    const initialSid = new URLSearchParams(window.location.search).get("student_id") || window.EDUPREDICT_USER.linked_student_id || "PG23CSB01";
    loadExistingStudentProfile(initialSid);
});
