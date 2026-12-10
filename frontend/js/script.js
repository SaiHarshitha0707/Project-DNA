const $ = (selector) => document.querySelector(selector);
const API = window.ProjectDNA_API;

let activeRole = "student";
let currentPage = "dashboard";
let selectedComponent = null;
let editingComponentId = null;

let profileData = {
    name: "",
    email: "",
    member_code: "",
    department: "",
    year_of_study: "",
    role: "student",
};

let categories = [];
let components = [];
let requestsList = [];
let usageRecords = [];
let notices = [];
let usersList = [];
let dashboardStats = {
    component_types: 0,
    total_units: 0,
    available_units: 0,
    total_requests: 0,
    pending_requests: 0,
    approved_requests: 0,
    issued_requests: 0,
    returned_requests: 0,
    active_projects: 0,
};

const studentNav = [
    ["dashboard", "Dashboard"],
    ["explore", "Explore Components"],
    ["smartFinder", "Smart Component Finder"],
    ["requests", "My Requests"],
    ["history", "Usage History"],
    ["notifications", "Notifications"],
    ["profile", "My Profile"],
];

const adminNav = [
    ["adminDashboard", "Dashboard"],
    ["manageComponents", "Manage Components"],
    ["manageRequests", "Borrowing Requests"],
    ["adminHistory", "Usage History"],
    ["manageUsers", "Manage Users"],
    ["notifications", "Notifications"],
    ["profile", "Profile"],
];

function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"]/g, (ch) => (
        { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch]
    ));
}

function toast(message) {
    const element = $("#toast");
    if (!element) return;
    element.textContent = message;
    element.classList.add("show");
    setTimeout(() => element.classList.remove("show"), 2600);
}

function clearSession(message = "") {
    API.setToken("");
    activeRole = "student";
    currentPage = "dashboard";
    components = [];
    requestsList = [];
    usageRecords = [];
    notices = [];
    usersList = [];

    $("#app").classList.add("hidden");
    $("#loginPage").classList.remove("hidden");
    $("#loginForm").classList.remove("hidden");
    $("#registerForm").classList.add("hidden");
    $("#loginForm").reset();
    $("#loginMessage").textContent = message;
    $("#userName").textContent = "Alex Kim";
    $(".avatar").textContent = "A";
}

API.onUnauthorized((msg) => clearSession(msg));

function applyUserSession(user) {
    profileData = user;
    activeRole = user.role;
    $("#userName").textContent = user.name;
    $(".avatar").textContent = (user.name || "U").charAt(0).toUpperCase();
    $("#loginPage").classList.add("hidden");
    $("#app").classList.remove("hidden");
}

async function refreshAppData() {
    const isAdmin = activeRole === "admin";
    const calls = [
        API.listCategories(),
        API.listComponents(),
        isAdmin ? API.getAdminDashboard() : API.getStudentDashboard(),
        isAdmin ? API.listAllRequests() : API.listMyRequests(),
        isAdmin ? API.getAllHistory() : API.getMyHistory(),
        API.listNotifications(),
    ];
    if (isAdmin) {
        calls.push(API.listUsers());
    }

    const [cats, comps, stats, reqs, hist, notifs, users] = await Promise.all(calls);
    categories = cats || [];
    components = comps || [];
    dashboardStats = stats || dashboardStats;
    requestsList = reqs || [];
    usageRecords = hist || [];
    notices = notifs || [];
    if (users) usersList = users;

    if (!selectedComponent && components.length) {
        selectedComponent = components[0].id;
    }
}

// ---------- AUTH EVENTS ----------

$("#loginForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const email = $("#email").value.trim();
    const password = $("#password").value;
    const expectedRole = $("#userRole")?.value || "student";
    const remember = Boolean($(".remember input")?.checked);
    const msgEl = $("#loginMessage");
    const submitBtn = $("#loginForm button[type='submit']");
    msgEl.textContent = "";

    if (!email || password.length < 4) {
        msgEl.textContent = "Enter a valid email and password of at least 4 characters.";
        return;
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "Signing in…";
    try {
        const res = await API.login({ email, password, expected_role: expectedRole });
        API.setToken(res.access_token, remember);
        applyUserSession(res.user);
        await refreshAppData();
        go(res.user.role === "admin" ? "adminDashboard" : "dashboard");
    } catch (err) {
        msgEl.textContent = err.message;
    } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = "Sign In →";
    }
});

$("#registerForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const msgEl = $("#registerMessage");
    const submitBtn = $("#registerSubmitBtn");
    msgEl.textContent = "";

    const payload = {
        name: $("#regName").value.trim(),
        email: $("#regEmail").value.trim(),
        department: $("#regDepartment").value.trim(),
        year_of_study: $("#regYear").value.trim(),
        password: $("#regPassword").value,
    };

    submitBtn.disabled = true;
    submitBtn.textContent = "Creating account…";
    try {
        const res = await API.register(payload);
        API.setToken(res.access_token, true);
        applyUserSession(res.user);
        await refreshAppData();
        toast("Account created successfully!");
        go("dashboard");
    } catch (err) {
        msgEl.textContent = err.message;
    } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = "Create Account →";
    }
});

$("#togglePassword").addEventListener("click", function () {
    const password = $("#password");
    if (password.type === "password") {
        password.type = "text";
        this.textContent = "Hide";
    } else {
        password.type = "password";
        this.textContent = "Show";
    }
});

$("#forgotPassword").addEventListener("click", async () => {
    const email = $("#email").value.trim();
    if (!email) {
        toast("Enter your college email first, then click Forgot password.");
        return;
    }
    try {
        const res = await API.forgotPassword(email);
        toast(res.message);
    } catch (err) {
        toast(err.message);
    }
});

$("#createAccount").addEventListener("click", () => {
    $("#loginForm").classList.add("hidden");
    $("#registerForm").classList.remove("hidden");
    $("#registerMessage").textContent = "";
});

