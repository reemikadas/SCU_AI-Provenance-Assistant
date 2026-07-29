const form = document.querySelector("#question-form");
const input = document.querySelector("#question");
const conversation = document.querySelector("#conversation");
const submitButton = document.querySelector("#submit-button");
const clearButton = document.querySelector("#clear-chat");
const newChatButton = document.querySelector("#new-chat");
const chatHistory = document.querySelector("#chat-history");
const suggestions = document.querySelectorAll(".suggestion");
const fieldSearch = document.querySelector("#field-search");
const fieldGroups = document.querySelectorAll(".field-group");
const noFields = document.querySelector("#no-fields");
const fieldGuide = document.querySelector(".field-guide");
const fieldGuideSlot = document.querySelector("#field-guide-slot");
const PROVENANCE_LOGO_HTML =
  '<img class="provenance-logo" src="/static/images/ai-provenance-logo.png" alt="">';

if (fieldGuide && fieldGuideSlot) {
  fieldGuideSlot.appendChild(fieldGuide);
}

fieldGroups.forEach((group) => {
  group.addEventListener("toggle", () => {
    if (!group.open || fieldSearch?.value.trim()) return;
    fieldGroups.forEach((otherGroup) => {
      if (otherGroup !== group) otherGroup.open = false;
    });
  });
});

const STORAGE_KEY = "ai-provenance-chats-v1";
const MAX_SAVED_CHATS = 30;
const MAX_STORED_ROWS = 20;
const PAGE_SIZE_OPTIONS = [25, 50, 100];
const DEFAULT_PAGE_SIZE = 25;
const WELCOME_MESSAGE =
  "Welcome. I can help you search artwork metadata and provenance records. What would you like to investigate?";

let chats = loadChats();
let activeChatId = chats[0]?.id || null;
let isLoading = false;

if (!activeChatId) createNewChat();
renderActiveChat();

