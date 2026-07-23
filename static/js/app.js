// API Base Configuration
const API_BASE = "/api/v1";

// Application State
let token = localStorage.getItem("token") || null;
let currentUser = null;
let departments = [];
let debounceTimer = null;

// Initialize on page load
document.addEventListener("DOMContentLoaded", async () => {
    // Check if token exists to restore session
    if (token) {
        try {
            await fetchUserProfile();
            showMainDashboard();
        } catch (err) {
            console.error("Session restoration failed", err);
            logout();
        }
    } else {
        showAuthScreen();
    }
    
    // Always pre-load departments for forms
    await loadDepartmentsList();
});

// Toast Notifications Helper
function showToast(message, type = "info") {
    const container = document.getElementById("toast-container");
    const toast = document.createElement("div");
    toast.className = `toast glass-panel ${type}`;
    
    let icon = "fa-circle-info";
    if (type === "success") icon = "fa-circle-check";
    if (type === "error") icon = "fa-circle-exclamation";
    
    toast.innerHTML = `<i class="fa-solid ${icon}"></i> <span>${message}</span>`;
    container.appendChild(toast);
    
    // Animate out and remove
    setTimeout(() => {
        toast.style.animation = "slideIn 0.3s reverse forwards";
        setTimeout(() => toast.remove(), 300);
    }, 3500);
}

// Request Wrapper (handles JWT Authorization and Error Checks)
async function apiRequest(endpoint, options = {}) {
    const url = `${API_BASE}${endpoint}`;
    
    // Inject headers
    options.headers = options.headers || {};
    if (token) {
        options.headers["Authorization"] = `Bearer ${token}`;
    }
    
    try {
        const response = await fetch(url, options);
        
        // Handle token expiration / unauthorized
        if (response.status === 401 && endpoint !== "/auth/login") {
            logout();
            showToast("Session expired. Please log in again.", "error");
            throw new Error("Unauthorized");
        }
        
        // Handle files/streams differently
        const contentType = response.headers.get("content-type");
        if (contentType && contentType.includes("text/csv")) {
            return response;
        }
        
        const data = await response.json();
        
        if (!response.ok) {
            throw new Error(data.detail || "Request failed");
        }
        return data;
    } catch (err) {
        if (err.message !== "Unauthorized") {
            showToast(err.message, "error");
        }
        throw err;
    }
}

// Toggle between Sign In / Register tabs
function toggleAuthTab(tab) {
    document.getElementById("tab-login-btn").classList.toggle("active", tab === "login");
    document.getElementById("tab-register-btn").classList.toggle("active", tab === "register");
    document.getElementById("form-login").style.display = tab === "login" ? "block" : "none";
    document.getElementById("form-register").style.display = tab === "register" ? "block" : "none";
}

// Quick pre-filled Demo Logins
function quickLogin(role) {
    const credentials = {
        employee: { email: "employee@ticketsystem.com", pass: "EmployeePass123!" },
        engineer: { email: "engineer@ticketsystem.com", pass: "EngineerPass123!" },
        admin: { email: "admin@ticketsystem.com", pass: "AdminPass123!" }
    };
    
    document.getElementById("login-email").value = credentials[role].email;
    document.getElementById("login-password").value = credentials[role].pass;
    
    // Auto trigger submission
    document.getElementById("form-login").dispatchEvent(new Event("submit"));
}

// Handle Sign In Submission
async function handleLogin(e) {
    e.preventDefault();
    const email = document.getElementById("login-email").value;
    const password = document.getElementById("login-password").value;
    
    const formData = new FormData();
    formData.append("username", email);
    formData.append("password", password);
    
    try {
        const response = await apiRequest("/auth/login", {
            method: "POST",
            body: formData
        });
        
        token = response.access_token;
        localStorage.setItem("token", token);
        showToast("Signed in successfully!", "success");
        
        await fetchUserProfile();
        showMainDashboard();
    } catch (err) {
        console.error("Login failed", err);
    }
}

// Handle Account Registration
async function handleRegister(e) {
    e.preventDefault();
    const name = document.getElementById("reg-name").value;
    const email = document.getElementById("reg-email").value;
    const password = document.getElementById("reg-password").value;
    const departmentId = parseInt(document.getElementById("reg-department").value);
    
    try {
        await apiRequest("/auth/register", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name, email, password, department_id: departmentId })
        });
        
        showToast("Account created! Please log in.", "success");
        toggleAuthTab("login");
        
        // Auto fill email in login form
        document.getElementById("login-email").value = email;
        document.getElementById("login-password").value = "";
    } catch (err) {
        console.error("Registration failed", err);
    }
}