$("#backToLogin").addEventListener("click", () => {
    $("#registerForm").classList.add("hidden");
    $("#loginForm").classList.remove("hidden");
    $("#loginMessage").textContent = "";
});

$("#logoutBtn").addEventListener("click", () => clearSession(""));

// ---------- NAVIGATION & SHARED UI ----------

function setNavigation() {
    const nav = $("#mainNav");
    if (!nav) return;
    const links = activeRole === "admin" ? adminNav : studentNav;
    nav.innerHTML = links
        .map(([page, label]) =>
            `<button data-page="${page}" class="nav-link ${currentPage === page ? "active" : ""}">${label}</button>`
        )
        .join("");
}

function go(page) {
    currentPage = page;
    setNavigation();
    render();
    window.scrollTo({ top: 0, behavior: "smooth" });
}

function pageHead(title, description) {
    const sub = activeRole === "admin" ? "LAB MANAGEMENT" : "COMPONENT LIBRARY";
    return `
        <div class="page-head">
            <div>
                <span class="eyebrow">PROJECT DNA / ${sub}</span>
                <h2>${escapeHtml(title)}</h2>
                <p>${escapeHtml(description)}</p>
            </div>
        </div>
    `;
}

function statusPill(status) {
    const cls = String(status).toLowerCase().replace(/\s+/g, "-");
    return `<span class="status status-${cls}">${escapeHtml(status)}</span>`;
}

function quickAction(icon, title, description, page) {
    return `
        <div class="quick-action" data-page="${page}">
            <span class="quick-icon">${icon}</span>
            <div>
                <strong>${escapeHtml(title)}</strong>
                <small>${escapeHtml(description)}</small>
            </div>
        </div>
    `;
}

function componentArt(component) {
    return `
        <div class="component-art">
            <span class="part-label">COMPONENT / ${component.id}</span>
            <img
                src="${escapeHtml(component.image_url)}"
                alt="${escapeHtml(component.component_name)}"
                loading="lazy"
                onerror="this.onerror=null; this.src='https://placehold.co/400x300/f0f4ee/17613f?text=Component+Photo';"
            />
        </div>
    `;
}

function componentCard(component) {
    const inStock = component.available_quantity > 0;
    return `
        <article class="component-card">
            ${componentArt(component)}
            <div class="component-info">
                <h3>${escapeHtml(component.component_name)}</h3>
                <p>${escapeHtml(component.category_name)} · ${component.available_quantity} available</p>
                ${statusPill(inStock ? "Available" : "Out of Stock")}
                <div class="component-actions">
                    <button data-open="${component.id}">View Details →</button>
                    <button data-borrow="${component.id}" ${inStock ? "" : "disabled"}>
                        ${inStock ? "+ Request" : "Unavailable"}
                    </button>
                </div>
            </div>
        </article>
    `;
}

function usageTable(items) {
    if (!items.length) {
        return `<div class="table-wrap"><table class="data-table"><tbody><tr><td colspan="4">No usage history recorded yet.</td></tr></tbody></table></div>`;
    }
    return `
        <div class="table-wrap">
            <table class="data-table">
                <thead>
                    <tr>
                        <th>COMPONENT</th>
                        <th>PROJECT</th>
                        <th>DATE</th>
                        <th>STATUS</th>
                    </tr>
                </thead>
                <tbody>
                    ${items.map((item) => `
                        <tr>
                            <td>
                                <div class="table-component">
                                    <img
                                        class="mini-photo"
                                        src="${escapeHtml(item.component_image)}"
                                        alt="${escapeHtml(item.component_name)}"
                                        loading="lazy"
                                        onerror="this.onerror=null; this.src='https://placehold.co/60x60/f0f4ee/17613f?text=Part';"
                                    />
                                    <strong>${escapeHtml(item.component_name)}</strong>
                                </div>
                            </td>
                            <td>${escapeHtml(item.project)}</td>
                            <td>${escapeHtml(item.returned_at || item.borrowed_at)}</td>
                            <td>${statusPill(item.status)}</td>
                        </tr>
                    `).join("")}
                </tbody>
            </table>
        </div>
    `;
}

// ---------- STUDENT PAGES ----------

function dashboard() {
    const firstName = (profileData.name || "there").split(" ")[0];
    return `
        ${pageHead(`Welcome back, ${firstName}.`, "Your ideas need the right components to get started.")}

        <div class="toolbar">
            <input id="dashboardSearch" placeholder="Search for your next component">
            <button class="primary-btn" id="dashboardSearchButton">Search →</button>
        </div>

        <div class="stats">
            <div class="stat">
                <span class="label">Total Components</span>
                <strong>${String(dashboardStats.component_types).padStart(2, "0")}</strong>
                <small>Across ${categories.length} categories</small>
            </div>
            <div class="stat">
                <span class="label">Available Units</span>
                <strong>${String(dashboardStats.available_units).padStart(2, "0")}</strong>
                <small>Ready for your next build</small>
            </div>
            <div class="stat">
                <span class="label">Currently Borrowed</span>
                <strong>${String(dashboardStats.approved_requests + dashboardStats.issued_requests).padStart(2, "0")}</strong>
                <small>Across ${dashboardStats.active_projects} project(s)</small>
            </div>
            <div class="stat">
                <span class="label">Pending Requests</span>
                <strong>${String(dashboardStats.pending_requests).padStart(2, "0")}</strong>
                <small>Awaiting approval</small>
            </div>
        </div>

        <div class="dashboard-grid">
            <section>
                <div class="section-title">
                    <h3>Recently Added Components</h3>
                    <button data-page="explore">Explore all →</button>
                </div>
                <div class="component-grid">
                    ${components.slice(0, 3).map(componentCard).join("") || `<p class="muted">No components registered yet.</p>`}
                </div>

                <div class="section-title">
                    <h3>Recently Used Components</h3>
                    <button data-page="history">View history →</button>
                </div>
                ${usageTable(usageRecords.slice(0, 4))}
            </section>

            <aside class="side-card">
                <h3>Quick Actions</h3>
                ${quickAction("▦", "Explore components", "Find the right part for your idea", "explore")}
                ${quickAction("↗", "Request to borrow", "Make a component request", "requests")}
                ${quickAction("◷", "Track my borrowing", "See what is being used", "requests")}
                ${quickAction("↻", "Usage history", "View your previous projects", "history")}
            </aside>
        </div>

        <div class="notice">
            <strong>✳ Every build leaves a story.</strong>
            <span>Keep your component history up to date.</span>
        </div>
    `;
}

