/* Teacher Dashboard Frontend Logic for EDUPREDICT */

let cachedStudents = [];
let uploadedCsvFilename = null;

let categoryDistChart = null;
let studentCgpaChart = null;
let attendanceInternalsChart = null;
let featureImportanceChart = null;

function showTeacherSection(sectionId) {
    document.querySelectorAll(".teacher-section").forEach((sec) => {
        sec.classList.toggle("d-none", sec.id !== sectionId);
    });
    document.querySelectorAll(".sidebar-link[data-section]").forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.section === sectionId);
    });
}

function renderOverview(analytics) {
    document.getElementById("kpiTotalStudents").textContent = analytics.total_students;
    document.getElementById("kpiAvgCgpa").textContent = Number(analytics.avg_predicted_cgpa).toFixed(2);
    document.getElementById("kpiAvgMetrics").textContent = `${analytics.avg_attendance}% / ${analytics.avg_internal_marks}`;
    document.getElementById("kpiAtRiskCount").textContent = analytics.at_risk_count;

    const dist = analytics.category_distribution || {};
    categoryDistChart = EduUtils.upsertChart(categoryDistChart, "categoryDistChart", {
        type: "doughnut",
        data: {
            labels: ["Excellent", "Good", "Average", "At Risk"],
            datasets: [
                {
                    data: [dist["Excellent"] || 0, dist["Good"] || 0, dist["Average"] || 0, dist["At Risk"] || 0],
                    backgroundColor: ["#059669", "#2563eb", "#d97706", "#dc2626"],
                    borderWidth: 2,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { position: "bottom" } },
        },
    });

    const predictedStudents = (analytics.students || []).filter((s) => s.predicted_cgpa !== null);
    studentCgpaChart = EduUtils.upsertChart(studentCgpaChart, "studentCgpaChart", {
        type: "bar",
        data: {
            labels: predictedStudents.map((s) => s.student_id),
            datasets: [
                {
                    label: "Predicted CGPA",
                    data: predictedStudents.map((s) => s.predicted_cgpa),
                    backgroundColor: predictedStudents.map((s) =>
                        s.performance_category === "At Risk" ? "#dc2626" : "#2563eb"
                    ),
                    borderRadius: 6,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: { y: { min: 0, max: 10 } },
        },
    });

    attendanceInternalsChart = EduUtils.upsertChart(attendanceInternalsChart, "attendanceInternalsChart", {
        type: "bar",
        data: {
            labels: predictedStudents.map((s) => `${s.student_id} (${s.student_name.split(" ")[0]})`),
            datasets: [
                {
                    label: "Attendance %",
                    data: predictedStudents.map((s) => s.attendance_percentage),
                    backgroundColor: "#0ea5e9",
                    borderRadius: 4,
                },
                {
                    label: "Internal Marks (/100)",
                    data: predictedStudents.map((s) => s.internal_marks),
                    backgroundColor: "#6366f1",
                    borderRadius: 4,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: { y: { min: 0, max: 100 } },
        },
    });
}

function renderStudentsTable() {
    const query = document.getElementById("studentSearchInput").value.trim().toLowerCase();
    const catFilter = document.getElementById("categoryFilterSelect").value;

    const filtered = cachedStudents.filter((s) => {
        const matchQuery =
            !query ||
            s.student_id.toLowerCase().includes(query) ||
            s.student_name.toLowerCase().includes(query);
        const matchCat = !catFilter || s.performance_category === catFilter;
        return matchQuery && matchCat;
    });

    const tbody = document.getElementById("studentsTableBody");
    if (filtered.length === 0) {
        tbody.innerHTML = `<tr><td colspan="9" class="text-center text-muted py-4">No matching students found.</td></tr>`;
        return;
    }

    tbody.innerHTML = filtered
        .map((s) => {
            const predVal = s.predicted_cgpa !== null ? Number(s.predicted_cgpa).toFixed(2) : "--";
            return `
                <tr>
                    <td class="fw-semibold">${EduUtils.escapeHtml(s.student_id)}</td>
                    <td>${EduUtils.escapeHtml(s.student_name)}<br><small class="text-muted">${EduUtils.escapeHtml(s.department)} - ${EduUtils.escapeHtml(s.semester)}</small></td>
                    <td>${s.previous_cgpa !== null ? Number(s.previous_cgpa).toFixed(2) : "--"}</td>
                    <td>${s.attendance_percentage !== null ? Number(s.attendance_percentage).toFixed(1) + "%" : "--"}</td>
                    <td>${s.internal_marks !== null ? Number(s.internal_marks).toFixed(1) : "--"}</td>
                    <td>${s.study_hours !== null ? Number(s.study_hours).toFixed(1) + "h" : "--"}</td>
                    <td class="fw-bold text-primary">${predVal}</td>
                    <td>${EduUtils.renderCategoryBadge(s.performance_category)}</td>
                    <td class="text-end text-nowrap">
                        <button class="btn btn-sm btn-outline-primary" onclick="viewStudentDetails('${EduUtils.escapeHtml(s.student_id)}')">Details</button>
                        <button class="btn btn-sm btn-outline-secondary" onclick="openEditStudentModal('${EduUtils.escapeHtml(s.student_id)}')">Edit</button>
                        <button class="btn btn-sm btn-outline-danger" onclick="deleteStudentRecord('${EduUtils.escapeHtml(s.student_id)}')">Delete</button>
                    </td>
                </tr>
            `;
        })
        .join("");
}

function renderAtRiskTable(atRiskList) {
    const tbody = document.getElementById("atRiskTableBody");
    if (!atRiskList || atRiskList.length === 0) {
        tbody.innerHTML = `<tr><td colspan="7" class="text-center text-success py-4">No students currently flagged as At Risk.</td></tr>`;
        return;
    }

    tbody.innerHTML = atRiskList
        .map(
            (s) => `
            <tr>
                <td class="fw-semibold">${EduUtils.escapeHtml(s.student_id)}</td>
                <td>${EduUtils.escapeHtml(s.student_name)}</td>
                <td class="text-danger fw-semibold">${Number(s.attendance_percentage).toFixed(1)}%</td>
                <td class="text-danger fw-semibold">${Number(s.internal_marks).toFixed(1)}</td>
                <td>${Number(s.study_hours).toFixed(1)}h</td>
                <td><span class="badge badge-cat-at-risk px-3 py-1">${Number(s.predicted_cgpa).toFixed(2)}</span></td>
                <td class="text-end">
                    <button class="btn btn-sm btn-outline-primary" onclick="viewStudentDetails('${EduUtils.escapeHtml(s.student_id)}')">Inspect Gaps</button>
                </td>
            </tr>
        `
        )
        .join("");
}

function renderModelInfo(meta) {
    if (!meta) return;
    document.getElementById("teacherTopModelBadge").textContent = `Active Model: ${meta.selected_model}`;

    const tbody = document.getElementById("modelComparisonBody");
    tbody.innerHTML = Object.entries(meta.models)
        .map(([name, m]) => {
            const isWinner = name === meta.selected_model;
            return `
                <tr class="${isWinner ? "table-primary fw-semibold" : ""}">
                    <td>${EduUtils.escapeHtml(name)}</td>
                    <td>${m.mae}</td>
                    <td>${m.rmse}</td>
                    <td>${m.r2}</td>
                    <td>${isWinner ? '<span class="badge bg-primary">Selected</span>' : '<span class="badge bg-light text-dark border">Evaluated</span>'}</td>
                </tr>
            `;
        })
        .join("");

    const bm = meta.benchmarks || {};
    document.getElementById("modelBenchmarksNote").innerHTML = `
        <strong>High-Performer Benchmarks (Training Split, CGPA &ge; ${bm.cgpa_cutoff}):</strong>
        Attendance ${bm.attendance_percentage}% | Internal Marks ${bm.internal_marks} | Study Hours ${bm.study_hours} hrs/day
        <br><em>Selection Rule:</em> ${EduUtils.escapeHtml(meta.selection_criterion || "")}
    `;

    const fi = meta.feature_importance || {};
    const labelsMap = {
        previous_cgpa: "Previous CGPA",
        internal_marks: "Internal Marks",
        attendance_percentage: "Attendance %",
        previous_performance: "Prev Performance",
        study_hours: "Daily Study Hours",
    };
    const entries = Object.entries(fi).sort((a, b) => b[1] - a[1]);
    featureImportanceChart = EduUtils.upsertChart(featureImportanceChart, "featureImportanceChart", {
        type: "bar",
        data: {
            labels: entries.map(([k]) => labelsMap[k] || k),
            datasets: [
                {
                    label: "Normalized Importance",
                    data: entries.map(([, v]) => Number((v * 100).toFixed(1))),
                    backgroundColor: "#2563eb",
                    borderRadius: 6,
                },
            ],
        },
        options: {
            indexAxis: "y",
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                x: { min: 0, max: 100, title: { display: true, text: "Importance (%)" } },
            },
        },
    });
}

async function loadTeacherDashboard() {
    try {
        const res = await EduUtils.apiRequest("/api/teacher/overview");
        cachedStudents = res.analytics.students || [];
        renderOverview(res.analytics);
        renderStudentsTable();
        renderAtRiskTable(res.analytics.at_risk_students);
        renderModelInfo(res.model_metadata);
    } catch (err) {
        EduUtils.showAlert("teacherAlertBox", err.message, "danger");
    }
}

async function viewStudentDetails(studentId) {
    try {
        const res = await EduUtils.apiRequest(`/api/teacher/student/${encodeURIComponent(studentId)}`);
        const { student, latest_record, latest_prediction } = res.summary;
        document.getElementById("detailModalTitle").textContent = `${student.student_id} — ${student.student_name}`;

        let html = `
            <div class="row g-3 mb-3">
                <div class="col-md-4"><div class="border rounded p-2 bg-light"><small class="text-muted">Previous CGPA</small><div class="fw-bold">${latest_record ? latest_record.previous_cgpa : "--"}</div></div></div>
                <div class="col-md-4"><div class="border rounded p-2 bg-light"><small class="text-muted">Predicted CGPA</small><div class="fw-bold text-primary">${latest_prediction ? latest_prediction.predicted_cgpa : "--"}</div></div></div>
                <div class="col-md-4"><div class="border rounded p-2 bg-light"><small class="text-muted">Category</small><div>${latest_prediction ? EduUtils.renderCategoryBadge(latest_prediction.performance_category) : "--"}</div></div></div>
            </div>
        `;

        if (latest_prediction && latest_prediction.learning_gaps) {
            html += `<h6 class="fw-bold mt-3">Ranked Learning Gaps</h6><ul class="list-group mb-3">`;
            for (const g of latest_prediction.learning_gaps.ranked_gaps) {
                html += `
                    <li class="list-group-item d-flex justify-content-between align-items-center small">
                        <span><strong>#${g.rank} ${EduUtils.escapeHtml(g.label)}</strong>: Current ${g.current_value} vs Benchmark ${g.benchmark_value}</span>
                        <span class="badge ${g.relative_gap_pct > 0 ? "bg-warning text-dark" : "bg-success"}">${g.relative_gap_pct > 0 ? `Gap -${g.relative_gap_pct}%` : "On Target"}</span>
                    </li>
                `;
            }
            html += `</ul>`;
        }

        if (latest_prediction && latest_prediction.recommendations) {
            html += `<h6 class="fw-bold">Personalized Recommendations (Model Estimates)</h6><ul class="list-group">`;
            for (const r of latest_prediction.recommendations.recommendations) {
                html += `
                    <li class="list-group-item small">
                        <div class="d-flex justify-content-between fw-semibold">
                            <span>#${r.priority_rank} ${EduUtils.escapeHtml(r.title)}</span>
                            <span class="text-success">${r.estimated_delta_cgpa >= 0 ? "+" : ""}${r.estimated_delta_cgpa} CGPA</span>
                        </div>
                        <div class="text-muted mt-1">${EduUtils.escapeHtml(r.action_text)}</div>
                    </li>
                `;
            }
            html += `</ul>`;
        }

        document.getElementById("detailModalBody").innerHTML = html;
        new bootstrap.Modal(document.getElementById("studentDetailModal")).show();
    } catch (err) {
        EduUtils.showAlert("teacherAlertBox", err.message, "danger");
    }
}

function openAddStudentModal() {
    document.getElementById("modalMode").value = "create";
    document.getElementById("formModalTitle").textContent = "Add Student & Run ML Prediction";
    document.getElementById("teacherStudentForm").reset();
    document.getElementById("mStudentId").readOnly = false;
    document.getElementById("mDepartment").value = "CSE";
    document.getElementById("mSemester").value = "S7";
    new bootstrap.Modal(document.getElementById("studentFormModal")).show();
}

function openEditStudentModal(studentId) {
    const s = cachedStudents.find((item) => item.student_id === studentId);
    if (!s) return;
    document.getElementById("modalMode").value = "edit";
    document.getElementById("formModalTitle").textContent = `Edit Student: ${s.student_id}`;
    document.getElementById("mStudentId").value = s.student_id;
    document.getElementById("mStudentId").readOnly = true;
    document.getElementById("mStudentName").value = s.student_name;
    document.getElementById("mDepartment").value = s.department || "CSE";
    document.getElementById("mSemester").value = s.semester || "S7";
    document.getElementById("mPrevCgpa").value = s.previous_cgpa ?? "";
    document.getElementById("mAttendance").value = s.attendance_percentage ?? "";
    document.getElementById("mInternals").value = s.internal_marks ?? "";
    document.getElementById("mStudyHours").value = s.study_hours ?? "";
    document.getElementById("mPrevPerf").value = s.previous_performance || "Average";
    new bootstrap.Modal(document.getElementById("studentFormModal")).show();
}

async function deleteStudentRecord(studentId) {
    if (!confirm(`Delete student ${studentId} and all associated academic records and predictions?`)) return;
    try {
        await EduUtils.apiRequest(`/api/teacher/student/${encodeURIComponent(studentId)}`, { method: "DELETE" });
        EduUtils.showAlert("teacherAlertBox", `Student ${studentId} deleted from SQLite database.`, "success");
        await loadTeacherDashboard();
    } catch (err) {
        EduUtils.showAlert("teacherAlertBox", err.message, "danger");
    }
}

async function inspectUploadedDataset() {
    const fileInput = document.getElementById("csvFileInput");
    if (!fileInput.files || fileInput.files.length === 0) {
        EduUtils.showAlert("teacherAlertBox", "Please choose a CSV file first.", "warning");
        return;
    }

    const formData = new FormData();
    formData.append("file", fileInput.files[0]);

    try {
        EduUtils.showAlert("teacherAlertBox", "");
        const res = await EduUtils.apiRequest("/api/teacher/dataset/inspect", {
            method: "POST",
            body: formData,
        });

        uploadedCsvFilename = res.filename;
        document.getElementById("columnMappingPanel").classList.remove("d-none");
        document.getElementById("csvInspectSummary").textContent =
            `File '${res.filename}' loaded (${res.row_count} rows, ${res.columns.length} columns). Select column mappings below:`;

        const optionsHtml = [`<option value="">-- Select column --</option>`]
            .concat(res.columns.map((c) => `<option value="${EduUtils.escapeHtml(c)}">${EduUtils.escapeHtml(c)}</option>`))
            .join("");

        document.querySelectorAll(".map-select").forEach((sel) => {
            sel.innerHTML = optionsHtml;
            const suggested = res.suggested_mapping[sel.dataset.feature];
            if (suggested) sel.value = suggested;
        });

        const targetSel = document.getElementById("targetColumnSelect");
        targetSel.innerHTML = optionsHtml;
        if (res.suggested_mapping.target_cgpa) {
            targetSel.value = res.suggested_mapping.target_cgpa;
        }

        // Render CSV preview table
        const previewTable = document.getElementById("csvPreviewTable");
        const headers = res.columns.map((c) => `<th>${EduUtils.escapeHtml(c)}</th>`).join("");
        const rows = res.preview
            .map((r) => `<tr>${res.columns.map((c) => `<td>${EduUtils.escapeHtml(r[c])}</td>`).join("")}</tr>`)
            .join("");
        previewTable.innerHTML = `<thead><tr>${headers}</tr></thead><tbody>${rows}</tbody>`;
    } catch (err) {
        EduUtils.showAlert("teacherAlertBox", err.message, "danger");
    }
}

async function trainMappedDataset() {
    if (!uploadedCsvFilename) return;
    const mapping = {};
    document.querySelectorAll(".map-select").forEach((sel) => {
        mapping[sel.dataset.feature] = sel.value;
    });
    const targetCol = document.getElementById("targetColumnSelect").value;

    const btn = document.getElementById("btnTrainMapped");
    btn.disabled = true;
    btn.textContent = "Training RF & XGBoost...";
    try {
        EduUtils.showAlert("teacherAlertBox", "");
        const res = await EduUtils.apiRequest("/api/teacher/dataset/train", {
            method: "POST",
            body: JSON.stringify({
                filename: uploadedCsvFilename,
                column_mapping: mapping,
                target_column: targetCol,
            }),
        });
        EduUtils.showAlert(
            "teacherAlertBox",
            `Models retrained on '${uploadedCsvFilename}'. Selected Model: ${res.model_metadata.selected_model}.`,
            "success"
        );
        await loadTeacherDashboard();
    } catch (err) {
        EduUtils.showAlert("teacherAlertBox", err.message, "danger");
    } finally {
        btn.disabled = false;
        btn.textContent = "Train & Compare RF vs XGBoost";
    }
}

async function resetDemoDataset() {
    try {
        const res = await EduUtils.apiRequest("/api/teacher/dataset/reset-demo", { method: "POST" });
        EduUtils.showAlert(
            "teacherAlertBox",
            `Reverted to Synthetic Demonstration Dataset (${res.model_metadata.selected_model}).`,
            "info"
        );
        await loadTeacherDashboard();
    } catch (err) {
        EduUtils.showAlert("teacherAlertBox", err.message, "danger");
    }
}

document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("studentSearchInput").addEventListener("input", renderStudentsTable);
    document.getElementById("categoryFilterSelect").addEventListener("change", renderStudentsTable);

    document.getElementById("teacherStudentForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        const mode = document.getElementById("modalMode").value;
        const sid = document.getElementById("mStudentId").value.trim();
        const payload = {
            student_id: sid,
            student_name: document.getElementById("mStudentName").value.trim(),
            department: document.getElementById("mDepartment").value.trim(),
            semester: document.getElementById("mSemester").value.trim(),
            previous_cgpa: document.getElementById("mPrevCgpa").value,
            attendance_percentage: document.getElementById("mAttendance").value,
            internal_marks: document.getElementById("mInternals").value,
            study_hours: document.getElementById("mStudyHours").value,
            previous_performance: document.getElementById("mPrevPerf").value,
        };

        try {
            if (mode === "edit") {
                await EduUtils.apiRequest(`/api/teacher/student/${encodeURIComponent(sid)}`, {
                    method: "PUT",
                    body: JSON.stringify(payload),
                });
                EduUtils.showAlert("teacherAlertBox", `Updated record and prediction for ${sid}.`, "success");
            } else {
                await EduUtils.apiRequest("/api/teacher/student", {
                    method: "POST",
                    body: JSON.stringify(payload),
                });
                EduUtils.showAlert("teacherAlertBox", `Added student ${sid} and generated ML prediction.`, "success");
            }
            bootstrap.Modal.getInstance(document.getElementById("studentFormModal")).hide();
            await loadTeacherDashboard();
        } catch (err) {
            EduUtils.showAlert("teacherAlertBox", err.message, "danger");
        }
    });

    loadTeacherDashboard();
});