// Fetch Profile details of current user
async function fetchUserProfile() {
    currentUser = await apiRequest("/auth/me");
    
    // Update navbar user details
    document.getElementById("user-display-name").textContent = currentUser.name;
    const roleBadge = document.getElementById("user-display-role");
    roleBadge.textContent = currentUser.role.name;
    
    // Format badge design class
    roleBadge.className = "role-tag";
    if (currentUser.role.name === "Administrator") roleBadge.classList.add("role-admin");
    else if (currentUser.role.name === "Support Engineer") roleBadge.classList.add("role-engineer");
    else roleBadge.classList.add("role-employee");
}

// Log out and clear state
function logout() {
    token = null;
    currentUser = null;
    localStorage.removeItem("token");
    showAuthScreen();
}

// Toggle Screen views
function showAuthScreen() {
    document.getElementById("app-nav").style.display = "none";
    document.getElementById("view-dashboard").style.display = "none";
    document.getElementById("view-auth").style.display = "block";
}

function showMainDashboard() {
    document.getElementById("view-auth").style.display = "none";
    document.getElementById("app-nav").style.display = "flex";
    document.getElementById("view-dashboard").style.display = "grid";
    
    buildSidebarMenu();
    loadDashboardStats();
    showSubview("stats");
    
    // Start notifications poller
    loadNotifications();
}

// Build navigation links dynamically based on user role permissions
function buildSidebarMenu() {
    const container = document.getElementById("menu-items-container");
    container.innerHTML = "";
    
    const role = currentUser.role.name;
    
    // Core menus visible to all
    addMenuItem(container, "stats", "fa-chart-pie", "Dashboard");
    addMenuItem(container, "tickets-list", "fa-ticket", role === "Employee" ? "My Tickets" : "Tickets Queue");
    
    // Employee options
    if (role === "Employee") {
        addMenuItem(container, "create-ticket", "fa-circle-plus", "Raise Ticket");
    }
    
    // Admin features
    if (role === "Administrator") {
        addMenuItem(container, "admin-panel", "fa-user-gear", "Admin Console");
        addMenuItem(container, "audit-logs", "fa-clock-rotate-left", "Audit Logs");
    }
}

function addMenuItem(parent, subviewName, iconClass, label) {
    const item = document.createElement("div");
    item.className = "menu-item";
    item.id = `menu-item-${subviewName}`;
    item.innerHTML = `<i class="fa-solid ${iconClass}"></i> <span>${label}</span>`;
    item.onclick = () => showSubview(subviewName);
    parent.appendChild(item);
}

// Manage subview visibility within workspace
function showSubview(viewName) {
    // Hide all subviews
    document.querySelectorAll(".subview").forEach(el => el.style.display = "none");
    
    // Show selected subview
    const target = document.getElementById(`subview-${viewName}`);
    if (target) target.style.display = "block";
    
    // Toggle active link design in sidebar
    document.querySelectorAll(".menu-item").forEach(el => el.classList.remove("active"));
    const activeMenu = document.getElementById(`menu-item-${viewName}`);
    if (activeMenu) activeMenu.classList.add("active");
    
    // Action trigger for specific subviews
    if (viewName === "tickets-list") {
        loadTickets();
    } else if (viewName === "admin-panel") {
        loadAdminRegistry();
    } else if (viewName === "audit-logs") {
        loadAuditLogs();
    } else if (viewName === "stats") {
        loadDashboardStats();
    }
}

// Load departments for forms
async function loadDepartmentsList() {
    try {
        const response = await fetch(`${API_BASE}/departments`);
        if (response.ok) {
            departments = await response.json();
            
            // Populate select options in registration and ticket creation
            const regSelect = document.getElementById("reg-department");
            const createSelect = document.getElementById("ticket-department");
            
            const options = departments.map(d => `<option value="${d.id}">${d.name}</option>`).join("");
            
            regSelect.innerHTML = `<option value="">Select Department...</option>` + options;
            createSelect.innerHTML = options;
        }
    } catch (err) {
        console.error("Failed to load departments", err);
    }
}