function explore() {
    return `
        ${pageHead("Explore Components", "Find the right component for your next project.")}
        <div class="toolbar">
            <input id="componentSearch" placeholder="Search by component name or type">
            <select id="categoryFilter">
                <option value="all">All Categories</option>
                ${categories.map((cat) => `<option value="${escapeHtml(cat.category_name)}">${escapeHtml(cat.category_name)}</option>`).join("")}
            </select>
        </div>
        <div class="component-grid" id="catalog">
            ${components.length ? components.map(componentCard).join("") : `<div class="empty-state"><h3>No components available</h3><p>Check back soon or ask lab staff to add inventory.</p></div>`}
        </div>
        <div class="notice">
            <strong>✳ Request a component and build something amazing.</strong>
            <button data-page="requests">View my requests →</button>
        </div>
    `;
}

function detail() {
    const component = components.find((item) => item.id === selectedComponent);
    if (!component) {
        return `
            ${pageHead("Component not found", "Please return to the component library.")}
            <button class="primary-btn" data-page="explore">Back to Components</button>
        `;
    }

    const inStock = component.available_quantity > 0;
    const compHistory = usageRecords.filter((u) => u.component_id === component.id);

    return `
        ${pageHead("Component Details", "Explore specifications and availability.")}
        <div class="detail-layout">
            <div class="detail-art">${componentArt(component)}</div>
            <div class="detail-copy">
                ${statusPill(inStock ? "Available" : "Out of Stock")}
                <h2>${escapeHtml(component.component_name)}</h2>
                <p class="muted">${escapeHtml(component.description)}</p>
                <div class="spec-row"><span>Category</span><strong>${escapeHtml(component.category_name)}</strong></div>
                <div class="spec-row"><span>Available quantity</span><strong>${component.available_quantity} of ${component.total_quantity} units</strong></div>
                <div class="spec-row"><span>Lab location</span><strong>${escapeHtml(component.location)}</strong></div>
                <div class="spec-row"><span>Condition</span><strong>${escapeHtml(component.condition || "Good")}</strong></div>
                <div class="spec-row"><span>Typical use</span><strong>${escapeHtml(component.typical_project || "General lab build")}</strong></div>
                <button class="primary-btn full" data-borrow="${component.id}" ${inStock ? "" : "disabled"}>
                    ${inStock ? "Request to Borrow →" : "Currently Out of Stock"}
                </button>
                <p class="muted">Your request will be sent to the library administrator for approval.</p>
            </div>
        </div>
        <div class="section-title">
            <h3>Recent Usage History</h3>
            <button data-page="history">View all →</button>
        </div>
        <div id="detailHistoryWrap">${usageTable(compHistory)}</div>
    `;
}

function requestsPage() {
    const pending = requestsList.filter((r) => r.request_status === "Pending").length;
    const approved = requestsList.filter((r) => r.request_status === "Approved").length;
    const issued = requestsList.filter((r) => r.request_status === "Issued").length;
    const returned = requestsList.filter((r) => r.request_status === "Returned").length;

    return `
        ${pageHead("My Requests", "Track your component requests and borrowing activity.")}
        <div class="stats">
            <div class="stat"><span class="label">Pending Approval</span><strong>${String(pending).padStart(2, "0")}</strong></div>
            <div class="stat"><span class="label">Approved / Ready</span><strong>${String(approved).padStart(2, "0")}</strong></div>
            <div class="stat"><span class="label">Picked Up / Issued</span><strong>${String(issued).padStart(2, "0")}</strong></div>
            <div class="stat"><span class="label">Returned</span><strong>${String(returned).padStart(2, "0")}</strong></div>
        </div>
        <div class="table-wrap">
            <table class="data-table">
                <thead>
                    <tr>
                        <th>COMPONENT</th>
                        <th>PROJECT</th>
                        <th>REQUEST DATE</th>
                        <th>STATUS</th>
                        <th>ACTION</th>
                    </tr>
                </thead>
                <tbody>
                    ${requestsList.length === 0 ? `
                        <tr><td colspan="5">No requests yet. Explore components to request one.</td></tr>
                    ` : requestsList.map((req) => `
                        <tr>
                            <td>
                                <div class="table-component">
                                    <img
                                        class="mini-photo"
                                        src="${escapeHtml(req.component_image)}"
                                        alt="${escapeHtml(req.component_name)}"
                                        loading="lazy"
                                        onerror="this.onerror=null; this.src='https://placehold.co/60x60/f0f4ee/17613f?text=Part';"
                                    />
                                    <strong>${escapeHtml(req.component_name)} (×${req.quantity})</strong>
                                </div>
                            </td>
                            <td>${escapeHtml(req.project)}</td>
                            <td>${escapeHtml(req.requested_at)}</td>
                            <td>${statusPill(req.request_status)}</td>
                            <td>
                                ${req.request_status === "Pending"
                                    ? `<button class="small-btn danger-btn" data-cancel-request="${req.id}">Cancel</button>`
                                    : `<span class="muted">Due ${escapeHtml(req.due_date)}</span>`}
                            </td>
                        </tr>
                    `).join("")}
                </tbody>
            </table>
        </div>
        <div class="notice">
            <strong>✳ Your borrowing history stays with you.</strong>
            <button data-page="history">View Usage History →</button>
        </div>
    `;
}

