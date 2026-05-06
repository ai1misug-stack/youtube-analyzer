/* ============================================================
   main.js — YouTube Analyzer フロントエンドロジック
   ============================================================ */

// ── DOM refs ──────────────────────────────────────────────────
const searchInput    = document.getElementById("searchInput");
const searchBtn      = document.getElementById("searchBtn");
const filterSection  = document.getElementById("filterSection");
const applyFilterBtn = document.getElementById("applyFilterBtn");
const loadingEl      = document.getElementById("loadingEl");
const errorEl        = document.getElementById("errorEl");
const errorMsg       = document.getElementById("errorMsg");
const resultsSection = document.getElementById("resultsSection");
const resultsGrid    = document.getElementById("resultsGrid");
const emptyEl        = document.getElementById("emptyEl");
const exportBar      = document.getElementById("exportBar");
const exportBtn      = document.getElementById("exportBtn");
const exportCount    = document.getElementById("exportCount");
const resultCount    = document.getElementById("resultCount");

// ── State ─────────────────────────────────────────────────────
let currentVideos = [];

// ── Filter helpers ────────────────────────────────────────────
function getFilterValue(groupId) {
  const active = document.querySelector(`#${groupId} .toggle-btn.active`);
  return active ? active.dataset.value : null;
}

function setupToggleGroup(groupId) {
  const group = document.getElementById(groupId);
  group.querySelectorAll(".toggle-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      group.querySelectorAll(".toggle-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
    });
  });
}

setupToggleGroup("lengthFilter");
setupToggleGroup("periodFilter");
setupToggleGroup("engagementFilter");

// ── UI helpers ────────────────────────────────────────────────
function showLoading() {
  loadingEl.style.display = "flex";
  resultsSection.style.display = "none";
  emptyEl.style.display = "none";
  errorEl.style.display = "none";
  exportBar.style.display = "none";
}

function hideLoading() {
  loadingEl.style.display = "none";
}

function showError(msg) {
  errorEl.style.display = "flex";
  errorMsg.textContent = msg;
  hideLoading();
}