// Fetch dashboard analytics statistics
async function loadDashboardStats() {
    try {
        const data = await apiRequest("/dashboard");
        
        // Populate stats cards
        document.getElementById("stat-total-val").textContent = data.total_tickets;
        
        const openVal = (data.status_breakdown["Open"] || 0) + 
                       (data.status_breakdown["Assigned"] || 0) + 
                       (data.status_breakdown["In Progress"] || 0) +
                       (data.status_breakdown["Waiting for Employee"] || 0);
        document.getElementById("stat-open-val").textContent = openVal;
        
        document.getElementById("stat-resolved-val").textContent = data.status_breakdown["Resolved"] || 0;
        document.getElementById("stat-closed-val").textContent = data.status_breakdown["Closed"] || 0;
        
        // Export CSV report button for Admin/Engineers
        const isEmployee = currentUser.role.name === "Employee";
        document.getElementById("btn-export-report").style.display = isEmployee ? "none" : "block";
        
        // Engineer workload stats list
        const workloadSection = document.getElementById("dashboard-workload-section");
        if (!isEmployee) {
            workloadSection.style.display = "block";
            const container = document.getElementById("workload-list");
            container.innerHTML = "";
            
            if (data.engineer_workloads && data.engineer_workloads.length > 0) {
                data.engineer_workloads.forEach(eng => {
                    const row = document.createElement("div");
                    row.className = "workload-item";
                    row.innerHTML = `
                        <div>
                            <strong>${eng.name}</strong> (${eng.email})
                            <div style="font-size: 0.75rem; color: var(--text-muted);">Department: ${eng.department}</div>
                        </div>
                        <span class="badge-status ${eng.active_tickets_count > 3 ? 'waiting' : 'resolved'}" style="border-radius: 4px;">
                            ${eng.active_tickets_count} Active
                        </span>
                    `;
                    container.appendChild(row);
                });
            } else {
                container.innerHTML = `<div style="text-align: center; color: var(--text-muted); padding: 15px; font-size: 0.85rem;">No engineers registered</div>`;
            }
        } else {
            workloadSection.style.display = "none";
        }
    } catch (err) {
        console.error("Dashboard failed to load stats", err);
    }
}

// Load tickets lists
async function loadTickets() {
    const status = document.getElementById("filter-status").value;
    const priority = document.getElementById("filter-priority").value;
    
    let queryParams = [];
    if (status) queryParams.push(`status=${status}`);
    if (priority) queryParams.push(`priority=${priority}`);
    
    const queryString = queryParams.length > 0 ? `?${queryParams.join("&")}` : "";
    
    try {
        const tickets = await apiRequest(`/tickets/${queryString}`);
        const tbody = document.getElementById("tickets-table-body");
        tbody.innerHTML = "";
        
        if (tickets.length === 0) {
            tbody.innerHTML = `<tr><td colspan="7" style="text-align: center; color: var(--text-muted); padding: 40px;">No support tickets found</td></tr>`;
            return;
        }
        
        tickets.forEach(t => {
            const tr = document.createElement("tr");
            tr.className = "ticket-row";
            tr.onclick = () => viewTicketDetails(t.id);
            
            const dateFormatted = new Date(t.created_at).toLocaleDateString(undefined, {
                month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'
            });
            
            tr.innerHTML = `
                <td><strong>#${t.id}</strong></td>
                <td>
                    <div style="font-weight: 600;">${t.title}</div>
                    <div style="font-size: 0.75rem; color: var(--text-muted); max-width: 300px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">
                        ${t.description}
                    </div>
                </td>
                <td>${t.creator.name}</td>
                <td>${t.department.name}</td>
                <td><span class="badge-prio ${t.priority.toLowerCase()}">${t.priority}</span></td>
                <td><span class="badge-status ${t.status.toLowerCase().replace(/ /g, '-')}">${t.status}</span></td>
                <td style="font-size: 0.8rem; color: var(--text-muted);">${dateFormatted}</td>
            `;
            tbody.appendChild(tr);
        });
    } catch (err) {
        console.error("Failed to load tickets list", err);
    }
}

function resetFilters() {
    document.getElementById("filter-status").value = "";
    document.getElementById("filter-priority").value = "";
    loadTickets();
}

// Debounced priority prediction as user writes description
function triggerPriorityPrediction() {
    clearTimeout(debounceTimer);
    
    const title = document.getElementById("ticket-title").value.trim();
    const description = document.getElementById("ticket-description").value.trim();
    
    if (title.length < 5 || description.length < 10) {
        document.getElementById("prediction-badge").className = "badge-prio low";
        document.getElementById("prediction-badge").textContent = "Awaiting input...";
        return;
    }
    
    document.getElementById("prediction-badge").textContent = "AI Analyzing...";
    
    debounceTimer = setTimeout(async () => {
        try {
            const data = await apiRequest("/ai/predict-priority", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ title, description })
            });
            
            const badge = document.getElementById("prediction-badge");
            badge.textContent = data.priority;
            badge.className = `badge-prio ${data.priority.toLowerCase()}`;
        } catch (err) {
            console.error("AI prediction failed", err);
        }
    }, 450);
}

// Raise/Create Ticket submission
async function submitTicket(e) {
    e.preventDefault();
    const title = document.getElementById("ticket-title").value.trim();
    const description = document.getElementById("ticket-description").value.trim();
    const departmentId = parseInt(document.getElementById("ticket-department").value);
    
    try {
        const ticket = await apiRequest("/tickets/", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ title, description, department_id: departmentId })
        });
        
        showToast("Support ticket raised successfully!", "success");
        
        // Reset form
        document.getElementById("form-create-ticket").reset();
        
        // Redirect to detail page
        viewTicketDetails(ticket.id);
    } catch (err) {
        console.error("Failed to submit ticket", err);
    }
}