function historyPage() {
    return `
        ${pageHead("Usage History", "A record of what you've built, borrowed, and brought back.")}
        <div class="toolbar">
            <input id="historySearch" placeholder="Search components or projects">
            <select id="historyFilter">
                <option value="all">All Return Statuses</option>
                <option value="Returned">Returned</option>
                <option value="Borrowed">Borrowed</option>
            </select>
        </div>
        <div id="historyTable">${usageTable(usageRecords)}</div>
        <div class="notice">
            <strong>✳ Every build leaves a story.</strong>
            <span>Your past projects inspire the next one.</span>
        </div>
    `;
}

// ---------- SMART COMPONENT FINDER ----------

function smartFinderPage() {
    return `
        ${pageHead("Smart Component Finder", "Search our lab database by component name. AI image recognition is currently under development.")}
        <section class="finder-panel finder-panel-new">
            <div class="finder-icon">✳</div>
            <h3>What component do you want to know about?</h3>
            <p class="muted">Enter a component name to retrieve verified details from the lab catalog. (AI image identification is currently unavailable while our dataset is being built.)</p>
            <label class="finder-label" for="finderComponentName">Component name</label>
            <input id="finderComponentName" class="finder-name-input" type="text" placeholder="e.g. Arduino Uno, Ultrasonic sensor, Servo motor">
            <div class="finder-or"><span>OR</span></div>
            <div class="finder-upload" id="finderDropArea">
                <input id="finderImageInput" type="file" accept="image/*" hidden>
                <div id="finderImagePlaceholder">
                    <span class="upload-symbol">↑</span>
                    <strong>Upload component image</strong>
                    <small>Preview only — AI image recognition is under development</small>
                </div>
                <img id="finderImagePreview" class="finder-image-preview" alt="Selected component preview" hidden>
                <button type="button" class="text-btn" id="removeFinderImage" hidden>Remove image</button>
            </div>
            <div class="finder-actions">
                <button class="primary-btn" id="analyzeComponent">✦ Search Component</button>
                <span class="muted small">Database lookup active · AI model under development.</span>
            </div>
            <p class="finder-error" id="finderError" role="alert" hidden></p>
        </section>
        <section id="finderResults" class="finder-results" aria-live="polite">
            <div class="empty-state">
                <span>✧</span>
                <h3>Your component information will appear here</h3>
                <p>Enter a component name to look up details and lab availability.</p>
            </div>
        </section>
    `;
}

function renderFinderResult(result, sourceImage) {
    const applications = Array.isArray(result.applications) ? result.applications : [];
    const projects = Array.isArray(result.project_ideas) ? result.project_ideas : [];
    const image = result.image_url || sourceImage;

    return `
        <article class="finder-result-card">
            <div class="finder-result-top">
                ${image ? `<img src="${escapeHtml(image)}" alt="Component">` : `<div class="finder-result-placeholder">✳</div>`}
                <div>
                    <span class="eyebrow">LAB DATABASE RESULT</span>
                    <h3>${escapeHtml(result.name)}</h3>
                    <span class="finder-category">${escapeHtml(result.category)}</span>
                </div>
            </div>
            <div class="finder-result-section">
                <h4>About this component</h4>
                <p>${escapeHtml(result.description)}</p>
            </div>
            <div class="finder-result-columns">
                <section class="finder-result-section">
                    <h4>Lab details & uses</h4>
                    <ul>${applications.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>
                </section>
                <section class="finder-result-section">
                    <h4>Project ideas</h4>
                    <ol>${projects.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ol>
                </section>
            </div>
            ${result.notes ? `<p class="finder-note">${escapeHtml(result.notes)}</p>` : ""}
            ${result.matched_component_id ? `<div style="margin-top:14px;"><button class="primary-btn" data-open="${result.matched_component_id}">View in Component Library →</button></div>` : ""}
        </article>
    `;
}

async function analyzeFinderComponent() {
    const name = $("#finderComponentName")?.value.trim() || "";
    const file = $("#finderImageInput")?.files?.[0];
    const error = $("#finderError");
    const results = $("#finderResults");
    const button = $("#analyzeComponent");

    if (error) {
        error.hidden = true;
        error.textContent = "";
    }
    if (!name && !file) {
        if (error) {
            error.textContent = "Enter a component name or select an image.";
            error.hidden = false;
        }
        return;
    }

    button.disabled = true;
    button.textContent = "Searching…";
    results.innerHTML = `<div class="empty-state"><h3>Searching lab database…</h3><p>Checking Project DNA inventory.</p></div>`;

    let preview = "";
    if (file) {
        preview = await new Promise((resolve) => {
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result);
            reader.onerror = () => resolve("");
            reader.readAsDataURL(file);
        });
    }

    try {
        const form = new FormData();
        if (name) form.append("component_name", name);
        if (file) form.append("image", file);
        const result = await API.analyzeComponent(form);
        results.innerHTML = renderFinderResult(result, preview);
        wirePage();
    } catch (err) {
        results.innerHTML = `<div class="finder-connection-message"><strong>Smart Component Finder Notice</strong><p>${escapeHtml(err.message)}</p></div>`;
    } finally {
        button.disabled = false;
        button.textContent = "✦ Search Component";
    }
}

// ---------- SHARED PROFILE & NOTIFICATIONS ----------

function profilePage() {
    return `
        ${pageHead("My Profile", "Manage your account information.")}
        <div class="profile-layout">
            <div class="profile-avatar-large">${escapeHtml((profileData.name || "U").charAt(0).toUpperCase())}</div>
            <form id="profileForm" class="form-card">
                <h3>Personal information</h3>
                <label>Full name<input id="profileName" value="${escapeHtml(profileData.name)}" required></label>
                <label>College email<input id="profileEmail" type="email" value="${escapeHtml(profileData.email)}" required></label>
                <label>${activeRole === "admin" ? "Staff ID" : "Student ID"}<input value="${escapeHtml(profileData.member_code)}" disabled></label>
                <label>Department<input id="profileDepartment" value="${escapeHtml(profileData.department)}"></label>
                ${activeRole === "student" ? `<label>Year of study<input id="profileYear" value="${escapeHtml(profileData.year_of_study || "")}"></label>` : ""}
                <button class="primary-btn" type="submit">Save Changes</button>
            </form>
        </div>
    `;
}