function escapeHtml(str) {
  if (!str) return "";
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

// ── Engagement badge ──────────────────────────────────────────
function engagementBadge(level) {
  const labels = {
    1: { text: "エンゲージ 段階1", cls: "eng-1" },
    2: { text: "エンゲージ 段階2", cls: "eng-2" },
    3: { text: "エンゲージ 段階3", cls: "eng-3" },
    4: { text: "エンゲージ 段階4", cls: "eng-4" },
    5: { text: "エンゲージ 段階5", cls: "eng-5" },
  };
  if (level === null || level === undefined || level === 0) {
    return `<span class="engagement-badge eng-null">エンゲージ 不明</span>`;
  }
  const { text, cls } = labels[level] || { text: `段階${level}`, cls: "eng-null" };
  return `<span class="engagement-badge ${cls}">${text}</span>`;
}

// ── Length badge ──────────────────────────────────────────────
function lengthBadge(type) {
  const map = { short: "ショート", long: "ロング", middle: "ミドル" };
  const text = map[type] || type;
  return `<span class="length-badge ${type}">${text}</span>`;
}

// ── Card builder ──────────────────────────────────────────────
function buildCard(video, index) {
  const descId = `desc-${index}`;
  const hasDesc = video.description && video.description.trim().length > 0;
  const shortDesc = video.description ? video.description.slice(0, 150) : "";
  const needsToggle = video.description && video.description.length > 150;

  const tagsHtml = video.tags && video.tags.length > 0
    ? video.tags.slice(0, 5).map(t => `<span class="tag-chip">${escapeHtml(t)}</span>`).join("")
    : "";

  const subscriberText = video.subscriber_count
    ? `${Number(video.subscriber_count).toLocaleString()}人登録`
    : "登録者数非公開";

  return `
    <a class="video-card" href="${escapeHtml(video.url)}" target="_blank" rel="noopener">
      <div class="card-thumbnail">
        <img src="${escapeHtml(video.thumbnail)}" alt="${escapeHtml(video.title)}" loading="lazy" />
        <span class="duration-badge">${escapeHtml(video.duration_display)}</span>
        ${lengthBadge(video.length_type)}
      </div>
      <div class="card-body">
        <div class="card-title">${escapeHtml(video.title)}</div>
        <div class="card-channel">${escapeHtml(video.channel_name)}</div>
        <div class="card-stats">
          <span class="stat-item views">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
            ${escapeHtml(video.view_count_display)}
          </span>
          <span class="stat-item">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 9V5a3 3 0 00-3-3l-4 9v11h11.28a2 2 0 002-1.7l1.38-9a2 2 0 00-2-2.3H14z"/><path d="M7 22H4a2 2 0 01-2-2v-7a2 2 0 012-2h3"/></svg>
            ${escapeHtml(video.like_count_display)}
          </span>
        </div>
        <div>
          ${engagementBadge(video.engagement_level)}
        </div>
        ${tagsHtml ? `<div class="card-tags">${tagsHtml}</div>` : ""}
        ${hasDesc ? `
          <div class="card-desc">
            <div class="desc-text" id="${descId}">${escapeHtml(shortDesc)}${needsToggle ? "..." : ""}</div>
            ${needsToggle ? `<button class="desc-toggle" onclick="toggleDesc(event, '${descId}', ${JSON.stringify(escapeHtml(video.description))})">もっと見る</button>` : ""}
          </div>
        ` : ""}
      </div>
      <div class="card-footer">
        <span>${escapeHtml(video.published_display)}</span>
        <span>${subscriberText}</span>
      </div>
    </a>
  `;
}

// ── Description toggle ────────────────────────────────────────
function toggleDesc(event, descId, fullText) {
  event.preventDefault();
  event.stopPropagation();
  const descEl = document.getElementById(descId);
  const btn = event.target;
  if (descEl.classList.contains("expanded")) {
    descEl.classList.remove("expanded");
    descEl.textContent = fullText.slice(0, 150) + "...";
    btn.textContent = "もっと見る";
  } else {
    descEl.classList.add("expanded");
    descEl.textContent = fullText;
    btn.textContent = "閉じる";
  }
}
window.toggleDesc = toggleDesc;

// ── Render results ────────────────────────────────────────────
function renderResults(videos) {
  hideLoading();

  if (!videos || videos.length === 0) {
    emptyEl.style.display = "block";
    resultsSection.style.display = "none";
    exportBar.style.display = "none";
    resultCount.textContent = "";
    return;
  }

  resultsGrid.innerHTML = videos.map((v, i) => buildCard(v, i)).join("");
  resultsSection.style.display = "block";
  emptyEl.style.display = "none";

  resultCount.textContent = `${videos.length}件表示中`;
  exportCount.textContent = `${videos.length}件の結果`;
  exportBar.style.display = "block";
  filterSection.style.display = "block";

  currentVideos = videos;
}

// ── Search ────────────────────────────────────────────────────
async function doSearch() {
  const query = searchInput.value.trim();
  if (!query) {
    showError("検索ワードを入力してください");
    return;
  }

  showLoading();
  searchBtn.disabled = true;
  applyFilterBtn.disabled = true;

  try {
    const body = {
      query,
      length_filter: getFilterValue("lengthFilter") || "all",
      period_filter: getFilterValue("periodFilter") || "all",
      engagement_filter: getFilterValue("engagementFilter") || "0",
    };

    const res = await fetch("/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });

    const data = await res.json();

    if (!res.ok) {
      showError(data.error || `エラーが発生しました (${res.status})`);
      return;
    }

    if (data.error) {
      showError(data.error);
      return;
    }

    if (data.message && (!data.videos || data.videos.length === 0)) {
      hideLoading();
      emptyEl.style.display = "block";
      emptyEl.querySelector("p").textContent = data.message;
      filterSection.style.display = "block";
      return;
    }

    filterSection.style.display = "block";
    renderResults(data.videos || []);

  } catch (err) {
    showError("通信エラーが発生しました。ネットワークを確認してください。");
  } finally {
    searchBtn.disabled = false;
    applyFilterBtn.disabled = false;
  }
}

// ── Filter apply ──────────────────────────────────────────────
applyFilterBtn.addEventListener("click", () => {
  doSearch();
});

// ── Search triggers ───────────────────────────────────────────
searchBtn.addEventListener("click", doSearch);

searchInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") doSearch();
});

// ── Excel export ──────────────────────────────────────────────
exportBtn.addEventListener("click", async () => {
  if (!currentVideos.length) return;

  exportBtn.disabled = true;
  exportBtn.textContent = "準備中...";

  try {
    const res = await fetch("/export", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ videos: currentVideos }),
    });

    if (!res.ok) {
      const data = await res.json();
      alert(data.error || "Excel出力に失敗しました");
      return;
    }

    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");

    // ファイル名をヘッダーから取得（または生成）
    const disposition = res.headers.get("Content-Disposition");
    let filename = "youtube_results.xlsx";
    if (disposition) {
      const match = disposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
      if (match) filename = match[1].replace(/['"]/g, "");
    }

    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);

  } catch (err) {
    alert("Excel出力中にエラーが発生しました");
  } finally {
    exportBtn.disabled = false;
    exportBtn.innerHTML = `
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
        <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/>
        <polyline points="7 10 12 15 17 10"/>
        <line x1="12" y1="15" x2="12" y2="3"/>
      </svg>
      Excel でダウンロード (.xlsx)
    `;
  }
});
