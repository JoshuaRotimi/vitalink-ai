import "./styles.css";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
const SESSION_KEY = "omnichannel-control-room-session";
const CUSTOMER_STATE_KEY = "omnichannel-customer-state";
const CUSTOMER_PRESETS = [
  {
    customerId: "cust-memory-001",
    customerName: "Ada Okafor",
    customerContact: "+2348000001001",
    language: "en",
    preferredChannel: "sms",
  },
  {
    customerId: "cust-memory-002",
    customerName: "Tunde Bello",
    customerContact: "+2348000001002",
    language: "en",
    preferredChannel: "whatsapp",
  },
  {
    customerId: "cust-memory-003",
    customerName: "Chioma Nnaji",
    customerContact: "+2348000001003",
    language: "en",
    preferredChannel: "voice",
  },
];
const PRESET_CUSTOMER_IDS = new Set(CUSTOMER_PRESETS.map((profile) => profile.customerId));

function normalizeCustomerRecord(profile = {}) {
  return {
    customerId: profile.customerId || `cust-memory-${crypto.randomUUID().slice(0, 8)}`,
    customerName: profile.customerName || "Guest user",
    customerContact: profile.customerContact || "Not provided",
    language: profile.language || "en",
    preferredChannel: profile.preferredChannel || "sms",
  };
}

function defaultCustomerRoster() {
  return CUSTOMER_PRESETS.reduce((roster, profile) => {
    const normalized = normalizeCustomerRecord(profile);
    roster[normalized.customerId] = normalized;
    return roster;
  }, {});
}

function buildCustomerRoster(savedState = {}) {
  const roster = Object.keys(savedState.customerRoster || {}).length
    ? Object.values(savedState.customerRoster).reduce((accumulator, profile) => {
        const normalized = normalizeCustomerRecord(profile);
        accumulator[normalized.customerId] = normalized;
        return accumulator;
      }, {})
    : defaultCustomerRoster();

  Object.values(savedState.customerProfiles || {}).forEach((profile) => {
    const normalized = normalizeCustomerRecord(profile);
    roster[normalized.customerId] = {
      ...roster[normalized.customerId],
      ...normalized,
    };
  });

  return roster;
}

