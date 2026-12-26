/* Shared frontend helpers for EDUPREDICT */

const EduUtils = {
    categoryBadgeClass(category) {
        switch ((category || "").toLowerCase()) {
            case "excellent":
                return "badge-cat-excellent";
            case "good":
                return "badge-cat-good";
            case "average":
                return "badge-cat-average";
            case "at risk":
                return "badge-cat-at-risk";
            default:
                return "bg-secondary text-white";
        }
    },

    renderCategoryBadge(category) {
        const cls = this.categoryBadgeClass(category);
        return `<span class="badge rounded-pill px-3 py-1 fw-semibold ${cls}">${this.escapeHtml(category || "N/A")}</span>`;
    },

    escapeHtml(value) {
        if (value === null || value === undefined) return "";
        return String(value)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    },

    async apiRequest(url, options = {}) {
        const fetchOpts = { ...options };
        if (!(fetchOpts.body instanceof FormData)) {
            fetchOpts.headers = {
                "Content-Type": "application/json",
                ...(options.headers || {}),
            };
        }
        const response = await fetch(url, fetchOpts);
        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
            throw new Error(data.error || `Request failed (${response.status})`);
        }
        return data;
    },

    showAlert(containerId, message, type = "danger") {
        const el = document.getElementById(containerId);
        if (!el) return;
        if (!message) {
            el.innerHTML = "";
            return;
        }
        el.innerHTML = `
            <div class="alert alert-${type} alert-dismissible fade show mb-3" role="alert">
                ${this.escapeHtml(message)}
                <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
            </div>
        `;
    },

    upsertChart(instanceRef, canvasId, config) {
        if (instanceRef) {
            instanceRef.destroy();
        }
        const canvas = document.getElementById(canvasId);
        if (!canvas) return null;
        return new Chart(canvas.getContext("2d"), config);
    },
};