function notificationsPage() {
    return `
        ${pageHead("Notifications", "Updates about requests, returns and the component library.")}
        <div class="notification-list">
            ${notices.map((n) => `
                <article class="notification-item ${n.unread ? "unread" : ""}">
                    <span class="notification-dot"></span>
                    <div>
                        <strong>${escapeHtml(n.title)}</strong>
                        <p>${escapeHtml(n.detail)}</p>
                        <small>${escapeHtml(n.time)}</small>
                    </div>
                    <button class="text-btn" data-read="${n.id}" ${n.unread ? "" : "disabled"}>
                        ${n.unread ? "Mark read" : "Read"}
                    </button>
                </article>
            `).join("") || `<div class="empty-state">You're all caught up.</div>`}
        </div>
    `;
}

// ---------- ADMIN PAGES ----------

function adminDashboard() {
    return `
        ${pageHead("Lab Overview", "Manage the component library and keep student projects moving.")}
        <div class="stats">
            <div class="stat"><span class="label">Component Types</span><strong>${dashboardStats.component_types}</strong><small>Registered in inventory</small></div>
            <div class="stat"><span class="label">Available Units</span><strong>${dashboardStats.available_units}</strong><small>Across all components</small></div>
            <div class="stat"><span class="label">Borrowing Requests</span><strong>${dashboardStats.total_requests}</strong><small>All request statuses</small></div>
            <div class="stat"><span class="label">Pending Approval</span><strong>${dashboardStats.pending_requests}</strong><small>Needs your attention</small></div>
        </div>
        <div class="dashboard-grid">
            <section>
                <div class="section-title">
                    <h3>Recent borrowing requests</h3>
                    <button data-page="manageRequests">View all →</button>
                </div>
                <div class="table-wrap">
                    <table class="data-table">
                        <thead><tr><th>STUDENT</th><th>COMPONENT</th><th>PROJECT</th><th>STATUS</th></tr></thead>
                        <tbody>
                            ${requestsList.slice(0, 5).map((r) => `
                                <tr>
                                    <td><strong>${escapeHtml(r.student_name)}</strong><br><small>${escapeHtml(r.student_code)}</small></td>
                                    <td>${escapeHtml(r.component_name)}</td>
                                    <td>${escapeHtml(r.project)}</td>
                                    <td>${statusPill(r.request_status)}</td>
                                </tr>
                            `).join("") || `<tr><td colspan="4">No requests yet.</td></tr>`}
                        </tbody>
                    </table>
                </div>
            </section>
            <aside class="side-card">
                <h3>Quick actions</h3>
                ${quickAction("+", "Add a component", "Register a new inventory item", "addComponent")}
                ${quickAction("▤", "Manage inventory", "Update stock and locations", "manageComponents")}
                ${quickAction("✓", "Review requests", "Approve or reject requests", "manageRequests")}
            </aside>
        </div>
    `;
}

function manageComponentsPage() {
    return `
        ${pageHead("Manage Components", "Browse the inventory, view component photos, and update stock details.")}
        <div class="toolbar">
            <input id="adminComponentSearch" placeholder="Search by component name or ID">
            <select id="adminStockFilter">
                <option value="all">All availability</option>
                <option value="available">Available</option>
                <option value="out">Out of stock</option>
            </select>
            <button class="primary-btn" data-page="addComponent">+ Add Component</button>
        </div>
        <div class="inventory-grid" id="adminComponentRows">
            ${components.map((c) => `
                <article class="inventory-card" data-component-row="${c.id}">
                    <div class="inventory-photo-wrap">
                        <span class="inventory-number">COMPONENT / ${String(c.id).padStart(2, "0")}</span>
                        <img class="inventory-photo" src="${escapeHtml(c.image_url || "https://placehold.co/600x400?text=Component")}" alt="${escapeHtml(c.component_name)}" onerror="this.src='https://placehold.co/600x400?text=Image+Unavailable'">
                    </div>
                    <div class="inventory-card-body">
                        <h3>${escapeHtml(c.component_name)}</h3>
                        <p>${escapeHtml(c.category_name)} · ${c.available_quantity} available</p>
                        <span class="inventory-status ${c.available_quantity > 0 ? "in-stock" : "out-stock"}">${c.available_quantity > 0 ? "Available" : "Out of stock"}</span>
                        <div class="inventory-card-actions">
                            <span class="inventory-location">${escapeHtml(c.location || "Central Lab · Shelf A")}</span>
                            <div>
                                <button class="small-btn" data-edit-component="${c.id}">Edit</button>
                                <button class="small-btn danger-btn" data-delete-component="${c.id}">Remove</button>
                            </div>
                        </div>
                    </div>
                </article>
            `).join("")}
        </div>
    `;
}

function componentFormPage() {
    const c = components.find((x) => x.id === editingComponentId);
    const catNames = categories.length
        ? categories.map((cat) => cat.category_name)
        : ["Microcontroller", "Sensor", "Motor", "Prototyping", "Connection", "Single-board computer", "Power Supply"];

    return `
        ${pageHead(c ? "Edit Component" : "Add Component", "Keep the inventory information accurate and easy to find.")}
        <form id="componentForm" class="form-card wide-form">
            <div class="form-grid">
                <label>Component name<input id="newName" value="${escapeHtml(c?.component_name || "")}" required></label>
                <label>Category
                    <select id="newType">
                        ${catNames.map((name) => `<option ${c?.category_name === name ? "selected" : ""}>${escapeHtml(name)}</option>`).join("")}
                    </select>
                </label>
                <label>Available quantity<input id="newStock" type="number" min="0" value="${c?.available_quantity ?? 1}" required></label>
                <label>Storage location<input id="newLocation" value="${escapeHtml(c?.location || "Central Lab · Shelf A")}"></label>
                <div class="full-field image-upload-field">
                    <label for="newImageFile">Component image</label>
                    <div class="image-upload-layout">
                        <div class="image-preview-box">
                            <img id="componentImagePreview" src="${escapeHtml(c?.image_url || "https://placehold.co/500x350?text=Component+Preview")}" alt="Component image preview">
                        </div>
                        <div class="image-upload-controls">
                            <input id="newImageFile" type="file" accept="image/*">
                            <small>Choose a photo from your device (JPG, PNG, WEBP). Uploaded files are saved permanently in Supabase Storage.</small>
                            <label class="image-url-label">Or paste an image URL
                                <input id="newImage" type="url" value="${escapeHtml(c?.image_url || "")}" placeholder="https://...">
                            </label>
                        </div>
                    </div>
                </div>
                <label class="full-field">Description<textarea id="newDescription" rows="3">${escapeHtml(c?.description || "")}</textarea></label>
                <label class="full-field">Typical project use<input id="newProject" value="${escapeHtml(c?.typical_project || "")}"></label>
            </div>
            <div class="form-actions">
                <button type="button" class="secondary-btn" data-page="manageComponents">Cancel</button>
                <button class="primary-btn" type="submit" id="saveComponentBtn">Save Component</button>
            </div>
        </form>
    `;
}

function manageRequestsPage() {
    return `
        ${pageHead("Borrowing Requests", "Review student requests and update component issue and return status.")}
        <div class="toolbar">
            <select id="requestStatusFilter">
                <option value="all">All statuses</option>
                <option>Pending</option>
                <option>Approved</option>
                <option>Rejected</option>
                <option>Issued</option>
                <option>Returned</option>
            </select>
        </div>
        <div id="adminRequestList">
            ${requestsList.length ? requestsList.map((r) => `
                <article class="admin-request-card">
                    <div>
                        <span class="eyebrow">REQUEST #${r.id}</span>
                        <h3>${escapeHtml(r.component_name)} (×${r.quantity})</h3>
                        <p>${escapeHtml(r.student_name)} · ${escapeHtml(r.student_code)} · ${escapeHtml(r.project)}</p>
                        <p class="muted">${escapeHtml(r.purpose)} · Requested ${escapeHtml(r.requested_at)} · Due ${escapeHtml(r.due_date)}</p>
                    </div>
                    <div class="request-controls">
                        ${statusPill(r.request_status)}
                        <div>
                            ${r.request_status === "Pending" ? `
                                <button class="small-btn approve-btn" data-request-action="approve" data-request-id="${r.id}">Approve</button>
                                <button class="small-btn danger-btn" data-request-action="reject" data-request-id="${r.id}">Reject</button>
                            ` : ""}
                            ${r.request_status === "Approved" ? `
                                <button class="small-btn approve-btn" data-request-action="issue" data-request-id="${r.id}">Mark Issued</button>
                                <button class="small-btn approve-btn" data-request-action="return" data-request-id="${r.id}">Mark Returned</button>
                            ` : ""}
                            ${r.request_status === "Issued" ? `
                                <button class="small-btn approve-btn" data-request-action="return" data-request-id="${r.id}">Mark Returned</button>
                            ` : ""}
                        </div>
                    </div>
                </article>
            `).join("") : `<div class="empty-state">No borrowing requests yet.</div>`}
        </div>
    `;
}

function adminHistoryPage() {
    return `
        ${pageHead("Usage Records", "Review component usage across student projects.")}
        <div class="toolbar"><input id="adminHistorySearch" placeholder="Search component or project"></div>
        <div class="table-wrap">
            <table class="data-table">
                <thead><tr><th>COMPONENT</th><th>STUDENT</th><th>PROJECT</th><th>DATE</th><th>STATUS</th></tr></thead>
                <tbody id="adminHistoryRows">
                    ${usageRecords.length ? usageRecords.map((r) => `
                        <tr>
                            <td>${escapeHtml(r.component_name)}</td>
                            <td>${escapeHtml(r.student_name)}</td>
                            <td>${escapeHtml(r.project)}</td>
                            <td>${escapeHtml(r.returned_at || r.borrowed_at)}</td>
                            <td>${statusPill(r.status)}</td>
                        </tr>
                    `).join("") : `<tr><td colspan="5">No usage records yet.</td></tr>`}
                </tbody>
            </table>
        </div>
    `;
}

function manageUsersPage() {
    return `
        ${pageHead("Manage Users", "View student and staff accounts registered on Project DNA.")}
        <div class="toolbar"><input id="userSearch" placeholder="Search by name, ID or email"></div>
        <div class="table-wrap">
            <table class="data-table">
                <thead><tr><th>NAME</th><th>ID</th><th>EMAIL</th><th>DEPARTMENT</th><th>ROLE</th><th>STATUS</th></tr></thead>
                <tbody id="userRows">
                    ${usersList.map((u) => `
                        <tr>
                            <td><strong>${escapeHtml(u.name)}</strong></td>
                            <td>${escapeHtml(u.member_code)}</td>
                            <td>${escapeHtml(u.email)}</td>
                            <td>${escapeHtml(u.department)}</td>
                            <td>${escapeHtml(u.role === "admin" ? "Admin" : "Student")}</td>
                            <td>${statusPill(u.status)}</td>
                        </tr>
                    `).join("")}
                </tbody>
            </table>
        </div>
    `;
}

// ---------- RENDER & EVENT WIRING ----------

function render() {
    const main = $("#mainContent");
    if (!main) return;
    setNavigation();
    const pages = {
        dashboard,
        explore,
        detail,
        requests: requestsPage,
        history: historyPage,
        smartFinder: smartFinderPage,
        profile: profilePage,
        notifications: notificationsPage,
        adminDashboard,
        manageComponents: manageComponentsPage,
        addComponent: componentFormPage,
        editComponent: componentFormPage,
        manageRequests: manageRequestsPage,
        adminHistory: adminHistoryPage,
        manageUsers: manageUsersPage,
    };
    const fallback = activeRole === "admin" ? adminDashboard : dashboard;
    main.innerHTML = (pages[currentPage] || fallback)();
    wirePage();
}

function filterComponents() {
    const searchElement = $("#componentSearch");
    const categoryElement = $("#categoryFilter");
    const catalog = $("#catalog");
    if (!searchElement || !categoryElement || !catalog) return;

    const search = searchElement.value.toLowerCase();
    const category = categoryElement.value;
    const filtered = components.filter((c) => (
        (c.component_name.toLowerCase().includes(search) || c.category_name.toLowerCase().includes(search)) &&
        (category === "all" || c.category_name === category)
    ));
    catalog.innerHTML = filtered.length
        ? filtered.map(componentCard).join("")
        : `<div class="empty-state"><h3>No matching components found</h3><p>Try a different search term or category.</p></div>`;
    wirePage();
}

function filterHistory() {
    const search = ($("#historySearch")?.value || "").toLowerCase();
    const status = $("#historyFilter")?.value || "all";
    document.querySelectorAll("#historyTable tbody tr").forEach((row) => {
        const matchesSearch = row.textContent.toLowerCase().includes(search);
        const matchesStatus = status === "all" || row.textContent.includes(status);
        row.style.display = matchesSearch && matchesStatus ? "" : "none";
    });
}

function wirePage() {
    document.querySelectorAll("[data-page]").forEach((el) => {
        el.onclick = () => {
            if (el.dataset.page === "addComponent") editingComponentId = null;
            go(el.dataset.page);
        };
    });

    document.querySelectorAll(".component-card").forEach((card) => {
        card.onclick = () => {
            const openBtn = card.querySelector("[data-open]");
            if (openBtn) {
                selectedComponent = Number(openBtn.dataset.open);
                go("detail");
            }
        };
    });

    document.querySelectorAll("[data-open]").forEach((el) => {
        el.onclick = async (e) => {
            e.stopPropagation();
            selectedComponent = Number(el.dataset.open);
            go("detail");
            try {
                const hist = await API.getComponentHistory(selectedComponent);
                const wrap = $("#detailHistoryWrap");
                if (wrap && currentPage === "detail") {
                    wrap.innerHTML = usageTable(hist);
                }
            } catch {
                // ignore background refresh error if navigated away
            }
        };
    });

    document.querySelectorAll("[data-borrow]").forEach((el) => {
        el.onclick = async (e) => {
            e.stopPropagation();
            const componentId = Number(el.dataset.borrow);
            const comp = components.find((x) => x.id === componentId);
            if (!comp || comp.available_quantity <= 0) {
                toast("This component is currently out of stock.");
                return;
            }
            el.disabled = true;
            try {
                await API.createBorrowRequest({
                    component_id: componentId,
                    quantity: 1,
                    project: comp.typical_project || "Student project",
                    purpose: "Project development",
                });
                await refreshAppData();
                toast(`${comp.component_name} request submitted successfully!`);
                go("requests");
            } catch (err) {
                toast(err.message);
                el.disabled = false;
            }
        };
    });

    document.querySelectorAll("[data-cancel-request]").forEach((el) => {
        el.onclick = async () => {
            try {
                await API.cancelRequest(Number(el.dataset.cancelRequest));
                await refreshAppData();
                toast("Request cancelled.");
                render();
            } catch (err) {
                toast(err.message);
            }
        };
    });

    if ($("#componentSearch")) $("#componentSearch").oninput = filterComponents;
    if ($("#categoryFilter")) $("#categoryFilter").onchange = filterComponents;

    const ds = $("#dashboardSearch");
    const db = $("#dashboardSearchButton");
    const openSearch = () => {
        const value = ds?.value.trim() || "";
        go("explore");
        const input = $("#componentSearch");
        if (input) {
            input.value = value;
            filterComponents();
        }
    };
    if (ds) ds.onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); openSearch(); } };
    if (db) db.onclick = openSearch;

    if ($("#historySearch")) $("#historySearch").oninput = filterHistory;
    if ($("#historyFilter")) $("#historyFilter").onchange = filterHistory;
    if ($("#analyzeComponent")) $("#analyzeComponent").onclick = analyzeFinderComponent;

    const finderInput = $("#finderImageInput");
    const finderDrop = $("#finderDropArea");
    const finderPreview = $("#finderImagePreview");
    const finderPlaceholder = $("#finderImagePlaceholder");
    const removeFinderImage = $("#removeFinderImage");

    if (finderDrop && finderInput) {
        finderDrop.onclick = (e) => { if (!e.target.closest("button")) finderInput.click(); };
    }
    if (finderInput) {
        finderInput.onchange = () => {
            const file = finderInput.files?.[0];
            if (!file) return;
            if (!file.type.startsWith("image/")) {
                toast("Please choose an image file.");
                finderInput.value = "";
                return;
            }
            const reader = new FileReader();
            reader.onload = () => {
                finderPreview.src = reader.result;
                finderPreview.hidden = false;
                finderPlaceholder.hidden = true;
                removeFinderImage.hidden = false;
            };
            reader.readAsDataURL(file);
        };
    }
    if (removeFinderImage) {
        removeFinderImage.onclick = () => {
            finderInput.value = "";
            finderPreview.src = "";
            finderPreview.hidden = true;
            finderPlaceholder.hidden = false;
            removeFinderImage.hidden = true;
        };
    }

    const pf = $("#profileForm");
    if (pf) {
        pf.onsubmit = async (e) => {
            e.preventDefault();
            try {
                const updated = await API.updateMe({
                    name: $("#profileName").value.trim(),
                    email: $("#profileEmail").value.trim(),
                    department: $("#profileDepartment").value.trim(),
                    year_of_study: $("#profileYear")?.value.trim(),
                });
                applyUserSession(updated);
                toast("Profile updated.");
            } catch (err) {
                toast(err.message);
            }
        };
    }

    document.querySelectorAll("[data-read]").forEach((b) => {
        b.onclick = async () => {
            try {
                await API.markNotificationRead(Number(b.dataset.read));
                notices = await API.listNotifications();
                render();
            } catch (err) {
                toast(err.message);
            }
        };
    });

    const imageFileInput = $("#newImageFile");
    const imagePreview = $("#componentImagePreview");
    const imageUrlInput = $("#newImage");
    if (imageFileInput) {
        imageFileInput.onchange = () => {
            const file = imageFileInput.files?.[0];
            if (!file) return;
            if (!file.type.startsWith("image/")) {
                toast("Please choose an image file.");
                imageFileInput.value = "";
                return;
            }
            const reader = new FileReader();
            reader.onload = () => {
                imagePreview.src = reader.result;
                if (imageUrlInput) imageUrlInput.value = "";
            };
            reader.readAsDataURL(file);
        };
    }
    if (imageUrlInput) {
        imageUrlInput.oninput = () => {
            if (imagePreview && imageUrlInput.value.trim()) {
                imagePreview.src = imageUrlInput.value.trim();
            }
        };
    }

    const cf = $("#componentForm");
    if (cf) {
        cf.onsubmit = async (e) => {
            e.preventDefault();
            const saveBtn = $("#saveComponentBtn");
            const form = new FormData();
            form.append("component_name", $("#newName").value.trim());
            form.append("category_name", $("#newType").value);
            form.append("location", $("#newLocation").value.trim());
            form.append("description", $("#newDescription").value.trim());
            form.append("typical_project", $("#newProject").value.trim());
            if (imageUrlInput?.value.trim()) {
                form.append("image_url", imageUrlInput.value.trim());
            }
            if (imageFileInput?.files?.[0]) {
                form.append("image_file", imageFileInput.files[0]);
            }

            saveBtn.disabled = true;
            saveBtn.textContent = "Saving…";
            try {
                if (editingComponentId) {
                    form.append("available_quantity", $("#newStock").value);
                    await API.updateComponent(editingComponentId, form);
                    toast("Component updated.");
                } else {
                    form.append("total_quantity", $("#newStock").value);
                    await API.createComponent(form);
                    toast("Component added to inventory.");
                }
                editingComponentId = null;
                await refreshAppData();
                go("manageComponents");
            } catch (err) {
                toast(err.message);
            } finally {
                saveBtn.disabled = false;
                saveBtn.textContent = "Save Component";
            }
        };
    }

    document.querySelectorAll("[data-edit-component]").forEach((b) => {
        b.onclick = () => {
            editingComponentId = Number(b.dataset.editComponent);
            go("editComponent");
        };
    });

    document.querySelectorAll("[data-delete-component]").forEach((b) => {
        b.onclick = async () => {
            const id = Number(b.dataset.deleteComponent);
            try {
                await API.deleteComponent(id);
                await refreshAppData();
                toast("Component removed.");
                render();
            } catch (err) {
                toast(err.message);
            }
        };
    });

    const acs = $("#adminComponentSearch");
    const asf = $("#adminStockFilter");
    const filterAdminComponents = () => {
        const q = (acs?.value || "").toLowerCase();
        const f = asf?.value || "all";
        document.querySelectorAll("[data-component-row]").forEach((row) => {
            const c = components.find((x) => x.id === Number(row.dataset.componentRow));
            const matches = c &&
                (c.component_name.toLowerCase().includes(q) || String(c.id).includes(q)) &&
                (f === "all" || (f === "available" && c.available_quantity > 0) || (f === "out" && c.available_quantity === 0));
            row.style.display = matches ? "" : "none";
        });
    };
    if (acs) acs.oninput = filterAdminComponents;
    if (asf) asf.onchange = filterAdminComponents;

    document.querySelectorAll("[data-request-action]").forEach((b) => {
        b.onclick = async () => {
            const id = Number(b.dataset.requestId);
            const action = b.dataset.requestAction;
            b.disabled = true;
            try {
                if (action === "approve") await API.approveRequest(id);
                else if (action === "reject") await API.rejectRequest(id);
                else if (action === "issue") await API.issueRequest(id);
                else if (action === "return") await API.returnRequest(id);
                await refreshAppData();
                toast(`Request updated (${action}).`);
                render();
            } catch (err) {
                toast(err.message);
                b.disabled = false;
            }
        };
    });

    const rsf = $("#requestStatusFilter");
    if (rsf) {
        rsf.onchange = () => {
            document.querySelectorAll(".admin-request-card").forEach((card) => {
                card.style.display = rsf.value === "all" || card.textContent.includes(rsf.value) ? "" : "none";
            });
        };
    }

    const ahs = $("#adminHistorySearch");
    if (ahs) {
        ahs.oninput = () => {
            document.querySelectorAll("#adminHistoryRows tr").forEach((row) => {
                row.style.display = row.textContent.toLowerCase().includes(ahs.value.toLowerCase()) ? "" : "none";
            });
        };
    }

    const us = $("#userSearch");
    if (us) {
        us.oninput = () => {
            document.querySelectorAll("#userRows tr").forEach((row) => {
                row.style.display = row.textContent.toLowerCase().includes(us.value.toLowerCase()) ? "" : "none";
            });
        };
    }
}

async function bootstrap() {
    if (!API.getToken()) return;
    try {
        const user = await API.getMe();
        applyUserSession(user);
        await refreshAppData();
        go(user.role === "admin" ? "adminDashboard" : "dashboard");
    } catch {
        clearSession("");
    }
}

bootstrap();