function loadCustomerState() {
  try {
    const raw = localStorage.getItem(CUSTOMER_STATE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function saveCustomerState() {
  localStorage.setItem(CUSTOMER_STATE_KEY, JSON.stringify({
    customerProfiles: state.customerProfiles,
    customerRoster: state.customerRoster,
    customerConversations: state.customerConversations,
    customerTimeline: state.customerTimeline,
    selectedCustomerId: state.selectedCustomerId,
  }));
}

const savedCustomerState = loadCustomerState() || {
  customerProfiles: {},
  customerRoster: defaultCustomerRoster(),
  customerConversations: {},
  customerTimeline: [],
  selectedCustomerId: CUSTOMER_PRESETS[0].customerId,
};

const state = {
  screen: window.location.hash === "#customer" ? "customer" : "operations",
  session: loadSession(),
  users: [],
  dashboard: null,
  selectedConversationId: "",
  lastResponse: null,
  notice: null,
  activity: [],
  customerProfiles: savedCustomerState.customerProfiles,
  customerRoster: buildCustomerRoster(savedCustomerState),
  customerConversations: savedCustomerState.customerConversations,
  customerTimeline: savedCustomerState.customerTimeline,
  selectedCustomerId:
    savedCustomerState.selectedCustomerId || CUSTOMER_PRESETS[0].customerId,
  loadingAction: null,
};

const roleCapabilities = {
  admin: {
    canViewUsers: true,
    canViewDashboard: true,
    canCreateUsers: true,
    canOperate: true,
  },
  analyst: {
    canViewUsers: true,
    canViewDashboard: true,
    canCreateUsers: false,
    canOperate: false,
  },
  operator: {
    canViewUsers: false,
    canViewDashboard: false,
    canCreateUsers: false,
    canOperate: true,
  },
  guest: {
    canViewUsers: false,
    canViewDashboard: false,
    canCreateUsers: false,
    canOperate: false,
  },
};

function loadSession() {
  try {
    const raw = localStorage.getItem(SESSION_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function saveSession(session) {
  if (!session) {
    localStorage.removeItem(SESSION_KEY);
    return;
  }
  localStorage.setItem(SESSION_KEY, JSON.stringify(session));
}

function getCapabilities() {
  return roleCapabilities[state.session?.role || "guest"] || roleCapabilities.guest;
}

function getCustomerRoster() {
  return Object.values(state.customerRoster);
}

function getSelectedCustomerProfile() {
  if (state.customerRoster[state.selectedCustomerId]) {
    return state.customerRoster[state.selectedCustomerId];
  }

  const fallback = getCustomerRoster()[0];
  if (fallback) {
    state.selectedCustomerId = fallback.customerId;
    saveCustomerState();
    return fallback;
  }

  const created = normalizeCustomerRecord();
  state.customerRoster[created.customerId] = created;
  state.selectedCustomerId = created.customerId;
  saveCustomerState();
  return created;
}

function updateCustomerRoster(profile) {
  const normalized = normalizeCustomerRecord(profile);
  const existing = state.customerRoster[normalized.customerId] || {};
  state.customerRoster[normalized.customerId] = {
    ...existing,
    ...normalized,
  };
  saveCustomerState();
  return state.customerRoster[normalized.customerId];
}

function selectCustomer(customerId) {
  if (!state.customerRoster[customerId]) {
    return;
  }
  state.selectedCustomerId = customerId;
  saveCustomerState();
  render();
}

function createCustomerDraft() {
  const takenIds = new Set(getCustomerRoster().map((profile) => profile.customerId));
  let index = getCustomerRoster().length + 1;
  let customerId = `cust-memory-${String(index).padStart(3, "0")}`;

  while (takenIds.has(customerId)) {
    index += 1;
    customerId = `cust-memory-${String(index).padStart(3, "0")}`;
  }

  const profile = updateCustomerRoster({
    customerId,
    customerName: `Test User ${index}`,
    customerContact: `+2348000001${String(index).padStart(3, "0")}`,
    language: "en",
    preferredChannel: "sms",
  });
  state.selectedCustomerId = profile.customerId;
  setNotice(`Created test reporter ${profile.customerId}.`);
  saveCustomerState();
  render();
}

function deleteSelectedCustomer() {
  const selectedCustomer = getSelectedCustomerProfile();
  if (PRESET_CUSTOMER_IDS.has(selectedCustomer.customerId)) {
    setNotice("Preset test reporters cannot be deleted.", "error");
    render();
    return;
  }

  delete state.customerRoster[selectedCustomer.customerId];
  delete state.customerProfiles[selectedCustomer.customerId];
  delete state.customerConversations[selectedCustomer.customerId];
  state.customerTimeline = state.customerTimeline.filter(
    (entry) => entry.customerId !== selectedCustomer.customerId,
  );

  const fallbackCustomer = getCustomerRoster()[0];
  state.selectedCustomerId = fallbackCustomer?.customerId || CUSTOMER_PRESETS[0].customerId;
  saveCustomerState();
  setNotice(`Deleted local test reporter ${selectedCustomer.customerId}.`);
  render();
}

function getCustomerTimeline(customerId) {
  return state.customerTimeline.filter((entry) => entry.customerId === customerId);
}

function getCustomerLastEvent(customerId) {
  const entries = getCustomerTimeline(customerId);
  return entries.length ? entries[entries.length - 1] : null;
}

function getCustomerConversationMap(customerId) {
  return state.customerConversations[customerId] || {};
}

function jsonText(value) {
  return JSON.stringify(value, null, 2);
}

function summarizeToken(token) {
  if (!token) {
    return "No active bearer token";
  }
  return `${token.slice(0, 18)}...${token.slice(-12)}`;
}

function authHeaders() {
  if (!state.session?.token) {
    throw new Error("Login required before calling protected routes.");
  }

  return {
    Authorization: `Bearer ${state.session.token}`,
    "Content-Type": "application/json",
  };
}

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, options);
  const contentType = response.headers.get("content-type") || "";
  const payload = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const detail =
      typeof payload === "object" && payload && "detail" in payload
        ? payload.detail
        : typeof payload === "string"
          ? payload
          : "Request failed.";
    throw new Error(detail);
  }

  return payload;
}

function addActivity(title, payload, kind = "success") {
  state.activity.unshift({
    id: crypto.randomUUID(),
    title,
    payload,
    kind,
    at: new Date().toLocaleTimeString(),
  });
  state.activity = state.activity.slice(0, 14);
}

function setNotice(message, kind = "success") {
  state.notice = { message, kind };
}

function clearNotice() {
  state.notice = null;
}

function setScreen(screen) {
  state.screen = screen;
  window.location.hash = screen === "customer" ? "customer" : "operations";
  render();
}

async function handleLogin(formData) {
  const email = formData.get("email");
  const password = formData.get("password");
  const payload = await request("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });

  state.session = {
    email,
    role: payload.role,
    token: payload.access_token,
    expiresIn: payload.expires_in,
    loggedInAt: new Date().toISOString(),
  };
  saveSession(state.session);
  addActivity("Authenticated platform session", payload);
  setNotice(`Logged in as ${email} (${payload.role}).`);
  await hydrateOperationsData();
  render();
}

function handleLogout() {
  state.session = null;
  state.users = [];
  state.dashboard = null;
  state.lastResponse = null;
  state.selectedConversationId = "";
  saveSession(null);
  addActivity("Cleared platform session", { session: "removed" });
  setNotice("Signed out from the operations console.");
  render();
}

async function refreshUsers() {
  const users = await request("/api/users", {
    headers: authHeaders(),
  });
  state.users = users;
  addActivity("Loaded user directory", { count: users.length });
}

async function refreshDashboard() {
  const dashboard = await request("/api/dashboard/summary", {
    headers: authHeaders(),
  });
  state.dashboard = dashboard;
  addActivity("Loaded dashboard summary", dashboard);
}

async function hydrateOperationsData() {
  const capabilities = getCapabilities();
  const jobs = [];

  if (capabilities.canViewUsers) {
    jobs.push(refreshUsers());
  }
  if (capabilities.canViewDashboard) {
    jobs.push(refreshDashboard());
  }

  if (!jobs.length) {
    return;
  }
  await Promise.all(jobs);
}

async function createUser(formData) {
  const payload = {
    email: formData.get("email"),
    full_name: formData.get("full_name"),
    role: formData.get("role"),
    password: formData.get("password"),
  };

  const result = await request("/api/users", {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify(payload),
  });
  state.lastResponse = result;
  await refreshUsers();
  setNotice(`Created user ${result.email}.`);
  addActivity("Created platform user", result);
}

async function createConversation(formData) {
  const payload = {
    customer_id: formData.get("customer_id"),
    channel: formData.get("channel"),
    customer_name: formData.get("customer_name") || null,
    customer_contact: formData.get("customer_contact") || null,
    language: formData.get("language") || "en",
  };

  const result = await request("/api/conversations", {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify(payload),
  });
  state.selectedConversationId = result.id;
  state.lastResponse = result;
  setNotice(`Created conversation ${result.id}.`);
  addActivity("Opened customer conversation", result);
  const capabilities = getCapabilities();
  if (capabilities.canViewDashboard) {
    await refreshDashboard();
  }
}

async function sendCustomerMessage(formData) {
  const selectedCustomer = getSelectedCustomerProfile();
  const payload = {
    customer_id: formData.get("customer_id") || selectedCustomer.customerId,
    channel: formData.get("channel") || selectedCustomer.preferredChannel,
    content: formData.get("content"),
    customer_name: formData.get("customer_name") || selectedCustomer.customerName || null,
    customer_contact: formData.get("customer_contact") || selectedCustomer.customerContact || null,
    language: formData.get("language") || selectedCustomer.language || "en",
  };

  const result = await request("/public/customer/messages", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  state.lastResponse = result;
  state.selectedCustomerId = payload.customer_id;
  updateCustomerRoster({
    customerId: payload.customer_id,
    customerName: payload.customer_name || selectedCustomer.customerName || "Guest user",
    customerContact: payload.customer_contact || selectedCustomer.customerContact || "Not provided",
    language: payload.language,
    preferredChannel: payload.channel,
  });
  state.customerProfiles[payload.customer_id] = {
    customerId: payload.customer_id,
    customerName: payload.customer_name || selectedCustomer.customerName || "Guest user",
    customerContact: payload.customer_contact || selectedCustomer.customerContact || "Not provided",
    language: payload.language,
  };
  state.customerConversations[payload.customer_id] ||= {};
  state.customerConversations[payload.customer_id][payload.channel] = result.conversation.id;
  state.customerTimeline.push({
    id: crypto.randomUUID(),
    customerId: payload.customer_id,
    channel: payload.channel,
    outbound: false,
    content: payload.content,
    at: new Date().toLocaleTimeString(),
  });
  state.customerTimeline.push({
    id: crypto.randomUUID(),
    customerId: payload.customer_id,
    channel: payload.channel,
    outbound: true,
    content: result.result.reply.content,
    at: new Date().toLocaleTimeString(),
    conversationId: result.conversation.id,
    memoryMessagesUsed: result.result.memory_messages_used,
  });
  state.customerTimeline = state.customerTimeline.slice(-30);
  
  setNotice(
    `Reporter ${payload.customer_id} sent a ${payload.channel} emergency message. Memory used: ${result.result.memory_messages_used}.`,
  );
  addActivity("Customer simulator message processed", result);
  saveCustomerState();

  const capabilities = getCapabilities();
  if (capabilities.canViewDashboard && state.session?.token) {
    refreshDashboard()
      .then(() => {
        render();
      })
      .catch((error) => {
        addActivity("Failed: auto refresh dashboard", { error: error.message }, "error");
        render();
      });
  }
}

function bindForm(selector, handler, options = {}) {
  const form = document.querySelector(selector);
  if (!form) {
    return;
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const action = form.dataset.action;
    const formData = new FormData(form);
    
    clearNotice();
    state.loadingAction = action;
    render();
    
    try {
      await handler(formData);
      
      const newForm = document.querySelector(`form[data-action='${action}']`);
      if (options.reset === "all" && newForm) {
        newForm.reset();
      } else if (options.reset === "message-only" && newForm) {
        const contentField = newForm.querySelector("[name='content']");
        if (contentField) {
          contentField.value = "";
        }
      }
      
      state.loadingAction = null;
      render();
    } catch (error) {
      state.loadingAction = null;
      setNotice(error.message, "error");
      addActivity(`Failed: ${action}`, { error: error.message }, "error");
      render();
    }
  });
}

function bindButtons() {
  document.querySelectorAll("[data-screen]").forEach((button) => {
    button.addEventListener("click", () => setScreen(button.dataset.screen));
  });

  const signOutButton = document.querySelector("[data-role='logout']");
  if (signOutButton) {
    signOutButton.addEventListener("click", handleLogout);
  }

  const refreshUsersButton = document.querySelector("[data-role='refresh-users']");
  if (refreshUsersButton) {
    refreshUsersButton.addEventListener("click", async () => {
      try {
        clearNotice();
        await refreshUsers();
        setNotice("User list refreshed.");
      } catch (error) {
        setNotice(error.message, "error");
        addActivity("Failed: refresh users", { error: error.message }, "error");
      }
      render();
    });
  }

  const refreshDashboardButton = document.querySelector("[data-role='refresh-dashboard']");
  if (refreshDashboardButton) {
    refreshDashboardButton.addEventListener("click", async () => {
      try {
        clearNotice();
        await refreshDashboard();
        setNotice("Dashboard summary refreshed.");
      } catch (error) {
        setNotice(error.message, "error");
        addActivity("Failed: refresh dashboard", { error: error.message }, "error");
      }
      render();
    });
  }
}

function bindCustomerWorkspace() {
  document.querySelectorAll("[data-customer-select]").forEach((button) => {
    button.addEventListener("click", () => {
      selectCustomer(button.dataset.customerSelect);
    });
  });

  const newCustomerButton = document.querySelector("[data-customer-new]");
  if (newCustomerButton) {
    newCustomerButton.addEventListener("click", createCustomerDraft);
  }

  const deleteCustomerButton = document.querySelector("[data-customer-delete]");
  if (deleteCustomerButton) {
    deleteCustomerButton.addEventListener("click", deleteSelectedCustomer);
  }

  document.querySelectorAll("[data-customer-field]").forEach((field) => {
    const eventName = field.tagName === "SELECT" ? "change" : "input";
    field.addEventListener(eventName, () => {
      const selectedCustomer = getSelectedCustomerProfile();
      state.customerRoster[selectedCustomer.customerId] = {
        ...selectedCustomer,
        [field.dataset.customerField]: field.value,
      };
      if (
        state.customerProfiles[selectedCustomer.customerId]
        && ["customerName", "customerContact", "language"].includes(field.dataset.customerField)
      ) {
        state.customerProfiles[selectedCustomer.customerId] = {
          ...state.customerProfiles[selectedCustomer.customerId],
          [field.dataset.customerField]: field.value,
        };
      }
      saveCustomerState();
    });
  });
}

function renderScreenSwitch() {
  return `
    <div class="screen-switch">
      <button class="switch-button ${state.screen === "operations" ? "active" : ""}" data-screen="operations" type="button">
        Command Desk
      </button>
      <button class="switch-button ${state.screen === "customer" ? "active" : ""}" data-screen="customer" type="button">
        Web Chat
      </button>
    </div>
  `;
}

function renderMetrics() {
  const fallback = {
    total_conversations: 0,
    active_conversations: 0,
    escalations: 0,
    messages_today: 0,
  };
  const metrics = state.dashboard || fallback;

  return `
    <article class="metric-card">
      <div class="metric-label">Total Incident Threads</div>
      <div class="metric-value">${metrics.total_conversations}</div>
    </article>
    <article class="metric-card">
      <div class="metric-label">Active Emergency Threads</div>
      <div class="metric-value">${metrics.active_conversations}</div>
    </article>
    <article class="metric-card">
      <div class="metric-label">Critical Escalations</div>
      <div class="metric-value">${metrics.escalations}</div>
    </article>
    <article class="metric-card">
      <div class="metric-label">Emergency Messages Today</div>
      <div class="metric-value">${metrics.messages_today}</div>
    </article>
  `;
}

function renderUsersTable() {
  if (!state.users.length) {
    return `<p class="muted">No users loaded yet for this role.</p>`;
  }

  const rows = state.users
    .map(
      (user) => `
        <tr>
          <td>${user.full_name}</td>
          <td>${user.email}</td>
          <td>${user.role}</td>
          <td>${new Date(user.created_at).toLocaleString()}</td>
        </tr>
      `,
    )
    .join("");

  return `
    <table class="table">
      <thead>
        <tr>
          <th>Name</th>
          <th>Email</th>
          <th>Role</th>
          <th>Created</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table>
  `;
}

function renderChannelBreakdown() {
  const entries = Object.entries(state.dashboard?.channel_breakdown || {});
  if (!entries.length) {
    return `<p class="muted">No emergency channel activity yet.</p>`;
  }

  return `
    <div class="channel-breakdown">
      ${entries
        .map(
          ([channel, count]) => `
            <div class="channel-row">
              <span>${channel}</span>
              <strong>${count}</strong>
            </div>
          `,
        )
        .join("")}
    </div>
  `;
}

function renderActivity() {
  if (!state.activity.length) {
    return `<p class="muted">Emergency actions, alerts, and API responses will appear here.</p>`;
  }

  return state.activity
    .map(
      (entry) => `
        <article class="activity-entry">
          <header>
            <strong>${entry.title}</strong>
            <span>${entry.at}</span>
          </header>
          <div class="code-block">${jsonText(entry.payload)}</div>
        </article>
      `,
    )
    .join("");
}

function renderCustomerSummary() {
  const customers = Object.values(state.customerProfiles);
  if (!customers.length) {
    return `<p class="muted">No active emergency sessions yet. Start a report from the web chat workspace to populate this view.</p>`;
  }

  return customers
    .map((profile) => {
      const channelMap = state.customerConversations[profile.customerId] || {};
      const channels = Object.entries(channelMap)
        .map(([channel, conversationId]) => `${channel}: ${conversationId}`)
        .join("<br />");
      return `
        <div class="customer-summary-card">
          <strong>${profile.customerName}</strong>
          <span>${profile.customerId}</span>
          <span>${profile.customerContact}</span>
          <span>${channels || "No active incident thread yet"}</span>
        </div>
      `;
    })
    .join("");
}

function renderCustomerRoster() {
  return getCustomerRoster()
    .map((profile) => {
      const isActive = profile.customerId === state.selectedCustomerId;
      const events = getCustomerTimeline(profile.customerId);
      const lastEvent = getCustomerLastEvent(profile.customerId);
      const conversationMap = getCustomerConversationMap(profile.customerId);

      return `
        <button
          class="customer-roster-item ${isActive ? "active" : ""}"
          type="button"
          data-customer-select="${profile.customerId}"
        >
          <div class="customer-roster-title">
            <strong>${profile.customerName}</strong>
            <span>${profile.customerId}</span>
          </div>
          <p>${profile.customerContact}</p>
          <div class="customer-roster-meta">
            <span>${events.length} events</span>
            <span>${Object.keys(conversationMap).length} channels</span>
          </div>
          <small>${lastEvent ? `${lastEvent.channel} · ${lastEvent.at}` : "No emergency history yet"}</small>
        </button>
      `;
    })
    .join("");
}

function renderSelectedCustomerThreads(customerId) {
  const conversationMap = getCustomerConversationMap(customerId);
  const entries = Object.entries(conversationMap);

  if (!entries.length) {
    return `<p class="muted">No active channel threads yet for this reporter. Send an emergency message to start one.</p>`;
  }

  return `
    <div class="customer-thread-list">
      ${entries
        .map(
          ([channel, conversationId]) => `
            <div class="thread-chip">
              <span>${channel}</span>
              <strong>${conversationId}</strong>
            </div>
          `,
        )
        .join("")}
    </div>
  `;
}

function renderCustomerTimeline(customerId) {
  const entries = getCustomerTimeline(customerId);
  const selectedCustomer = getSelectedCustomerProfile();

  if (!entries.length) {
    return `
      <div class="chat-empty-state">
        <strong>No emergency conversation yet for ${selectedCustomer.customerName}.</strong>
        <p>Send an incident report on one channel, then switch channels or users to test whether VitalLink preserves the right context.</p>
      </div>
    `;
  }

  return entries
    .map(
      (entry) => `
        <article class="chat-bubble ${entry.outbound ? "assistant" : "customer"}">
          <header>
            <strong>${entry.outbound ? "VitalLink Assistant" : selectedCustomer.customerName}</strong>
            <span>${entry.channel} · ${entry.at}</span>
          </header>
          <p>${entry.content}</p>
          ${
            entry.outbound
              ? `<footer>conversation: ${entry.conversationId} · memory used: ${entry.memoryMessagesUsed}</footer>`
              : ""
          }
        </article>
      `,
    )
    .join("");
}

function renderUserManagementCard() {
  const capabilities = getCapabilities();
  return `
    <article class="section-card users" style="margin-top: 18px;">
      <div class="section-header">
        <div>
          <h3>User Management</h3>
          <p>Create internal dispatch, analyst, and admin accounts for the VitalLink command desk.</p>
        </div>
        ${
          capabilities.canViewUsers
            ? '<button class="button secondary" type="button" data-role="refresh-users">Refresh Users</button>'
            : '<span class="pill">admin or analyst required</span>'
        }
      </div>

      ${
        capabilities.canCreateUsers
          ? `
            <form id="user-form" data-action="create-user">
              <div class="form-grid">
                <div class="field">
                  <label for="user-name">Full Name</label>
                  <input id="user-name" name="full_name" type="text" placeholder="Dispatch Lead" required />
                </div>
                <div class="field">
                  <label for="user-email">Email</label>
                  <input id="user-email" name="email" type="email" placeholder="dispatcher@vitallink.app" required />
                </div>
                <div class="field">
                  <label for="user-role">Role</label>
                  <select id="user-role" name="role">
                    <option value="operator">operator</option>
                    <option value="analyst">analyst</option>
                    <option value="admin">admin</option>
                  </select>
                </div>
                <div class="field">
                  <label for="user-password">Password</label>
                  <input id="user-password" name="password" type="password" minlength="12" placeholder="Minimum 12 characters" required />
                </div>
              </div>
              <div class="actions">
                <button class="button primary" type="submit" ${state.loadingAction === "create-user" ? "disabled" : ""}>
                  ${state.loadingAction === "create-user" ? "Processing..." : "Create User"}
                </button>
              </div>
            </form>
          `
          : '<p class="muted">This role cannot create users.</p>'
      }

      <div class="code-block">${capabilities.canViewUsers ? renderUsersTable() : "User directory hidden for this role."}</div>
    </article>
  `;
}

function renderOperationsView() {
  const capabilities = getCapabilities();
  const role = state.session?.role || "guest";

  return `
    <section class="hero">
      <div>
        <h2>VitalLink Command Desk</h2>
        <p>
          Multi-channel emergency response console for admins, operators, and analysts.
          Monitor live incidents, inspect KPIs, validate cross-channel continuity, and review
          how the assistant handles urgent requests across voice, SMS, WhatsApp, and web chat.
        </p>
      </div>
      <div class="token-panel">
        <strong>Responder Session</strong>
        <p>${state.session?.email || "Not authenticated"}</p>
        <p>${summarizeToken(state.session?.token)}</p>
        <p>Role: ${role}</p>
        ${state.session?.token ? '<button class="button ghost" type="button" data-role="logout" style="margin-top: 12px;">Sign Out</button>' : ''}
      </div>
    </section>

    <section class="layout-grid">
      ${capabilities.canViewDashboard ? renderMetrics() : ""}

      ${!state.session?.token ? `
      <article class="section-card auth">
        <div class="section-header">
          <div>
            <h3>Login Session</h3>
            <p>Authenticate to unlock emergency monitoring, responder administration, and KPI review.</p>
          </div>
          <span class="pill">locked</span>
        </div>

        <form id="login-form" data-action="login">
          <div class="form-grid">
            <div class="field full">
              <label for="login-email">Email</label>
              <input id="login-email" name="email" type="email" placeholder="admin@example.com" required />
            </div>
            <div class="field full">
              <label for="login-password">Password</label>
              <input id="login-password" name="password" type="password" placeholder="Enter your password" required />
            </div>
          </div>
          <div class="actions">
            <button class="button primary" type="submit" ${state.loadingAction === "login" ? "disabled" : ""}>
              ${state.loadingAction === "login" ? "Processing..." : "Sign In"}
            </button>
          </div>
        </form>
      </article>
      ` : ''}

      <article class="section-card dashboard">
        <div class="section-header">
          <div>
            <h3>Emergency Overview</h3>
            <p>Watch incident metrics update as reporters send requests from the VitalLink web chat workspace.</p>
          </div>
          ${
            capabilities.canViewDashboard
              ? '<button class="button secondary" type="button" data-role="refresh-dashboard">Refresh KPIs</button>'
              : '<span class="pill">admin or analyst required</span>'
          }
        </div>

        ${
          capabilities.canViewDashboard
            ? `${renderChannelBreakdown()}<div class="code-block">${jsonText(state.dashboard || { status: "No dashboard data loaded yet." })}</div>`
            : '<p class="muted">Dashboard analytics are hidden for this role.</p>'
        }
      </article>

      <article class="section-card customer-sessions">
        <div class="section-header">
          <div>
            <h3>Active Emergency Sessions</h3>
            <p>Track reporter IDs and channel thread continuity for incidents currently active in the simulator.</p>
          </div>
          <span class="pill">${Object.keys(state.customerProfiles).length} reporters</span>
        </div>
        <div class="customer-summary-grid">
          ${renderCustomerSummary()}
        </div>
      </article>
    </section>
  `;
}

function renderCustomerView() {
  const selectedCustomer = getSelectedCustomerProfile();
  const selectedTimeline = getCustomerTimeline(selectedCustomer.customerId);
  const canDeleteSelectedCustomer = !PRESET_CUSTOMER_IDS.has(selectedCustomer.customerId);

  return `
    <section class="hero">
      <div>
        <h2>VitalLink Web Chat</h2>
        <p>
          Simulate a reporter speaking with VitalLink in real time. Switch users, change
          channels, and compare replies to verify that the assistant understands emergencies,
          gives context-aware first aid guidance, and preserves continuity across channels.
        </p>
      </div>
      <div class="token-panel">
        <strong>Active Reporter</strong>
        <p>${selectedCustomer.customerName}</p>
        <p>${selectedCustomer.customerId}</p>
        <p>No login required for this simulator.</p>
        <p>Preferred channel: ${selectedCustomer.preferredChannel}</p>
      </div>
    </section>

    <section class="layout-grid">
      <article class="section-card customer-roster">
        <div class="section-header customer-roster-header">
          <div>
            <h3>Test Reporters</h3>
            <p>Switch identities to confirm that VitalLink keeps emergency context attached to the right reporter across channels.</p>
            <div class="customer-roster-actions">
              <button class="button secondary" type="button" data-customer-new>New Test Reporter</button>
              <button
                class="button ghost"
                type="button"
                data-customer-delete
                ${canDeleteSelectedCustomer ? "" : "disabled"}
              >
                Delete Selected Test Reporter
              </button>
            </div>
          </div>
        </div>
        <div class="customer-roster-list">
          ${renderCustomerRoster()}
        </div>
      </article>

      <article class="section-card customer-chat">
        <div class="section-header">
          <div>
            <h3>${selectedCustomer.customerName}</h3>
            <p>${selectedCustomer.customerId} · ${selectedCustomer.customerContact} · language ${selectedCustomer.language}</p>
          </div>
          <span class="pill">${selectedTimeline.length} events</span>
        </div>

        <div class="customer-thread-panel">
          <div>
            <strong>Active Incident Threads</strong>
            <p>These channel conversation IDs should stay coherent as the same reporter moves across voice, SMS, WhatsApp, and web chat.</p>
          </div>
          ${renderSelectedCustomerThreads(selectedCustomer.customerId)}
        </div>

        <div class="chat-session-shell">
          <div class="chat-timeline customer-chat-timeline">
            ${renderCustomerTimeline(selectedCustomer.customerId)}
          </div>

          <form id="customer-form" class="customer-chat-form" data-action="customer-message">
            <input name="customer_id" type="hidden" value="${selectedCustomer.customerId}" />

            <div class="customer-profile-grid">
              <div class="field">
                <label for="customer-name">Reporter Name</label>
                <input
                  id="customer-name"
                  name="customer_name"
                  type="text"
                  value="${selectedCustomer.customerName}"
                  data-customer-field="customerName"
                  required
                />
              </div>
              <div class="field">
                <label for="customer-contact">Reporter Contact</label>
                <input
                  id="customer-contact"
                  name="customer_contact"
                  type="text"
                  value="${selectedCustomer.customerContact}"
                  data-customer-field="customerContact"
                />
              </div>
              <div class="field">
                <label for="customer-language">Response Language</label>
                <input
                  id="customer-language"
                  name="language"
                  type="text"
                  value="${selectedCustomer.language}"
                  data-customer-field="language"
                />
              </div>
              <div class="field">
                <label for="customer-channel">Reporting Channel</label>
                <select
                  id="customer-channel"
                  name="channel"
                  data-customer-field="preferredChannel"
                >
                  <option value="sms" ${selectedCustomer.preferredChannel === "sms" ? "selected" : ""}>sms</option>
                  <option value="whatsapp" ${selectedCustomer.preferredChannel === "whatsapp" ? "selected" : ""}>whatsapp</option>
                  <option value="voice" ${selectedCustomer.preferredChannel === "voice" ? "selected" : ""}>voice</option>
                </select>
              </div>
            </div>

            <div class="field full">
              <label for="customer-content">Emergency Message</label>
              <textarea
                id="customer-content"
                name="content"
                placeholder="Describe the emergency here, then switch channels or reporters to test VitalLink's continuity and guidance."
                required
              ></textarea>
            </div>

            <div class="actions customer-chat-actions">
              <div class="chat-context-note">
                <strong>Emergency continuity test</strong>
                <span>Keep the same reporter selected, switch the channel, and check whether the reply preserves incident context and guidance.</span>
              </div>
              <button class="button primary" type="submit" ${state.loadingAction === "customer-message" ? "disabled" : ""}>
                ${state.loadingAction === "customer-message" ? "Processing..." : "Send Emergency Message"}
              </button>
            </div>
          </form>
        </div>
      </article>

      <article class="section-card customer-context">
        <div class="section-header">
          <div>
            <h3>Response Check</h3>
            <p>Use this panel to verify channel continuity, incident memory, and whether the selected reporter has prior emergency context.</p>
          </div>
          <span class="pill">${Object.keys(getCustomerConversationMap(selectedCustomer.customerId)).length} channels</span>
        </div>

        <div class="customer-context-stack">
          <div class="customer-context-card">
            <strong>Current Reporter</strong>
            <span>${selectedCustomer.customerName}</span>
            <span>${selectedCustomer.customerId}</span>
          </div>
          <div class="customer-context-card">
            <strong>Incident History</strong>
            <span>${selectedTimeline.length} events recorded locally in this workspace.</span>
            <span>${selectedTimeline.length ? "Switch channels and compare the guidance while watching the thread IDs above." : "No history yet for this reporter."}</span>
          </div>
          <div class="customer-context-card">
            <strong>VitalLink Goal</strong>
            <span>The same reporter ID should preserve emergency context and first-aid continuity even when the channel changes.</span>
            <span>Different reporter IDs should remain isolated while the system triggers the right alerts and recommendations.</span>
          </div>
        </div>
      </article>
    </section>
  `;
}

function render() {
  const app = document.querySelector("#app");

  app.innerHTML = `
    <div class="shell">
      <aside class="rail">
        <div class="rail-badge">VitalLink</div>
        <h1>Coordinate emergency response and test every reporting channel.</h1>
        <p class="rail-copy">
          One frontend now serves two distinct surfaces: the VitalLink command desk for internal
          responders and a web chat simulator for testing how emergency context carries across channels.
        </p>

        ${renderScreenSwitch()}

        <div class="status-chip">
          <strong>API Base</strong>
          <span>${API_BASE}</span>
        </div>

        <div class="status-chip">
          <strong>Session Role</strong>
          <span>${state.session?.role || "guest"}</span>
        </div>

        <div class="rail-list">
          <div class="rail-item">
            <span>Command Desk</span>
            <span>Admins, analysts, and responders use this to monitor incidents, users, and emergency KPIs.</span>
          </div>
          <div class="rail-item">
            <span>Reporting Channels</span>
            <span>VitalLink supports Voice, SMS, WhatsApp, and Web Chat for emergency reporting and assistance.</span>
          </div>
          <div class="rail-item">
            <span>Critical Assistance</span>
            <span>The assistant should understand emergencies, provide first aid guidance, preserve continuity, and trigger alerts or recommendations.</span>
          </div>
        </div>
      </aside>

      <main class="main">
        ${state.notice ? `<div class="notice ${state.notice.kind}">${state.notice.message}</div>` : ""}

        ${state.screen === "customer" ? renderCustomerView() : renderOperationsView()}

        <section class="section-card activity" style="margin-top: 18px;">
          <div class="section-header">
            <div>
              <h3>Action Trail</h3>
              <p>Recent successful requests and failures from the command desk and VitalLink web chat.</p>
            </div>
            <span class="pill">${state.activity.length} entries</span>
          </div>
          <div class="activity-log">${renderActivity()}</div>
        </section>

        <section class="section-card" style="margin-top: 18px;">
          <div class="section-header">
            <div>
              <h3>Last API Response</h3>
              <p>The most recent raw payload returned by the VitalLink backend.</p>
            </div>
          </div>
          <div class="code-block">${jsonText(state.lastResponse || { status: "No request made yet." })}</div>
        </section>

        ${state.screen === "operations" ? renderUserManagementCard() : ""}
      </main>
    </div>
  `;

  bindForm("#login-form", handleLogin);
  bindForm("#user-form", createUser, { reset: "all" });
  bindForm("#customer-form", sendCustomerMessage, { reset: "message-only" });
  bindButtons();
  bindCustomerWorkspace();
}

async function bootstrap() {
  render();

  if (!state.session?.token) {
    return;
  }

  try {
    await hydrateOperationsData();
    render();
  } catch (error) {
    state.session = null;
    saveSession(null);
    setNotice(`Saved session was rejected: ${error.message}`, "error");
    addActivity("Expired or invalid saved session", { error: error.message }, "error");
    render();
  }
}

window.addEventListener("hashchange", () => {
  state.screen = window.location.hash === "#customer" ? "customer" : "operations";
  render();
});

bootstrap();