// Retrieve details for a single ticket
async function viewTicketDetails(ticketId) {
    try {
        const ticket = await apiRequest(`/tickets/${ticketId}`);
        
        // Populate fields
        document.getElementById("detail-title").textContent = `#${ticket.id} - ${ticket.title}`;
        document.getElementById("detail-description").textContent = ticket.description;
        document.getElementById("detail-creator").textContent = `${ticket.creator.name} (${ticket.creator.email})`;
        document.getElementById("detail-dept").textContent = ticket.department.name;
        
        // Status & Priority
        const statBadge = document.getElementById("detail-status");
        statBadge.className = `badge-status ${ticket.status.toLowerCase().replace(/ /g, '-')}`;
        statBadge.textContent = ticket.status;
        
        const prioBadge = document.getElementById("detail-priority");
        prioBadge.className = `badge-prio ${ticket.priority.toLowerCase()}`;
        prioBadge.textContent = ticket.priority;
        
        // AI Predicted Tag
        document.getElementById("detail-ai-tag").style.display = ticket.priority_is_ai ? "inline-flex" : "none";
        
        // Assigned Engineer
        const engName = ticket.assigned_engineer ? `${ticket.assigned_engineer.name} (${ticket.assigned_engineer.email})` : "Unassigned";
        document.getElementById("detail-engineer").textContent = engName;
        
        // Resolution Block
        const resBox = document.getElementById("detail-resolution-box");
        // Look up if a resolution is mentioned in comments or we have a closed resolution state.
        // We will query the similar tickets search and load resolution summary if resolved.
        const resolutionComment = ticket.comments.find(c => c.content.includes("Resolution summary:") || c.content.includes("RESOLVED:"));
        if (ticket.status === "Resolved" || ticket.status === "Closed") {
            resBox.style.display = "block";
            // Use comment snippet or default text
            document.getElementById("detail-resolution-text").textContent = 
                resolutionComment ? resolutionComment.content.replace("Resolution summary:", "").trim() : "This ticket has been marked as resolved by the support engineer.";
        } else {
            resBox.style.display = "none";
        }
        
        // Load Action Buttons
        buildDetailActionButtons(ticket);
        
        // Load Comments thread
        renderComments(ticket.comments);
        
        // Load Attachments list
        renderAttachments(ticket.attachments);
        
        // Trigger recommendations
        loadAIRecommendations(ticket.title, ticket.description);
        
        // Switch subview
        showSubview("ticket-detail");
        
        // Save current ticket ID globally on form attributes
        document.getElementById("form-add-comment").dataset.ticketId = ticket.id;
        document.getElementById("form-upload-attachment").dataset.ticketId = ticket.id;
    } catch (err) {
        console.error("Failed to load ticket details", err);
    }
}

// Action controls buttons in details card
function buildDetailActionButtons(ticket) {
    const container = document.getElementById("detail-action-buttons");
    container.innerHTML = "";
    
    const role = currentUser.role.name;
    const ticketId = ticket.id;
    
    // 1. Employee can Close a Resolved ticket
    if (role === "Employee" && ticket.status === "Resolved" && ticket.creator_id === currentUser.id) {
        const btn = document.createElement("button");
        btn.className = "btn btn-primary";
        btn.innerHTML = `<i class="fa-regular fa-circle-check"></i> Close Resolved Ticket`;
        btn.onclick = () => updateTicketStatus(ticketId, "Closed");
        container.appendChild(btn);
    }
    
    // 2. Engineer actions (Claim/Assign, In Progress, Resolve)
    if (role === "Support Engineer") {
        if (!ticket.assigned_engineer_id) {
            const btn = document.createElement("button");
            btn.className = "btn btn-primary";
            btn.innerHTML = `<i class="fa-solid fa-user-plus"></i> Claim Ticket`;
            btn.onclick = () => assignTicket(ticketId, currentUser.id);
            container.appendChild(btn);
        } else if (ticket.assigned_engineer_id === currentUser.id) {
            if (ticket.status === "Assigned") {
                const btn = document.createElement("button");
                btn.className = "btn btn-accent";
                btn.innerHTML = `<i class="fa-solid fa-play"></i> Start Work`;
                btn.onclick = () => updateTicketStatus(ticketId, "In Progress");
                container.appendChild(btn);
            } else if (ticket.status === "In Progress" || ticket.status === "Waiting for Employee") {
                // Resolve button (requires description prompt)
                const btn = document.createElement("button");
                btn.className = "btn btn-primary";
                btn.innerHTML = `<i class="fa-solid fa-check-double"></i> Mark Resolved`;
                btn.onclick = () => resolveTicketPrompt(ticketId);
                container.appendChild(btn);
                
                // Wait for employee feedback button
                const btnWait = document.createElement("button");
                btnWait.className = "btn btn-secondary";
                btnWait.innerHTML = `<i class="fa-regular fa-circle-question"></i> Request Feedback`;
                btnWait.onclick = () => updateTicketStatus(ticketId, "Waiting for Employee");
                container.appendChild(btnWait);
            }
        }
    }
    
    // 3. Admin actions (Assign to self, Resolve, or manually edit)
    if (role === "Administrator") {
        const btnAssign = document.createElement("button");
        btnAssign.className = "btn btn-secondary";
        btnAssign.innerHTML = `<i class="fa-solid fa-user-plus"></i> Assign to Self`;
        btnAssign.onclick = () => assignTicket(ticketId, currentUser.id);
        container.appendChild(btnAssign);
        
        if (ticket.status !== "Resolved" && ticket.status !== "Closed") {
            const btnResolve = document.createElement("button");
            btnResolve.className = "btn btn-primary";
            btnResolve.innerHTML = `<i class="fa-solid fa-check-double"></i> Admin Resolve`;
            btnResolve.onclick = () => resolveTicketPrompt(ticketId);
            container.appendChild(btnResolve);
        }
    }
}