function createId() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return `chat-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function emptyChat() {
  const now = new Date().toISOString();
  return {
    id: createId(),
    title: "New research",
    createdAt: now,
    updatedAt: now,
    messages: [],
    modelHistory: [],
    latestSql: null,
    composerOpen: false,
  };
}

function loadChats() {
  try {
    const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter((chat) => chat && typeof chat.id === "string")
      .map((chat) => ({
        id: chat.id,
        title: chat.title || "Previous research",
        createdAt: chat.createdAt || new Date().toISOString(),
        updatedAt: chat.updatedAt || chat.createdAt || new Date().toISOString(),
        messages: Array.isArray(chat.messages) ? chat.messages : [],
        modelHistory: Array.isArray(chat.modelHistory) ? chat.modelHistory.slice(-6) : [],
        latestSql: chat.latestSql || null,
        composerOpen: Boolean(
          chat.composerOpen && Array.isArray(chat.messages) && chat.messages.length
        ),
      }));
  } catch (_error) {
    return [];
  }
}

function storedChats({ includeRows }) {
  return chats.slice(0, MAX_SAVED_CHATS).map((chat) => ({
    ...chat,
    messages: chat.messages.map((message) => {
      const options = { ...(message.options || {}) };
      if (Array.isArray(options.rows)) {
        if (!includeRows) {
          options.rows = [];
          options.previewOnly = true;
        } else if (options.rows.length > MAX_STORED_ROWS) {
          options.rows = options.rows.slice(0, MAX_STORED_ROWS);
          options.previewOnly = true;
        }
      }
      return { ...message, options };
    }),
  }));
}

function saveChats() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(storedChats({ includeRows: true })));
  } catch (_error) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(storedChats({ includeRows: false })));
    } catch (_ignored) {
      // The current session continues even when browser storage is unavailable.
    }
  }
}

function currentChat() {
  return chats.find((chat) => chat.id === activeChatId) || null;
}

function createNewChat() {
  if (isLoading) return;
  const chat = emptyChat();
  chats.unshift(chat);
  activeChatId = chat.id;
  saveChats();
  renderActiveChat();
}

function makeChatTitle(question) {
  const compact = question.replace(/\s+/g, " ").trim();
  return compact.length > 44 ? `${compact.slice(0, 44)}…` : compact;
}

function formatChatDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Saved chat";
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

function renderChatHistory() {
  chatHistory.replaceChildren();
  if (!chats.length) {
    const empty = document.createElement("p");
    empty.className = "history-empty";
    empty.textContent = "Your previous research chats will appear here.";
    chatHistory.appendChild(empty);
    return;
  }

  chats.forEach((chat) => {
    const item = document.createElement("div");
    item.className = `history-item${chat.id === activeChatId ? " active" : ""}`;

    const select = document.createElement("button");
    select.type = "button";
    select.className = "history-select";
    select.disabled = isLoading;
    const title = document.createElement("strong");
    title.textContent = chat.title;
    const date = document.createElement("small");
    date.textContent = formatChatDate(chat.updatedAt);
    select.append(title, date);
    select.addEventListener("click", () => {
      if (isLoading) return;
      activeChatId = chat.id;
      renderActiveChat();
    });

    const rename = document.createElement("button");
    rename.type = "button";
    rename.className = "history-action";
    rename.textContent = "✎";
    rename.title = "Rename chat";
    rename.setAttribute("aria-label", `Rename ${chat.title}`);
    rename.disabled = isLoading;
    rename.addEventListener("click", () => renameChat(chat.id));

    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "history-action";
    remove.textContent = "×";
    remove.title = "Delete chat";
    remove.setAttribute("aria-label", `Delete ${chat.title}`);
    remove.disabled = isLoading;
    remove.addEventListener("click", () => deleteChat(chat.id));

    item.append(select, rename, remove);
    chatHistory.appendChild(item);
  });
}

function renameChat(chatId) {
  if (isLoading) return;
  const chat = chats.find((item) => item.id === chatId);
  if (!chat) return;
  const title = window.prompt("Rename this chat", chat.title)?.trim();
  if (!title) return;
  chat.title = title.slice(0, 60);
  chat.updatedAt = new Date().toISOString();
  saveChats();
  renderChatHistory();
}

function deleteChat(chatId) {
  if (isLoading) return;
  const chat = chats.find((item) => item.id === chatId);
  if (!chat || !window.confirm(`Delete “${chat.title}”?`)) return;
  chats = chats.filter((item) => item.id !== chatId);
  if (!chats.length) chats.push(emptyChat());
  if (activeChatId === chatId) activeChatId = chats[0].id;
  saveChats();
  renderActiveChat();
}

function renderActiveChat() {
  conversation.replaceChildren();
  const chat = currentChat();
  const hasMessages = Boolean(chat?.messages.length);
  const composerOpen = Boolean(chat?.composerOpen || hasMessages);
  if (!hasMessages) {
    renderMessage({ role: "assistant", content: WELCOME_MESSAGE, options: {} });
    if (!composerOpen) renderWelcomeAction();
  } else {
    chat.messages.forEach(renderMessage);
  }
  form.hidden = !composerOpen;
  renderChatHistory();
  conversation.scrollTop = conversation.scrollHeight;
}

function appendMessage(chat, role, content, options = {}) {
  const message = { role, content, options };
  chat.composerOpen = true;
  chat.messages.push(message);
  chat.updatedAt = new Date().toISOString();
  if (role === "user" && chat.title === "New research") {
    chat.title = makeChatTitle(content);
  }
  if (chat.id === activeChatId) renderMessage(message);
  saveChats();
  renderChatHistory();
  conversation.scrollTop = conversation.scrollHeight;
}

function revealComposer() {
  const chat = currentChat();
  if (chat) {
    chat.composerOpen = true;
    saveChats();
  }
  form.hidden = false;
  conversation.querySelector(".welcome-action")?.remove();
  form.scrollIntoView({ behavior: "smooth", block: "center" });
  input.focus({ preventScroll: true });
}

function renderWelcomeAction() {
  const action = document.createElement("div");
  action.className = "welcome-action";
  const chatButton = document.createElement("button");
  chatButton.type = "button";
  chatButton.className = "welcome-chat-button";
  chatButton.textContent = "Chat with Provenance Assistant";
  chatButton.setAttribute("aria-controls", "question");
  chatButton.addEventListener("click", revealComposer);
  action.appendChild(chatButton);
  conversation.appendChild(action);
}

function renderMessage(message) {
  const { role, content, options = {} } = message;
  const article = document.createElement("article");
  article.className = `message ${role}-message${options.error ? " error-message" : ""}`;

  if (role === "assistant") {
    const avatar = document.createElement("div");
    avatar.className = "avatar";
    avatar.setAttribute("aria-hidden", "true");
    avatar.innerHTML = PROVENANCE_LOGO_HTML;
    article.appendChild(avatar);
  }

  const body = document.createElement("div");
  body.className = "message-body";
  const paragraph = document.createElement("p");
  paragraph.textContent = content;
  body.appendChild(paragraph);

  if (options.sql) body.appendChild(buildSqlPanel(options.sql));

  if (options.columns?.length && options.rows?.length) {
    body.appendChild(buildResultToolbar(message));
    body.appendChild(buildTable(options.columns, options.rows));
  }

  article.appendChild(body);
  conversation.appendChild(article);
}

function buildSqlPanel(sql) {
  const details = document.createElement("details");
  details.className = "sql-panel";
  details.open = true;
  const summary = document.createElement("summary");
  summary.textContent = "Executed SQL";
  const pre = document.createElement("pre");
  const code = document.createElement("code");
  code.textContent = sql;
  pre.appendChild(code);
  details.append(summary, pre);
  return details;
}

function buildResultToolbar(resultMessage) {
  const options = resultMessage.options || {};
  const page = options.page || 1;
  const pageSize = options.pageSize || DEFAULT_PAGE_SIZE;
  const toolbar = document.createElement("div");
  toolbar.className = "result-toolbar";

  const meta = document.createElement("p");
  meta.className = "result-meta";
  if (options.previewOnly) {
    meta.textContent = "Saved result preview. Run the question again to reload the complete table.";
    toolbar.appendChild(meta);
    return toolbar;
  }

  const firstRecord = (page - 1) * pageSize + 1;
  const lastRecord = firstRecord + options.rows.length - 1;
  const totalCount = options.totalCount ?? lastRecord;
  const resultQuestion = options.question || "Collection search";
  meta.textContent = `Records ${firstRecord.toLocaleString()} to ${lastRecord.toLocaleString()} of ${totalCount.toLocaleString()}.`;
  toolbar.appendChild(meta);

  if (options.baseSql) {
    toolbar.appendChild(
      buildPagination(
        options.baseSql,
        page,
        pageSize,
        Boolean(options.hasMore),
        totalCount,
        resultMessage,
        resultQuestion,
      ),
    );
  }
  return toolbar;
}

function buildPagination(
  baseSql,
  page,
  pageSize,
  hasMore,
  totalCount,
  resultMessage,
  resultQuestion,
) {
  const controls = document.createElement("div");
  controls.className = "pagination";

  const previous = document.createElement("button");
  previous.type = "button";
  previous.textContent = "Previous";
  previous.disabled = page <= 1 || isLoading;
  previous.addEventListener("click", () =>
    loadPage(baseSql, page - 1, pageSize, resultMessage),
  );

  const label = document.createElement("span");
  const totalPages = Math.max(1, Math.ceil(totalCount / pageSize));
  label.textContent = `Page ${page} of ${totalPages}`;

  const next = document.createElement("button");
  next.type = "button";
  next.textContent = "Next";
  next.disabled = !hasMore || isLoading;
  next.addEventListener("click", () =>
    loadPage(baseSql, page + 1, pageSize, resultMessage),
  );

  const sizeLabel = document.createElement("label");
  sizeLabel.className = "page-size-label";
  sizeLabel.textContent = "Rows per page";
  const sizeSelect = document.createElement("select");
  sizeSelect.setAttribute("aria-label", "Rows per page");
  PAGE_SIZE_OPTIONS.forEach((size) => {
    const option = document.createElement("option");
    option.value = String(size);
    option.textContent = String(size);
    sizeSelect.appendChild(option);
  });
  sizeSelect.value = String(pageSize);
  sizeSelect.disabled = isLoading;
  sizeSelect.addEventListener("change", () => {
    loadPage(baseSql, 1, Number(sizeSelect.value), resultMessage);
  });
  sizeLabel.appendChild(sizeSelect);

  const exportButton = document.createElement("button");
  exportButton.type = "button";
  exportButton.className = "export-button";
  exportButton.textContent = "Export all CSV";
  exportButton.title = `Download all ${totalCount.toLocaleString()} matching records`;
  exportButton.addEventListener("click", () =>
    exportCsv(baseSql, resultQuestion, exportButton),
  );

  controls.append(previous, label, next, sizeLabel, exportButton);
  return controls;
}

async function exportCsv(baseSql, resultQuestion, button) {
  const originalLabel = button.textContent;
  button.disabled = true;
  button.textContent = "Preparing CSV...";
  try {
    const response = await fetch("/api/export", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sql: baseSql, question: resultQuestion }),
    });
    if (!response.ok) {
      const data = await response.json();
      throw new Error(data.detail || "The CSV export could not be created.");
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "provenance-results.csv";
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  } catch (error) {
    window.alert(error.message);
  } finally {
    button.disabled = false;
    button.textContent = originalLabel;
  }
}

function buildTable(columns, rows) {
  const wrapper = document.createElement("div");
  wrapper.className = "table-wrap";
  const table = document.createElement("table");
  const head = document.createElement("thead");
  const headRow = document.createElement("tr");
  columns.forEach((column) => {
    const cell = document.createElement("th");
    cell.scope = "col";
    cell.textContent = String(column).replaceAll("_", " ");
    headRow.appendChild(cell);
  });
  head.appendChild(headRow);
  table.appendChild(head);

  const body = document.createElement("tbody");
  rows.forEach((row) => {
    const tableRow = document.createElement("tr");
    row.forEach((value) => {
      const cell = document.createElement("td");
      if (typeof value === "string" && /^https?:\/\//i.test(value)) {
        const link = document.createElement("a");
        link.href = value;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = "Open image";
        cell.appendChild(link);
      } else {
        cell.textContent = value ?? "";
      }
      tableRow.appendChild(cell);
    });
    body.appendChild(tableRow);
  });
  table.appendChild(body);
  wrapper.appendChild(table);
  return wrapper;
}

function setLoading(loading) {
  isLoading = loading;
  submitButton.disabled = loading;
  clearButton.disabled = loading;
  newChatButton.disabled = loading;
  submitButton.querySelector("span").textContent = loading ? "Searching..." : "Search records";
  if (loading) {
    document
      .querySelectorAll(".pagination button, .page-size-label select")
      .forEach((control) => {
        control.disabled = true;
      });
  }
  renderChatHistory();
}

async function askQuestion(question) {
  const chat = currentChat();
  if (!chat || isLoading) return;
  appendMessage(chat, "user", question);
  setLoading(true);

  try {
    const response = await fetch("/api/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        history: chat.modelHistory,
        previous_sql: chat.latestSql,
        page_size: DEFAULT_PAGE_SIZE,
      }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "The request could not be completed.");

    appendMessage(chat, "assistant", data.answer, {
      columns: data.columns,
      rows: data.rows,
      rowCount: data.row_count,
      sql: data.sql,
      baseSql: data.base_sql,
      page: data.page,
      pageSize: data.page_size,
      totalCount: data.total_count,
      question,
      hasMore: data.has_more,
    });
    if (data.sql) chat.latestSql = data.sql;
    chat.modelHistory.push({ role: "user", content: question });
    chat.modelHistory.push({ role: "assistant", content: data.answer });
    chat.modelHistory = chat.modelHistory.slice(-6);
    saveChats();
  } catch (error) {
    appendMessage(chat, "assistant", error.message, { error: true });
  } finally {
    setLoading(false);
    renderActiveChat();
    input.focus();
  }
}

async function loadPage(baseSql, page, pageSize, resultMessage) {
  const chat = currentChat();
  if (!chat || isLoading) return;
  setLoading(true);
  try {
    const response = await fetch("/api/page", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sql: baseSql, page, page_size: pageSize }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "The page could not be loaded.");

    resultMessage.content = data.answer;
    Object.assign(resultMessage.options, {
      columns: data.columns,
      rows: data.rows,
      rowCount: data.row_count,
      sql: data.sql,
      baseSql: data.base_sql,
      page: data.page,
      pageSize: data.page_size,
      totalCount: data.total_count,
      hasMore: data.has_more,
    });
    chat.latestSql = data.sql || chat.latestSql;
    chat.updatedAt = new Date().toISOString();
    saveChats();
  } catch (error) {
    appendMessage(chat, "assistant", error.message, { error: true });
  } finally {
    setLoading(false);
    renderActiveChat();
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const question = input.value.trim();
  if (!question) return;
  input.value = "";
  askQuestion(question);
});

input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});

suggestions.forEach((button) => {
  button.addEventListener("click", () => {
    input.value = button.textContent.trim();
    revealComposer();
  });
});

newChatButton.addEventListener("click", createNewChat);

clearButton.addEventListener("click", () => {
  if (isLoading) return;
  const chat = currentChat();
  if (!chat || !chat.messages.length) return;
  if (!window.confirm("Clear all messages in this chat? This cannot be undone.")) return;
  chat.messages = [];
  chat.modelHistory = [];
  chat.latestSql = null;
  chat.composerOpen = false;
  chat.updatedAt = new Date().toISOString();
  saveChats();
  renderActiveChat();
});

fieldSearch?.addEventListener("input", () => {
  const search = fieldSearch.value.trim().toLocaleLowerCase();
  let visibleCount = 0;
  fieldGroups.forEach((group) => {
    let groupCount = 0;
    group.querySelectorAll(".field-entry").forEach((entry) => {
      const matches = !search || entry.textContent.toLocaleLowerCase().includes(search);
      entry.hidden = !matches;
      if (matches) groupCount += 1;
    });
    group.hidden = groupCount === 0;
    group.open = Boolean(search && groupCount);
    visibleCount += groupCount;
  });
  noFields.hidden = visibleCount > 0;
});
