/**
 * Centralized API Configuration & HTTP Client for Project DNA.
 * Uses relative paths so frontend & FastAPI share the same origin locally and on Railway.
 */
(function (global) {
    const API_BASE_URL = "";
    const TOKEN_STORAGE_KEY = "project_dna_access_token";

    let unauthorizedHandler = null;

    function getToken() {
        return (
            localStorage.getItem(TOKEN_STORAGE_KEY) ||
            sessionStorage.getItem(TOKEN_STORAGE_KEY) ||
            ""
        );
    }

    function setToken(token, remember = true) {
        localStorage.removeItem(TOKEN_STORAGE_KEY);
        sessionStorage.removeItem(TOKEN_STORAGE_KEY);
        if (token) {
            (remember ? localStorage : sessionStorage).setItem(TOKEN_STORAGE_KEY, token);
        }
    }

    function onUnauthorized(handler) {
        unauthorizedHandler = handler;
    }

    async function request(path, options = {}) {
        const headers = new Headers(options.headers || {});
        const token = getToken();
        if (token) {
            headers.set("Authorization", `Bearer ${token}`);
        }
        if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
            headers.set("Content-Type", "application/json");
        }

        let response;
        try {
            response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers });
        } catch {
            throw new Error("Unable to reach the server. Please check your connection.");
        }

        if (response.status === 204) {
            return null;
        }

        let payload = null;
        try {
            payload = await response.json();
        } catch {
            payload = null;
        }

        if (!response.ok) {
            if (response.status === 401 && token && typeof unauthorizedHandler === "function") {
                setToken("");
                unauthorizedHandler("Your session expired. Please sign in again.");
            }
            const message =
                typeof payload?.detail === "string"
                    ? payload.detail
                    : `Request failed with status ${response.status}`;
            const err = new Error(message);
            err.status = response.status;
            throw err;
        }

        return payload;
    }

    global.ProjectDNA_API = {
        getToken,
        setToken,
        onUnauthorized,
        // Auth & Profile
        login: (data) => request("/auth/login", { method: "POST", body: JSON.stringify(data) }),
        register: (data) => request("/auth/register", { method: "POST", body: JSON.stringify(data) }),
        getMe: () => request("/auth/me"),
        updateMe: (data) => request("/auth/me", { method: "PATCH", body: JSON.stringify(data) }),
        forgotPassword: (email) =>
            request("/auth/forgot-password", { method: "POST", body: JSON.stringify({ email }) }),

        // Users (Admin)
        listUsers: (q = "") => request(`/users?q=${encodeURIComponent(q)}`),

        // Categories
        listCategories: () => request("/categories"),
        createCategory: (data) =>
            request("/categories", { method: "POST", body: JSON.stringify(data) }),

        // Components
        listComponents: (params = {}) => {
            const qs = new URLSearchParams();
            if (params.q) qs.set("q", params.q);
            if (params.category && params.category !== "all") qs.set("category", params.category);
            if (params.availability && params.availability !== "all") {
                qs.set("availability", params.availability);
            }
            const suffix = qs.toString() ? `?${qs.toString()}` : "";
            return request(`/components${suffix}`);
        },
        getComponent: (id) => request(`/components/${id}`),
        createComponent: (formData) =>
            request("/components", { method: "POST", body: formData }),
        updateComponent: (id, formData) =>
            request(`/components/${id}`, { method: "PUT", body: formData }),
        deleteComponent: (id) =>
            request(`/components/${id}`, { method: "DELETE" }),

        // Borrow Requests
        createBorrowRequest: (data) =>
            request("/borrow-requests", { method: "POST", body: JSON.stringify(data) }),
        listMyRequests: () => request("/borrow-requests/my"),
        listAllRequests: () => request("/borrow-requests"),
        approveRequest: (id) => request(`/borrow-requests/${id}/approve`, { method: "PUT" }),
        rejectRequest: (id) => request(`/borrow-requests/${id}/reject`, { method: "PUT" }),
        issueRequest: (id) => request(`/borrow-requests/${id}/issue`, { method: "PUT" }),
        returnRequest: (id) => request(`/borrow-requests/${id}/return`, { method: "PUT" }),
        cancelRequest: (id) => request(`/borrow-requests/${id}/cancel`, { method: "PUT" }),

        // Usage History & Dashboard
        getMyHistory: () => request("/history/my"),
        getAllHistory: () => request("/history"),
        getComponentHistory: (id) => request(`/components/${id}/history`),
        getStudentDashboard: () => request("/student/dashboard"),
        getAdminDashboard: () => request("/admin/dashboard"),

        // Notifications
        listNotifications: () => request("/notifications"),
        markNotificationRead: (id) =>
            request(`/notifications/${id}/read`, { method: "PATCH" }),

        // Smart Component Finder
        analyzeComponent: (formData) =>
            request("/api/smart-finder/analyze", { method: "POST", body: formData }),
    };
})(window);