// Assign ticket
async function assignTicket(ticketId, engineerId) {
    try {
        await apiRequest(`/tickets/${ticketId}/assign?engineer_id=${engineerId}`, {
            method: "POST"
        });
        showToast("Ticket successfully assigned!", "success");
        viewTicketDetails(ticketId);
    } catch (err) {
        console.error("Assignment failed", err);
    }
}

// Quick status updates
async function updateTicketStatus(ticketId, statusName, resolution = "") {
    try {
        let url = `/tickets/${ticketId}/status?status_name=${statusName}`;
        if (resolution) {
            url += `&resolution=${encodeURIComponent(resolution)}`;
        }
        
        await apiRequest(url, {
            method: "PUT"
        });
        
        showToast(`Ticket status updated to ${statusName}`, "success");
        viewTicketDetails(ticketId);
    } catch (err) {
        console.error("Status update failed", err);
    }
}

// Prompt for resolution text when resolving
function resolveTicketPrompt(ticketId) {
    const resolution = prompt("Please provide a brief summary of how this ticket was resolved (seeds the Knowledge Base):");
    if (resolution === null) return; // Canceled
    if (resolution.trim() === "") {
        showToast("Resolution summary is required to resolve ticket.", "error");
        return;
    }
    
    // Post comment first as resolution audit
    submitResolutionComment(ticketId, resolution);
}

async function submitResolutionComment(ticketId, resolution) {
    try {
        await apiRequest(`/tickets/${ticketId}/comments`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ content: `Resolution summary: ${resolution}` })
        });
        
        // Then transition status
        await updateTicketStatus(ticketId, "Resolved", resolution);
    } catch (err) {
        console.error("Submitting resolution failed", err);
    }
}

// Render comments thread
function renderComments(comments) {
    const container = document.getElementById("detail-comments-list");
    container.innerHTML = "";
    
    if (comments.length === 0) {
        container.innerHTML = `<div style="text-align: center; color: var(--text-muted); font-size: 0.85rem; padding: 20px 0;">No comments on this request yet.</div>`;
        return;
    }
    
    comments.forEach(c => {
        const bubble = document.createElement("div");
        bubble.className = "comment-bubble";
        
        const dateFormatted = new Date(c.created_at).toLocaleString(undefined, {
            month: "short", day: "numeric", hour: "2-digit", minute: "2-digit"
        });
        
        bubble.innerHTML = `
            <div class="comment-author-meta">
                <span><strong>${c.author.name}</strong> (${c.author.role.name})</span>
                <span>${dateFormatted}</span>
            </div>
            <div style="font-size: 0.9rem; line-height: 1.5; color: #e2e2e9;">${c.content}</div>
        `;
        container.appendChild(bubble);
    });
    
    // Auto scroll to bottom of comments
    container.scrollTop = container.scrollHeight;
}

// Submit a new discussion comment
async function submitComment(e) {
    e.preventDefault();
    const input = document.getElementById("comment-input-content");
    const content = input.value.trim();
    const ticketId = document.getElementById("form-add-comment").dataset.ticketId;
    
    try {
        await apiRequest(`/tickets/${ticketId}/comments`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ content })
        });
        
        input.value = "";
        showToast("Comment added!", "success");
        
        // Reload details
        viewTicketDetails(ticketId);
    } catch (err) {
        console.error("Comment submit failed", err);
    }
}

// Render attachments
function renderAttachments(attachments) {
    const container = document.getElementById("detail-attachments-list");
    container.innerHTML = "";
    
    if (attachments.length === 0) {
        container.innerHTML = `<div style="color: var(--text-muted); font-size: 0.8rem; padding: 10px 0; width: 100%;">No screenshots attached.</div>`;
        return;
    }
    
    attachments.forEach(att => {
        const item = document.createElement("div");
        item.className = "attachment-item";
        
        // Determine file representation (image preview or download file icon)
        const isImage = att.content_type.startsWith("image/");
        const fileIcon = isImage 
            ? `<img src="/${att.file_path}" alt="${att.file_name}">`
            : `<i class="fa-regular fa-file-lines fa-3x" style="color: var(--secondary); margin-bottom: 8px; display: block;"></i>`;
            
        item.innerHTML = `
            ${fileIcon}
            <span style="display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${att.file_name}</span>
        `;
        item.onclick = () => window.open(`/${att.file_path}`, "_blank");
        container.appendChild(item);
    });
}

// Upload file attachment
async function uploadAttachment(e) {
    e.preventDefault();
    const fileInput = document.getElementById("attachment-file-input");
    const ticketId = document.getElementById("form-upload-attachment").dataset.ticketId;
    
    if (fileInput.files.length === 0) return;
    
    const file = fileInput.files[0];
    const formData = new FormData();
    formData.append("file", file);
    
    try {
        showToast("Uploading attachment...", "info");
        await apiRequest(`/tickets/${ticketId}/attachments`, {
            method: "POST",
            body: formData
        });
        
        showToast("Attachment uploaded successfully!", "success");
        fileInput.value = ""; // Reset
        
        viewTicketDetails(ticketId);
    } catch (err) {
        console.error("Upload failed", err);
    }
}

// Load AI Cosine Similarity recommendations
async function loadAIRecommendations(title, description) {
    const container = document.getElementById("detail-recs-list");
    container.innerHTML = `<div style="text-align: center; font-size: 0.8rem; padding: 20px; color: var(--text-muted);">AI Searching Knowledge Base...</div>`;
    
    try {
        const recs = await apiRequest("/ai/similar-ticket", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ title, description })
        });
        
        container.innerHTML = "";
        
        if (recs.length === 0) {
            container.innerHTML = `<div style="font-size: 0.8rem; padding: 20px 0; color: var(--text-muted); text-align: center;">No matches in knowledge base.</div>`;
            return;
        }
        
        recs.forEach(rec => {
            const div = document.createElement("div");
            div.className = "rec-item";
            
            const percentScore = Math.round(rec.similarity_score * 100);
            
            div.innerHTML = `
                <strong style="color: var(--text-main); font-size: 0.85rem; display: block; margin-bottom: 4px;">${rec.title}</strong>
                <p style="font-size: 0.8rem; color: var(--text-muted); line-height: 1.4;">${rec.description}</p>
                <div style="margin-top: 8px; padding-top: 8px; border-top: 1px dashed rgba(255,255,255,0.05); font-size: 0.8rem; color: var(--success);">
                    <strong>Solution:</strong> ${rec.resolution}
                </div>
                <div class="rec-meta">
                    <span>Source Ticket: #${rec.ticket_id || 'Seeded'}</span>
                    <span>Score: <strong>${percentScore}% Match</strong></span>
                </div>
            `;
            container.appendChild(div);
        });
    } catch (err) {
        console.error("Failed to load recommendations", err);
        container.innerHTML = `<div style="font-size: 0.8rem; padding: 20px; color: var(--error);">Failed to search recommendations</div>`;
    }
}

// Load System Registry for Admins
async function loadAdminRegistry() {
    try {
        const users = await apiRequest("/users");
        const tbody = document.getElementById("admin-users-table-body");
        tbody.innerHTML = "";
        
        // Pre-fetch roles to build dropdowns
        const rolesList = await apiRequest("/roles");
        
        users.forEach(u => {
            const tr = document.createElement("tr");
            
            // Build dropdown for role select
            const roleOptions = rolesList.map(r => `
                <option value="${r.id}" ${r.id === u.role.id ? 'selected' : ''}>${r.name}</option>
            `).join("");
            
            // Build dropdown for department select
            const deptOptions = departments.map(d => `
                <option value="${d.id}" ${u.department && d.id === u.department.id ? 'selected' : ''}>${d.name}</option>
            `).join("");
            
            tr.innerHTML = `
                <td><strong>#${u.id}</strong></td>
                <td>${u.name}</td>
                <td style="font-size: 0.85rem;">${u.email}</td>
                <td>
                    <select class="form-control" style="padding: 4px 8px; font-size: 0.8rem;" onchange="updateUserRegistry(${u.id}, 'role_id', this.value)">
                        ${roleOptions}
                    </select>
                </td>
                <td>
                    <select class="form-control" style="padding: 4px 8px; font-size: 0.8rem;" onchange="updateUserRegistry(${u.id}, 'department_id', this.value)">
                        <option value="">None</option>
                        ${deptOptions}
                    </select>
                </td>
                <td>
                    <input type="checkbox" ${u.is_active ? 'checked' : ''} onchange="updateUserRegistry(${u.id}, 'is_active', this.checked)">
                </td>
            `;
            tbody.appendChild(tr);
        });
    } catch (err) {
        console.error("Admin registry failed to load", err);
    }
}

// Update User credentials (Admin Console)
async function updateUserRegistry(userId, field, value) {
    try {
        const payload = {};
        if (field === "is_active") payload.is_active = value;
        else if (field === "role_id") payload.role_id = parseInt(value);
        else if (field === "department_id") payload.department_id = value ? parseInt(value) : null;
        
        await apiRequest(`/users/${userId}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        
        showToast("User details updated!", "success");
    } catch (err) {
        console.error("User update failed", err);
        loadAdminRegistry(); // Reset UI
    }
}

// Create new department category (Admin Console)
async function submitDepartment(e) {
    e.preventDefault();
    const input = document.getElementById("admin-dept-name");
    const name = input.value.trim();
    
    try {
        await apiRequest("/departments", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name })
        });
        
        showToast(`Department '${name}' created!`, "success");
        input.value = "";
        
        // Reload departments
        await loadDepartmentsList();
        loadAdminRegistry();
    } catch (err) {
        console.error("Failed to create department", err);
    }
}

// Load audit activity logs (Admin View)
async function loadAuditLogs() {
    try {
        const logs = await apiRequest("/logs");
        const tbody = document.getElementById("audit-logs-table-body");
        tbody.innerHTML = "";
        
        logs.forEach(log => {
            const tr = document.createElement("tr");
            const dateFormatted = new Date(log.created_at).toLocaleString();
            
            tr.innerHTML = `
                <td style="font-size: 0.8rem; color: var(--text-muted);">${dateFormatted}</td>
                <td><strong>${log.user_email}</strong></td>
                <td style="font-size: 0.85rem;">${log.action}</td>
                <td>${log.ticket_id ? `<span style="cursor: pointer; text-decoration: underline; color: var(--secondary);" onclick="viewTicketDetails(${log.ticket_id})">#${log.ticket_id}</span>` : 'None'}</td>
            `;
            tbody.appendChild(tr);
        });
    } catch (err) {
        console.error("Failed to load audit logs", err);
    }
}

// Polling/Loading User notifications
async function loadNotifications() {
    if (!token) return;
    
    try {
        const notifications = await apiRequest("/notifications");
        
        // Count unread
        const unreadList = notifications.filter(n => !n.is_read);
        const badge = document.getElementById("notif-badge");
        
        if (unreadList.length > 0) {
            badge.textContent = unreadList.length;
            badge.style.display = "flex";
        } else {
            badge.style.display = "none";
        }
        
        // Render dropdown
        const dropdownList = document.getElementById("notif-items-list");
        dropdownList.innerHTML = "";
        
        if (notifications.length === 0) {
            dropdownList.innerHTML = `<div style="padding: 15px; text-align: center; color: var(--text-muted); font-size: 0.8rem;">No notifications</div>`;
            return;
        }
        
        notifications.forEach(n => {
            const item = document.createElement("div");
            item.className = `notif-item ${!n.is_read ? 'unread' : ''}`;
            item.innerHTML = `
                <div style="font-weight: 600;">${n.message}</div>
                <div style="font-size: 0.7rem; color: var(--text-muted); margin-top: 4px;">
                    ${new Date(n.created_at).toLocaleTimeString()}
                </div>
            `;
            item.onclick = async (e) => {
                e.stopPropagation();
                // Mark read
                if (!n.is_read) {
                    await markNotificationAsRead(n.id);
                }
                
                // Close dropdown and show ticket
                document.getElementById("notif-dropdown").style.display = "none";
                if (n.ticket_id) {
                    viewTicketDetails(n.ticket_id);
                }
            };
            dropdownList.appendChild(item);
        });
    } catch (err) {
        console.error("Notifications poller failed", err);
    }
}

async function markNotificationAsRead(notifId) {
    try {
        await apiRequest(`/notifications/${notifId}/read`, {
            method: "PUT"
        });
        loadNotifications();
    } catch (err) {
        console.error("Failed to mark notification as read", err);
    }
}

// Notifications bell toggle dropdown
document.getElementById("notif-bell-trigger").onclick = (e) => {
    e.stopPropagation();
    const dropdown = document.getElementById("notif-dropdown");
    const isShowing = dropdown.style.display === "block";
    dropdown.style.display = isShowing ? "none" : "block";
    
    if (!isShowing) {
        loadNotifications();
    }
};

// Close dropdown on click outside
document.addEventListener("click", () => {
    document.getElementById("notif-dropdown").style.display = "none";
});

// Polling interval for in-app notifications (every 30 seconds)
setInterval(loadNotifications, 30000);

// Export CSV report stream file
async function exportCSVReport() {
    try {
        showToast("Generating spreadsheet report...", "info");
        const response = await apiRequest("/reports");
        const blob = await response.blob();
        
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = "ticket_resolution_report.csv";
        document.body.appendChild(a);
        a.click();
        
        window.URL.revokeObjectURL(url);
        a.remove();
        showToast("Report downloaded successfully!", "success");
    } catch (err) {
        console.error("Failed to export report", err);
    }
}

// ═══════════════════════════════════════════════════════
//  CUSTOM SELECT COMPONENT
//  Converts native <select> into a fully themed dropdown
//  (dark background + white text — no browser override)
// ═══════════════════════════════════════════════════════

class CustomSelect {
    constructor(selectEl, onChange = null) {
        this.select = selectEl;
        this.onChange = onChange;
        this._build();
    }

    _build() {
        const select = this.select;
        const wrapper = document.createElement("div");
        wrapper.className = "custom-select-wrapper";
        if (select.id) wrapper.id = select.id + "-wrapper";

        const trigger = document.createElement("div");
        trigger.className = "custom-select-trigger";

        const label = document.createElement("span");
        label.className = "custom-select-label";

        const arrow = document.createElement("span");
        arrow.className = "custom-select-arrow";
        arrow.innerHTML = "&#9660;";

        trigger.appendChild(label);
        trigger.appendChild(arrow);

        const optionsList = document.createElement("div");
        optionsList.className = "custom-select-options";

        this.wrapper = wrapper;
        this.trigger = trigger;
        this.label = label;
        this.optionsList = optionsList;

        this._populateOptions();

        select.parentNode.insertBefore(wrapper, select);
        wrapper.appendChild(trigger);
        wrapper.appendChild(select);

        // Append optionsList to <body> so it escapes ALL parent stacking contexts
        document.body.appendChild(optionsList);

        trigger.addEventListener("click", (e) => {
            e.stopPropagation();
            const isOpen = optionsList.classList.contains("open-list");

            // Close all other open dropdowns first
            document.querySelectorAll(".custom-select-options.open-list").forEach(el => {
                el.classList.remove("open-list");
                el.style.display = "none";
            });
            document.querySelectorAll(".custom-select-wrapper.open").forEach(w => w.classList.remove("open"));

            if (!isOpen) {
                // Calculate exact position relative to viewport
                const rect = trigger.getBoundingClientRect();
                optionsList.style.top    = (rect.bottom + 6) + "px";
                optionsList.style.left   = rect.left + "px";
                optionsList.style.width  = rect.width + "px";
                optionsList.style.display = "block";
                optionsList.classList.add("open-list");
                wrapper.classList.add("open");
            }
        });

        document.addEventListener("click", () => {
            optionsList.classList.remove("open-list");
            optionsList.style.display = "none";
            wrapper.classList.remove("open");
        });
    }

    _populateOptions() {
        const { select, optionsList, label } = this;
        optionsList.innerHTML = "";
        const options = Array.from(select.options);
        const selectedValue = select.value;

        options.forEach(opt => {
            const div = document.createElement("div");
            div.className = "custom-option" + (opt.value === selectedValue ? " selected" : "");
            div.dataset.value = opt.value;
            div.textContent = opt.text;

            div.addEventListener("click", (e) => {
                e.stopPropagation();
                select.value = opt.value;
                label.textContent = opt.text;
                optionsList.querySelectorAll(".custom-option").forEach(o => o.classList.remove("selected"));
                div.classList.add("selected");
                this.wrapper.classList.remove("open");
                if (this.onChange) {
                    this.onChange(opt.value);
                } else {
                    select.dispatchEvent(new Event("change"));
                }
            });

            optionsList.appendChild(div);
        });

        const current = options.find(o => o.value === selectedValue) || options[0];
        label.textContent = current ? current.text : "";
    }

    refresh() { this._populateOptions(); }
    get value() { return this.select.value; }
}

// Initialize filter bar custom dropdowns
// (script is at bottom of <body> so DOM is already ready — no event needed)
function initFilterDropdowns() {
    const statusSel   = document.getElementById("filter-status");
    const prioritySel = document.getElementById("filter-priority");
    if (statusSel   && !statusSel.dataset.customized)   { new CustomSelect(statusSel,   () => loadTickets()); statusSel.dataset.customized = "1"; }
    if (prioritySel && !prioritySel.dataset.customized) { new CustomSelect(prioritySel, () => loadTickets()); prioritySel.dataset.customized = "1"; }
}

// Run immediately — DOM already parsed because this script is at bottom of <body>
initFilterDropdowns();
