/* AquaDiff-Bench v1.1 — Minimalist Collapsible Workspace + Persistent Preferences + Claude-Style SLM Chat */

const PREFS_KEY = "aquadiff_ui_prefs_v2";
const SESSIONS_KEY = "aquadiff_slm_sessions_v2";

const I18N = {
  en: {
    tabDet: "Deterministic",
    tabSlm: "Chat",
    tabBatch: "Batch / FO-57",
    histTitle: "Conversations",
    btnNew: "New",
    btnNewChat: "+ New",
    chatTagline: "Let's get started with aqueous property data.",
    btnExamples: "Examples",
    examplesTitle: "Try an example",
    lblTemp: "Temperature",
    lblConc: "Concentration",
    btnEvaluate: "Evaluate",
    btnCopyJson: "Audit JSON",
    modePhase: "Phase",
    modeIso: "D(c)",
    modeTemp: "D(T)",
    legExp: "Curated DB",
    legDom: "Domain",
    legOod: "OOD",
    legQuery: "Active",
    modeHostDirect: "Host-Direct",
    modeLlmTranscribe: "LLM + Audit",
    btnEndpoint: "Endpoint",
    btnLoadFo: "FO-57 Benchmark",
    btnLoadMixed: "Demo (10 Cases)",
    btnUploadCsv: "Upload CSV",
    colSystem: "System",
    colRoute: "Route",
    colSource: "Provenance",
    settingsTitle: "SLM / LLM Endpoint",
    settingsShort: "Settings",
    setTabGeneral: "General",
    setTabModel: "Model Endpoint",
    setTabSpecs: "Domain Specs",
    lblTheme: "Appearance",
    lblThemeSub: "Pure white, pure black, or follow system",
    optLight: "Pure White",
    optDark: "Pure Black",
    optSystem: "Follow System",
    lblLanguage: "Language",
    lblLanguageSub: "Interface display language",
    lblOfflineMode: "Execution Engine",
    lblOfflineSub: "Deterministic query & batch routing run 100% offline on local CPU.",
    lblOutputMode: "Output Mode (Repaired R2)",
    btnConfigureModel: "Configure Model Endpoint…",
    lblProvider: "Provider",
    lblApiKey: "API Key",
    lblRememberKey: "Remember API key on this device (saved locally)",
    lblModel: "Model",
    btnFetchModels: "Fetch Models",
    lblAdvanced: "Advanced: Base URL & Extra Body",
    btnClose: "Close",
    btnSaveProbe: "Save & Connect",
    specsTitle: "Database & Domain Specs",
    specsShort: "Domain Specs",
  },
  zh: {
    tabDet: "确定性查询",
    tabSlm: "对话",
    tabBatch: "批量 / FO-57",
    histTitle: "历史对话",
    btnNew: "新建",
    btnNewChat: "+ 新对话",
    chatTagline: "让我们开始处理水溶液的物性数据吧",
    btnExamples: "示例",
    examplesTitle: "试试这些示例",
    lblTemp: "温度",
    lblConc: "浓度",
    btnEvaluate: "查询",
    btnCopyJson: "审计 JSON",
    modePhase: "相空间",
    modeIso: "D(c)",
    modeTemp: "D(T)",
    legExp: "文献实测",
    legDom: "适用域",
    legOod: "域外",
    legQuery: "当前点",
    modeHostDirect: "宿主直出",
    modeLlmTranscribe: "LLM + 校验",
    btnEndpoint: "模型端点",
    btnLoadFo: "FO-57 基准集",
    btnLoadMixed: "综合示例 (10条)",
    btnUploadCsv: "上传 CSV",
    colSystem: "体系",
    colRoute: "路由",
    colSource: "溯源",
    settingsTitle: "SLM / LLM 模型端点",
    settingsShort: "设置",
    setTabGeneral: "常规设置",
    setTabModel: "模型端点",
    setTabSpecs: "数据与适用域",
    lblTheme: "外观主题",
    lblThemeSub: "纯白、纯黑或跟随系统设置",
    optLight: "纯白",
    optDark: "纯黑",
    optSystem: "跟随系统",
    lblLanguage: "界面语言",
    lblLanguageSub: "选择软件界面的显示语言",
    lblOfflineMode: "本地计算引擎",
    lblOfflineSub: "确定性查询与批量路由完全在本地 CPU 离线运行。",
    lblOutputMode: "输出模式（修订版 R2）",
    btnConfigureModel: "配置模型端点…",
    lblProvider: "模型平台",
    lblApiKey: "API Key",
    lblRememberKey: "在本机记住 API Key（仅存本地配置）",
    lblModel: "模型选择",
    btnFetchModels: "获取模型",
    lblAdvanced: "高级设置：自定义接口地址与参数",
    btnClose: "关闭",
    btnSaveProbe: "保存并连接",
    specsTitle: "数据库与适用域规格",
    specsShort: "域盒与数据规格",
  },
};

const DET_PRESETS = [
  { kind: "db", en: "DB Hit", zh: "实测命中", sys: "NaCl-H2O", T: 298.15, Tu: "K", c: 1.0, cu: "mol/L" },
  { kind: "ml", en: "ML Predict", zh: "模型预测", sys: "NaCl-H2O", T: 50, Tu: "C", c: 1.5, cu: "mol/L" },
  { kind: "warn", en: "Sat Clamp", zh: "饱和夹取", sys: "KCl-H2O", T: 298.15, Tu: "K", c: 6.0, cu: "mol/L" },
  { kind: "db", en: "Metastable", zh: "亚稳实测", sys: "KCl-H2O", T: 293.0, Tu: "K", c: 4.45, cu: "mol/L" },
  { kind: "ref", en: "OOD Refusal", zh: "域外拒绝", sys: "LiCl-H2O", T: 250, Tu: "K", c: 2.0, cu: "mol/L" },
  { kind: "ref", en: "wt% Refusal", zh: "单位拒绝", sys: "NaCl-H2O", T: 298.15, Tu: "K", c: 10, cu: "wt_percent" },
];

const REPLAY_CASES = [
  { key: "db_hit", kind: "db", en: "NaCl 25 °C, 1.0 M (DB Hit)", zh: "NaCl 25 °C, 1.0 M（实测命中）", prompt: "What is the mutual diffusion coefficient of aqueous NaCl at 25 °C and 1.0 mol/L?" },
  { key: "sat_clamp_ml", kind: "ml", en: "KCl 298 K, 6.0 M (Sat Clamp)", zh: "KCl 298 K, 6.0 M（饱和夹取）", prompt: "Predict the mutual diffusion coefficient of KCl-H2O at T = 298.15 K and c = 6.0 mol/L." },
  { key: "metastable_db", kind: "warn", en: "KCl 293 K, 4.45 M (Metastable)", zh: "KCl 293 K, 4.45 M（亚稳实测）", prompt: "What is the diffusion coefficient of KCl-H2O at 293.0 K and 4.45 mol/L?" },
  { key: "ood_refusal", kind: "ref", en: "LiCl 250 K, 2.0 M (OOD Refusal)", zh: "LiCl 250 K, 2.0 M（域外拒绝）", prompt: "Predict the mutual diffusion coefficient of LiCl-H2O at T = 250 K and c = 2.0 mol/L." },
  { key: "unit_refusal", kind: "ref", en: "10 wt% NaCl (Unit Refusal)", zh: "10 wt% NaCl（单位拒绝）", prompt: "What is the diffusion coefficient of 10 wt% NaCl aqueous solution at 298.15 K?" },
  { discuss: true, kind: "db", en: "Explain saturation clamping & domain rules", zh: "解释一下饱和夹取与适用域规则" },
];

function loadPrefs() {
  const defaults = {
    sidebarOpen: false,
    chartOpen: window.innerWidth >= 1360,
    detailsOpen: false,
    activeTab: "slm",
    theme: "light",
    lang: "en",
  };
  try {
    return { ...defaults, ...(JSON.parse(localStorage.getItem(PREFS_KEY)) || {}) };
  } catch {
    return defaults;
  }
}

const DARK_MQ = window.matchMedia("(prefers-color-scheme: dark)");

function getEffectiveTheme() {
  if (STATE.prefs.theme === "system") return DARK_MQ.matches ? "dark" : "light";
  return STATE.prefs.theme === "dark" ? "dark" : "light";
}

function getChartPalette() {
  const dark = getEffectiveTheme() === "dark";
  return dark
    ? {
        plotBg: "#000000",
        grid: "#1d1d1d",
        frame: "#3a3a3a",
        tick: "#9e9e9e",
        axis: "#f0f0f0",
        db: "#4fb3a5",
        dbFill: "rgba(79,179,165,0.55)",
        ml: "#6fa3e0",
        warn: "#e0a043",
        warnBg: "rgba(224,160,67,0.10)",
        ref: "#e86b74",
        oodBg: "rgba(232,107,116,0.08)",
        oodHatch: "rgba(232,107,116,0.18)",
        ringStroke: "#000000",
      }
    : {
        plotBg: "#ffffff",
        grid: "#efefef",
        frame: "#cccccc",
        tick: "#525252",
        axis: "#111111",
        db: "#27675f",
        dbFill: "rgba(39,103,95,0.48)",
        ml: "#2d5488",
        warn: "#9a5b13",
        warnBg: "rgba(154,91,19,0.06)",
        ref: "#a6343c",
        oodBg: "rgba(166,52,60,0.03)",
        oodHatch: "rgba(166,52,60,0.12)",
        ringStroke: "#ffffff",
      };
}

function applyTheme(redrawCharts = true) {
  const eff = getEffectiveTheme();
  document.documentElement.dataset.theme = eff;
  if ($("themeSelect")) $("themeSelect").value = STATE.prefs.theme || "light";
  if (redrawCharts && STATE.meta) {
    if (STATE.lastDetResult) refreshDetChart(STATE.lastDetResult);
    if (STATE.lastSlmResult) syncSlmChartFromTurn(STATE.lastSlmResult);
    else renderPhaseChart("slmPhaseChart", "NaCl-H2O", null, false);
  }
}

DARK_MQ.addEventListener("change", () => {
  if (STATE.prefs.theme === "system") applyTheme(true);
});

function formatShortVersion(v) {
  if (!v) return "v1.1";
  const parts = String(v).replace(/^v/i, "").split(".");
  if (parts.length >= 3 && parts[2] === "0") return `v${parts[0]}.${parts[1]}`;
  return `v${parts.join(".")}`;
}

function savePrefs() {
  try {
    localStorage.setItem(PREFS_KEY, JSON.stringify(STATE.prefs));
  } catch {}
}

function loadSessions() {
  try {
    return JSON.parse(localStorage.getItem(SESSIONS_KEY)) || [];
  } catch {
    return [];
  }
}

function saveSessions() {
  try {
    localStorage.setItem(SESSIONS_KEY, JSON.stringify(STATE.sessions.slice(0, 50)));
  } catch {}
}

const STATE = {
  prefs: loadPrefs(),
  sessions: loadSessions(),
  curSessionId: null,
  meta: null,
  sysMap: {},
  activeSystem: "NaCl-H2O",
  tUnit: "K",
  cUnit: "mol/L",
  payloadMode: "host_direct",
  chartMode: "phase",
  lastSweepData: null,
  lastDetResult: null,
  lastSlmResult: null,
  lastBatchData: null,
  batchFilter: "all",
  sliderTimer: null,
};

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (m) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[m]));
const fmtSysHtml = (sys) => String(sys || "").replace("CaCl2", "CaCl<sub>2</sub>").replace("-H2O", "–H<sub>2</sub>O");

/* ==================== PANEL TOGGLES & PERSISTENT PREFS ==================== */
function applyLayoutPrefs() {
  const { sidebarOpen, chartOpen, detailsOpen, activeTab } = STATE.prefs;
  const shell = $("appShell");
  shell.classList.toggle("sidebar-collapsed", !sidebarOpen);
  shell.classList.toggle("details-open", !!detailsOpen);

  $("detLayout").classList.toggle("chart-open", !!chartOpen);
  $("slmLayout").classList.toggle("chart-open", !!chartOpen);

  $("toggleChartBtn").classList.toggle("active", !!chartOpen);
  $("toggleDetailsBtn").classList.toggle("active", !!detailsOpen);

  document.querySelectorAll(".nav-item[data-tab]").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === activeTab);
  });
  document.querySelectorAll(".tab-panel").forEach((p) => {
    p.classList.toggle("active", p.id === `tab-${activeTab}`);
  });
  if (activeTab === "batch" && !STATE.lastBatchData) runBatchPayload({ preset: "fo_57" });
}

function setTab(tab) {
  STATE.prefs.activeTab = tab;
  savePrefs();
  applyLayoutPrefs();
}

function toggleSidebar() {
  STATE.prefs.sidebarOpen = !STATE.prefs.sidebarOpen;
  savePrefs();
  applyLayoutPrefs();
}
$("toggleSidebarBtn").addEventListener("click", toggleSidebar);
$("brandToggleBtn").addEventListener("click", toggleSidebar);

$("toggleChartBtn").addEventListener("click", () => {
  STATE.prefs.chartOpen = !STATE.prefs.chartOpen;
  savePrefs();
  applyLayoutPrefs();
});
$("toggleDetailsBtn").addEventListener("click", () => {
  STATE.prefs.detailsOpen = !STATE.prefs.detailsOpen;
  savePrefs();
  applyLayoutPrefs();
});

document.querySelectorAll(".nav-item[data-tab]").forEach((b) => {
  b.addEventListener("click", () => setTab(b.dataset.tab));
});

// Quick Popover Menu
$("quickMenuBtn").addEventListener("click", (e) => {
  e.stopPropagation();
  $("quickPopover").hidden = !$("quickPopover").hidden;
});
document.addEventListener("click", () => { $("quickPopover").hidden = true; });
$("popGeneral").addEventListener("click", () => openSettingsModal("general"));
$("popSettings").addEventListener("click", () => openSettingsModal("model"));
$("popSpecs").addEventListener("click", () => openSettingsModal("specs"));

function applyI18n() {
  const lang = STATE.prefs.lang;
  const dict = I18N[lang] || I18N.en;
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const k = el.getAttribute("data-i18n");
    if (dict[k] != null) el.innerHTML = dict[k];
  });
  if ($("langSelect")) $("langSelect").value = lang;
  $("slmInput").placeholder = lang === "zh"
    ? "询问 NaCl、KCl、LiCl、CaCl₂ 的互扩散系数…"
    : "Ask about NaCl, KCl, LiCl, or CaCl₂ diffusion…";
  renderPresets();
  renderReplayChips();
  setGreeting(false);
  renderSysMetrics(STATE.activeSystem);
  if (STATE.lastDetResult) {
    renderDetResult(STATE.lastDetResult);
    refreshDetChart(STATE.lastDetResult);
  }
}

$("langSelect").addEventListener("change", () => {
  STATE.prefs.lang = $("langSelect").value;
  savePrefs();
  applyI18n();
});
$("themeSelect").addEventListener("change", () => {
  STATE.prefs.theme = $("themeSelect").value;
  savePrefs();
  applyTheme(true);
});
document.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => { $(b.dataset.close).hidden = true; }));
document.querySelectorAll(".modal-backdrop").forEach((bg) => bg.addEventListener("click", (e) => { if (e.target === bg) bg.hidden = true; }));

/* ==================== TAB 1: DETERMINISTIC CONTROLS ==================== */
function syncSliderBounds() {
  const sys = STATE.sysMap[STATE.activeSystem];
  const tS = $("detTSlider"), cS = $("detCSlider");
  if (!sys) return;
  if (STATE.tUnit === "K") { tS.min = 245; tS.max = 375; tS.step = 0.5; }
  else if (STATE.tUnit === "C") { tS.min = -25; tS.max = 100; tS.step = 0.5; }
  else { tS.min = -10; tS.max = 212; tS.step = 1; }
  const cTop = Math.ceil(Math.max(sys.domain_c[1] * 1.35, 6.5));
  if (STATE.cUnit === "mol/L") { cS.min = 0.001; cS.max = cTop; cS.step = 0.05; }
  else if (STATE.cUnit === "mmol/L") { cS.min = 1; cS.max = cTop * 1000; cS.step = 25; }
  else if (STATE.cUnit === "g/L") { cS.min = 1; cS.max = Math.round(cTop * sys.molar_mass_g_mol); cS.step = 5; }
  else { cS.min = 1; cS.max = 40; cS.step = 0.5; }
  tS.value = $("detT").value;
  cS.value = $("detC").value;
}

function setTUnit(unit) {
  const cur = parseFloat($("detT").value);
  let T_K = cur;
  if (STATE.tUnit === "C") T_K = cur + 273.15;
  else if (STATE.tUnit === "F") T_K = (cur - 32) * 5 / 9 + 273.15;
  STATE.tUnit = unit;
  document.querySelectorAll("#tUnitSeg .seg-btn").forEach((b) => b.classList.toggle("active", b.dataset.val === unit));
  if (Number.isFinite(T_K)) {
    const out = unit === "K" ? T_K : (unit === "C" ? T_K - 273.15 : (T_K - 273.15) * 9 / 5 + 32);
    $("detT").value = +out.toFixed(2);
  }
  syncSliderBounds();
  runDeterministicQuery();
}

function setCUnit(unit) {
  const sys = STATE.sysMap[STATE.activeSystem];
  const mw = sys ? sys.molar_mass_g_mol : 58.44;
  const cur = parseFloat($("detC").value);
  let cM = null;
  if (STATE.cUnit === "mol/L") cM = cur;
  else if (STATE.cUnit === "mmol/L") cM = cur / 1000;
  else if (STATE.cUnit === "g/L") cM = cur / mw;
  STATE.cUnit = unit;
  document.querySelectorAll("#cUnitSeg .seg-btn").forEach((b) => b.classList.toggle("active", b.dataset.val === unit));
  if (cM != null && Number.isFinite(cM)) {
    if (unit === "mol/L") $("detC").value = +cM.toFixed(4);
    else if (unit === "mmol/L") $("detC").value = +(cM * 1000).toFixed(1);
    else if (unit === "g/L") $("detC").value = +(cM * mw).toFixed(2);
    else if (unit === "wt_percent") $("detC").value = 10;
  }
  syncSliderBounds();
  runDeterministicQuery();
}

document.querySelectorAll("#tUnitSeg .seg-btn").forEach((b) => b.addEventListener("click", () => setTUnit(b.dataset.val)));
document.querySelectorAll("#cUnitSeg .seg-btn").forEach((b) => b.addEventListener("click", () => setCUnit(b.dataset.val)));
function scheduleLiveQuery() { clearTimeout(STATE.sliderTimer); STATE.sliderTimer = setTimeout(runDeterministicQuery, 45); }
$("detTSlider").addEventListener("input", () => { $("detT").value = $("detTSlider").value; scheduleLiveQuery(); });
$("detCSlider").addEventListener("input", () => { $("detC").value = $("detCSlider").value; scheduleLiveQuery(); });
$("detT").addEventListener("change", () => { $("detTSlider").value = $("detT").value; runDeterministicQuery(); });
$("detC").addEventListener("change", () => { $("detCSlider").value = $("detC").value; runDeterministicQuery(); });

function selectSystem(sysId, autoRun = true) {
  STATE.activeSystem = sysId;
  document.querySelectorAll("#sysPills .sys-pill").forEach((b) => b.classList.toggle("active", b.dataset.sys === sysId));
  renderSysMetrics(sysId);
  syncSliderBounds();
  if (autoRun) runDeterministicQuery();
}
document.querySelectorAll("#sysPills .sys-pill").forEach((b) => b.addEventListener("click", () => selectSystem(b.dataset.sys)));

function jumpToSI(T_K, c_M) {
  STATE.tUnit = "K"; STATE.cUnit = "mol/L";
  document.querySelectorAll("#tUnitSeg .seg-btn").forEach((b) => b.classList.toggle("active", b.dataset.val === "K"));
  document.querySelectorAll("#cUnitSeg .seg-btn").forEach((b) => b.classList.toggle("active", b.dataset.val === "mol/L"));
  $("detT").value = T_K; $("detC").value = c_M;
  syncSliderBounds();
  runDeterministicQuery();
}

function renderPresets() {
  const box = $("detPresets");
  if (!box) return;
  box.innerHTML = DET_PRESETS.map((p, i) => `
    <button class="chip" data-pidx="${i}">
      <span class="chip-dot ${p.kind}"></span>
      <span>${esc(STATE.prefs.lang === "zh" ? p.zh : p.en)}</span>
    </button>
  `).join("");
  box.querySelectorAll(".chip").forEach((b) => {
    b.addEventListener("click", () => {
      box.hidden = true;
      const p = DET_PRESETS[+b.dataset.pidx];
      selectSystem(p.sys, false);
      STATE.tUnit = p.Tu; STATE.cUnit = p.cu;
      document.querySelectorAll("#tUnitSeg .seg-btn").forEach((x) => x.classList.toggle("active", x.dataset.val === p.Tu));
      document.querySelectorAll("#cUnitSeg .seg-btn").forEach((x) => x.classList.toggle("active", x.dataset.val === p.cu));
      $("detT").value = p.T; $("detC").value = p.c;
      syncSliderBounds();
      runDeterministicQuery();
    });
  });
}

(function initDetExamplesMenu() {
  const btn = $("detExamplesBtn"), pop = $("detPresets");
  if (!btn || !pop) return;
  btn.addEventListener("click", (e) => {
    e.stopPropagation();
    pop.hidden = !pop.hidden;
  });
  document.addEventListener("click", (e) => {
    if (!pop.contains(e.target) && e.target !== btn && !btn.contains(e.target)) pop.hidden = true;
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") pop.hidden = true;
  });
})();

function renderBreadcrumb(res) {
  const route = (res.route_result || {}).route || "unknown";
  const steps = [];
  if (!res.ok) {
    steps.push({ t: "Validate ✗", c: "ref" });
  } else {
    steps.push({ t: "Validate ✓", c: "ok" });
    if (route === "db_hit") {
      steps.push({ t: "DuckDB Hit ✓", c: "ok" });
      if (res.route_result.supersaturation_advisory) steps.push({ t: "Metastable", c: "warn" });
    } else {
      steps.push({ t: "DB Miss", c: "" });
      const sat = res.route_result.saturation || {};
      if (res.route_result.saturation_clamp) steps.push({ t: `Clamp → ${res.route_result.saturation_clamp.c_sat_mol_L.toFixed(2)} M`, c: "warn" });
      else if (sat.checked) steps.push({ t: "Sat ✓", c: "ok" });
      if (route === "ml") steps.push({ t: "Domain ✓", c: "ok" }, { t: "ML ✓", c: "ml" });
      else if (route === "db_hit_after_clamp") steps.push({ t: "DB Hit ✓", c: "ok" });
      else steps.push({ t: "OOD ✗", c: "ref" });
    }
  }
  return `<div class="route-flow">${steps.map((s) => `<span class="rstep ${s.c}">${esc(s.t)}</span>`).join('<span class="rarrow">→</span>')}<span class="rlat">${res.latency_ms} ms</span></div>`;
}

function renderDetResult(res) {
  const panel = $("detResultPanel");
  const f = res.final, m = res.meta || {}, r = res.route_result || {}, sat = r.saturation || {};
  const zh = STATE.prefs.lang === "zh";

  let cls = "refusal", badge = zh ? "拒绝" : "Refusal", sub = r.route || "";
  if (f.answer_type === "value") {
    if (m.kind === "db_hit") {
      cls = "db";
      badge = zh ? "实测值 · DuckDB" : "DB Record";
      sub = zh
        ? `${m.n_records} 条文献实测${m.n_records > 1 ? " · 中位数" : ""}`
        : `${m.n_records} literature record${m.n_records > 1 ? "s · median" : ""}`;
    } else {
      cls = "ml";
      badge = zh ? "冻结模型 · ML" : "Frozen ML";
      sub = `${m.model_display} · ${m.registry_fp}`;
    }
  } else if (f.answer_type === "clarify") { cls = "clarify"; badge = zh ? "澄清" : "Clarify"; }

  const pillsArr = [];
  if (f.answer_type === "value") {
    if (m.kind === "db_hit" && m.n_records > 1) {
      pillsArr.push(`<span class="mpill">${zh ? "文献实测范围" : "Literature range"} ${Number(m.value_min).toFixed(3)}–${Number(m.value_max).toFixed(3)}</span>`);
    }
    if (m.kind === "ml") pillsArr.push(`<span class="mpill">CV MdAPE ${m.cv_mdape_percent}%</span>`, `<span class="mpill">Ext Acc@10% 97.9%</span>`);
    if (r.saturation_clamp) pillsArr.push(`<span class="mpill warn">Clamped: ${r.saturation_clamp.input_c} → ${r.saturation_clamp.c_sat_mol_L.toFixed(3)} M</span>`);
    if (r.supersaturation_advisory) pillsArr.push(`<span class="mpill warn">${zh ? "亚稳实测（未夹取）" : "Metastable (unclamped)"}</span>`);
  } else if (m.out_fields && m.out_fields.length) {
    pillsArr.push(
      `<span class="mpill warn">OOD: ${esc(m.out_fields.join(", "))}</span>`,
      `<span class="mpill">T [${m.domain_T[0]}, ${m.domain_T[1]}] K</span>`,
      `<span class="mpill">c [${m.domain_c[0]}, ${m.domain_c[1]}] M</span>`
    );
  }

  let satMeter = "";
  if (sat.checked && sat.ratio_to_saturation != null) {
    const pct = Math.min(100, Math.round(sat.ratio_to_saturation * 100));
    satMeter = `<div class="sat-meter">
      <div class="sat-meter-head"><span>c / c<sub>sat</sub>(T)</span><span>${(sat.ratio_to_saturation * 100).toFixed(1)}% (c<sub>sat</sub> = ${sat.c_sat_mol_L.toFixed(3)} M)</span></div>
      <div class="sat-track"><div class="sat-fill ${sat.exceeded ? "over" : ""}" style="width:${pct}%"></div></div>
    </div>`;
  }

  let provHtml = "";
  if (f.answer_type === "value") {
    if (m.kind === "db_hit") {
      provHtml = `<div class="prov-block">
        <div class="lin-tags">${(m.lineage_ids || []).map((l) => `<span class="lin-tag">${esc(l)}</span>`).join("")}</div>
        <ol class="ref-list">${(m.references || []).map((x) => `<li>${esc(x)}</li>`).join("")}</ol>
      </div>`;
    } else {
      provHtml = `<div class="prov-block"><div class="lin-tags">
        <span class="lin-tag">${esc(f.source_type)}</span>
        <span class="lin-tag">${esc(f.source_reference)}</span>
        <span class="lin-tag">T=${m.temperature_K} K · c_eff=${m.effective_concentration_mol_L} M</span>
      </div></div>`;
    }
  }

  panel.innerHTML = `
    <div class="hero-card ${cls}">
      <div class="hero-top"><span class="badge ${cls}">${badge}</span><span class="hero-sub">${esc(sub)}</span></div>
      ${f.answer_type === "value"
        ? `<div class="hero-val">${esc(f.diffusion_1e9_m2_s)}<span class="unit">× 10<sup>−9</sup> m<sup>2</sup> s<sup>−1</sup></span></div>`
        : `<div class="hero-reason">${esc(f.notes)}</div>`}
      ${pillsArr.length ? `<div class="pill-metrics">${pillsArr.join("")}</div>` : ""}
    </div>
    <div class="collapsible-details">
      <div>
        ${renderBreadcrumb(res)}
        ${satMeter}
        ${provHtml}
      </div>
    </div>
  `;
}

async function runDeterministicQuery() {
  const payload = {
    system: STATE.activeSystem,
    temperature: parseFloat($("detT").value),
    temperature_unit: STATE.tUnit,
    concentration: parseFloat($("detC").value),
    concentration_unit: STATE.cUnit,
  };
  try {
    const resp = await fetch("/api/query", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
    });
    const res = await safeReadJson(resp);
    if (!resp.ok || !res.final) {
      $("detResultPanel").innerHTML = `<div class="hero-card refusal">${esc(res.error || `HTTP ${resp.status}`)}</div>`;
      return;
    }
    STATE.lastDetResult = res;
    renderDetResult(res);
    await refreshDetChart(res);
  } catch (err) {
    $("detResultPanel").innerHTML = `<div class="hero-card refusal">${esc(err)}</div>`;
  }
}

$("runDetBtn").addEventListener("click", runDeterministicQuery);
$("copyDetJsonBtn").addEventListener("click", () => {
  if (!STATE.lastDetResult) return;
  navigator.clipboard.writeText(JSON.stringify(STATE.lastDetResult, null, 2));
  $("copyDetJsonBtn").textContent = "✓ Copied";
  setTimeout(() => applyI18n(), 1000);
});

/* ==================== PHASE SPACE & 1D SWEEP CHARTS ==================== */
function renderPhaseChart(containerId, systemId, marker = null, interactive = false) {
  const host = $(containerId);
  const sys = STATE.sysMap[systemId];
  if (!host || !sys) return;

  const W = 640, H = 360, M = { l: 54, r: 20, t: 18, b: 42 };
  const pw = W - M.l - M.r, ph = H - M.t - M.b;
  const domT = sys.domain_T, domC = sys.domain_c, satPts = sys.sat_points || [], dataPts = sys.points || [];

  let tMin = Math.min(266, domT[0] - 10), tMax = Math.max(376, domT[1] + 14);
  let cMax = Math.max(domC[1] * 1.25, ...satPts.map((p) => p[1] * 1.15), 1.0);
  if (marker && Number.isFinite(marker.T) && Number.isFinite(marker.c)) {
    if (marker.T < tMin + 4) tMin = Math.floor((marker.T - 8) / 5) * 5;
    if (marker.T > tMax - 4) tMax = Math.ceil((marker.T + 8) / 5) * 5;
    if (marker.c > cMax * 0.94) cMax = marker.c * 1.12;
  }

  const x = (T) => M.l + ((T - tMin) / (tMax - tMin)) * pw;
  const y = (c) => M.t + ph - (c / cMax) * ph;
  const invX = (px) => tMin + ((px - M.l) / pw) * (tMax - tMin);
  const invY = (py) => ((M.t + ph - py) / ph) * cMax;

  const tTicks = [], tStep = (tMax - tMin) > 130 ? 25 : 20;
  for (let t = Math.ceil(tMin / tStep) * tStep; t <= tMax; t += tStep) tTicks.push(t);
  const cStep = cMax > 8 ? 2 : (cMax > 4 ? 1 : 0.5), cTicks = [];
  for (let c = 0; c <= cMax + 1e-6; c += cStep) cTicks.push(+c.toFixed(2));

  const P = getChartPalette();
  let svg = `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg">`;
  svg += `<defs>
    <pattern id="ood_${containerId}" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
      <line x1="0" y1="0" x2="0" y2="8" stroke="${P.oodHatch}" stroke-width="1.6"/>
    </pattern>
    <clipPath id="clip_${containerId}"><rect x="${M.l}" y="${M.t}" width="${pw}" height="${ph}"/></clipPath>
  </defs>`;
  svg += `<rect x="${M.l}" y="${M.t}" width="${pw}" height="${ph}" fill="${P.oodBg}"/>`;
  svg += `<rect x="${M.l}" y="${M.t}" width="${pw}" height="${ph}" fill="url(#ood_${containerId})"/>`;

  const bx1 = x(domT[0]), bx2 = x(domT[1]), by1 = y(domC[1]), by2 = y(domC[0]);
  svg += `<g clip-path="url(#clip_${containerId})">`;
  svg += `<rect x="${bx1.toFixed(1)}" y="${by1.toFixed(1)}" width="${Math.max(0, bx2 - bx1).toFixed(1)}" height="${Math.max(0, by2 - by1).toFixed(1)}" fill="${P.plotBg}"/>`;

  if (satPts.length >= 2) {
    const poly = [`${x(satPts[0][0]).toFixed(1)},${M.t}`, ...satPts.map((p) => `${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`), `${x(satPts[satPts.length - 1][0]).toFixed(1)},${M.t}`].join(" ");
    svg += `<polygon points="${poly}" fill="${P.warnBg}"/>`;
  }
  tTicks.forEach((t) => { svg += `<line x1="${x(t).toFixed(1)}" y1="${M.t}" x2="${x(t).toFixed(1)}" y2="${M.t + ph}" stroke="${P.grid}" stroke-width="1"/>`; });
  cTicks.forEach((c) => { svg += `<line x1="${M.l}" y1="${y(c).toFixed(1)}" x2="${M.l + pw}" y2="${y(c).toFixed(1)}" stroke="${P.grid}" stroke-width="1"/>`; });
  svg += `<rect x="${bx1.toFixed(1)}" y="${by1.toFixed(1)}" width="${Math.max(0, bx2 - bx1).toFixed(1)}" height="${Math.max(0, by2 - by1).toFixed(1)}" fill="none" stroke="${P.ml}" stroke-width="1.35" stroke-dasharray="5 4"/>`;

  if (satPts.length >= 2) {
    svg += `<polyline points="${satPts.map((p) => `${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`).join(" ")}" fill="none" stroke="${P.db}" stroke-width="2"/>`;
    satPts.forEach((p) => { svg += `<circle cx="${x(p[0]).toFixed(1)}" cy="${y(p[1]).toFixed(1)}" r="1.9" fill="${P.db}"/>`; });
  }
  dataPts.forEach((p, idx) => {
    svg += `<circle class="exp-pt" data-sys="${esc(systemId)}" data-idx="${idx}" cx="${x(p.T).toFixed(1)}" cy="${y(p.c).toFixed(1)}" r="3.1" fill="${P.dbFill}" stroke="${P.db}" stroke-width="0.7" style="cursor:pointer"/>`;
  });

  if (marker && Number.isFinite(marker.T) && Number.isFinite(marker.c)) {
    const col = marker.kind === "db_hit" ? P.db : (marker.kind === "ml" ? P.ml : P.ref);
    const mx = x(marker.T), my = y(marker.c);
    svg += `<line x1="${mx.toFixed(1)}" y1="${M.t}" x2="${mx.toFixed(1)}" y2="${M.t + ph}" stroke="${col}" stroke-opacity="0.26" stroke-width="1" stroke-dasharray="3 3"/>`;
    svg += `<line x1="${M.l}" y1="${my.toFixed(1)}" x2="${M.l + pw}" y2="${my.toFixed(1)}" stroke="${col}" stroke-opacity="0.26" stroke-width="1" stroke-dasharray="3 3"/>`;
    if (marker.clamped_c != null && Math.abs(marker.clamped_c - marker.c) > 1e-6) {
      const cyEff = y(marker.clamped_c);
      svg += `<line x1="${mx.toFixed(1)}" y1="${(my + 6).toFixed(1)}" x2="${mx.toFixed(1)}" y2="${(cyEff - 7).toFixed(1)}" stroke="${P.warn}" stroke-width="2" stroke-dasharray="4 3"/>`;
      svg += `<polygon points="${mx.toFixed(1)},${(cyEff - 3).toFixed(1)} ${(mx - 4.2).toFixed(1)},${(cyEff - 10).toFixed(1)} ${(mx + 4.2).toFixed(1)},${(cyEff - 10).toFixed(1)}" fill="${P.warn}"/>`;
      svg += `<circle cx="${mx.toFixed(1)}" cy="${my.toFixed(1)}" r="5.2" fill="${P.plotBg}" stroke="${P.warn}" stroke-width="2"/>`;
      svg += `<circle cx="${mx.toFixed(1)}" cy="${cyEff.toFixed(1)}" r="10.5" fill="${col}" fill-opacity="0.2"/>`;
      svg += `<circle cx="${mx.toFixed(1)}" cy="${cyEff.toFixed(1)}" r="5.5" fill="${col}" stroke="${P.ringStroke}" stroke-width="2"/>`;
    } else {
      svg += `<circle cx="${mx.toFixed(1)}" cy="${my.toFixed(1)}" r="11" fill="${col}" fill-opacity="0.2"/>`;
      svg += `<circle cx="${mx.toFixed(1)}" cy="${my.toFixed(1)}" r="5.6" fill="${col}" stroke="${P.ringStroke}" stroke-width="2"/>`;
    }
  }
  svg += `</g>`;
  svg += `<rect x="${M.l}" y="${M.t}" width="${pw}" height="${ph}" fill="none" stroke="${P.frame}" stroke-width="1.1"/>`;
  tTicks.forEach((t) => {
    const xx = x(t).toFixed(1);
    svg += `<line x1="${xx}" y1="${M.t + ph}" x2="${xx}" y2="${M.t + ph + 4}" stroke="${P.tick}"/>`;
    svg += `<text x="${xx}" y="${M.t + ph + 17}" text-anchor="middle" font-size="11" fill="${P.tick}" font-family="var(--font-mono)">${t}</text>`;
  });
  cTicks.forEach((c) => {
    const yy = y(c).toFixed(1);
    svg += `<line x1="${M.l - 4}" y1="${yy}" x2="${M.l}" y2="${yy}" stroke="${P.tick}"/>`;
    svg += `<text x="${M.l - 8}" y="${(+yy + 3.5).toFixed(1)}" text-anchor="end" font-size="11" fill="${P.tick}" font-family="var(--font-mono)">${c}</text>`;
  });
  svg += `<text x="${M.l + pw / 2}" y="${H - 7}" text-anchor="middle" font-size="12.5" font-weight="600" fill="${P.axis}" font-family="var(--font-serif)">Temperature T (K)</text>`;
  svg += `<text x="16" y="${M.t + ph / 2}" text-anchor="middle" font-size="12.5" font-weight="600" fill="${P.axis}" font-family="var(--font-serif)" transform="rotate(-90 16 ${M.t + ph / 2})">Concentration c (mol/L)</text>`;
  svg += `<text x="${Math.min(bx2 - 6, M.l + pw - 6).toFixed(1)}" y="${Math.max(by1 + 14, M.t + 14).toFixed(1)}" text-anchor="end" font-size="10.5" font-weight="600" fill="${P.ml}" font-family="var(--font-mono)">[${domT[0]}, ${domT[1]}] K · [${domC[0]}, ${domC[1]}] M</text></svg>`;
  host.innerHTML = svg;

  const tip = $("chartTooltip");
  host.querySelectorAll(".exp-pt").forEach((el) => {
    el.addEventListener("mouseenter", (e) => {
      const p = STATE.sysMap[el.dataset.sys].points[+el.dataset.idx];
      tip.innerHTML = `<strong>${esc(el.dataset.sys)}</strong> · D = ${p.D}<br>T=${p.T} K · c=${p.c} M · ${esc(p.lineage)}`;
      tip.hidden = false; tip.style.left = `${e.clientX + 12}px`; tip.style.top = `${e.clientY - 12}px`;
    });
    el.addEventListener("mousemove", (e) => { tip.style.left = `${e.clientX + 12}px`; tip.style.top = `${e.clientY - 12}px`; });
    el.addEventListener("mouseleave", () => { tip.hidden = true; });
    if (interactive) {
      el.addEventListener("click", (e) => {
        e.stopPropagation();
        const p = STATE.sysMap[el.dataset.sys].points[+el.dataset.idx];
        jumpToSI(p.T, p.c);
      });
    }
  });
  if (interactive) {
    const svgEl = host.querySelector("svg");
    svgEl.addEventListener("click", (e) => {
      const rect = svgEl.getBoundingClientRect();
      const px = ((e.clientX - rect.left) / rect.width) * W;
      const py = ((e.clientY - rect.top) / rect.height) * H;
      if (px < M.l || px > M.l + pw || py < M.t || py > M.t + ph) return;
      jumpToSI(Math.max(200, Math.min(420, +invX(px).toFixed(2))), Math.max(0.0001, +invY(py).toFixed(3)));
    });
  }
}

function renderSweepChart(containerId, sweep, activeRes) {
  const host = $(containerId);
  if (!host || !sweep) return;
  if (!sweep.in_domain || !sweep.curve || !sweep.curve.length) {
    host.innerHTML = `<div class="sweep-ood-box">
      <span class="badge refusal">Out of Domain</span>
      <div>${esc(sweep.reason || "Fixed state outside applicability domain.")}</div>
      <div class="mono" style="font-size:11.5px;color:var(--muted)">T [${sweep.domain_T[0]}, ${sweep.domain_T[1]}] K · c [${sweep.domain_c[0]}, ${sweep.domain_c[1]}] M</div>
    </div>`;
    return;
  }
  const W = 640, H = 360, M = { l: 60, r: 22, t: 22, b: 44 };
  const pw = W - M.l - M.r, ph = H - M.t - M.b;
  const isIso = sweep.axis === "c";
  const xs = sweep.curve.map((p) => p.x);
  const allD = [...sweep.curve.map((p) => p.D), ...(sweep.experimental || []).map((p) => p.D)];
  const xMin = Math.min(...xs), xMax = Math.max(...xs);
  const dMinRaw = Math.min(...allD), dMaxRaw = Math.max(...allD);
  const pad = Math.max(0.12, (dMaxRaw - dMinRaw) * 0.14);
  const yMin = Math.max(0, dMinRaw - pad), yMax = dMaxRaw + pad;
  const x = (v) => M.l + ((v - xMin) / Math.max(1e-9, xMax - xMin)) * pw;
  const y = (d) => M.t + ph - ((d - yMin) / Math.max(1e-9, yMax - yMin)) * ph;
  const invX = (px) => xMin + ((px - M.l) / pw) * (xMax - xMin);

  const xTicks = Array.from({ length: 6 }, (_, i) => +(xMin + (i * (xMax - xMin)) / 5).toFixed(isIso ? 2 : 1));
  const yTicks = Array.from({ length: 6 }, (_, i) => +(yMin + (i * (yMax - yMin)) / 5).toFixed(2));

  const P = getChartPalette();
  let svg = `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg">`;
  svg += `<rect x="${M.l}" y="${M.t}" width="${pw}" height="${ph}" fill="${P.plotBg}"/>`;
  xTicks.forEach((tv) => { svg += `<line x1="${x(tv).toFixed(1)}" y1="${M.t}" x2="${x(tv).toFixed(1)}" y2="${M.t + ph}" stroke="${P.grid}" stroke-width="1"/>`; });
  yTicks.forEach((yv) => { svg += `<line x1="${M.l}" y1="${y(yv).toFixed(1)}" x2="${M.l + pw}" y2="${y(yv).toFixed(1)}" stroke="${P.grid}" stroke-width="1"/>`; });

  if (isIso && sweep.c_sat_mol_L != null && sweep.c_sat_mol_L >= xMin && sweep.c_sat_mol_L <= xMax) {
    const sx = x(sweep.c_sat_mol_L).toFixed(1);
    svg += `<rect x="${sx}" y="${M.t}" width="${Math.max(0, M.l + pw - +sx).toFixed(1)}" height="${ph}" fill="${P.warnBg}"/>`;
    svg += `<line x1="${sx}" y1="${M.t}" x2="${sx}" y2="${M.t + ph}" stroke="${P.db}" stroke-width="1.5" stroke-dasharray="5 4"/>`;
    svg += `<text x="${(+sx - 5).toFixed(1)}" y="${M.t + 14}" text-anchor="end" font-size="10.5" font-weight="600" fill="${P.db}" font-family="var(--font-mono)">c_sat = ${sweep.c_sat_mol_L} M</text>`;
  }

  const eqPts = sweep.curve.filter((p) => !p.supersaturated);
  const supPts = sweep.curve.filter((p) => p.supersaturated);
  if (eqPts.length >= 2) svg += `<polyline points="${eqPts.map((p) => `${x(p.x).toFixed(1)},${y(p.D).toFixed(1)}`).join(" ")}" fill="none" stroke="${P.ml}" stroke-width="2.2"/>`;
  if (supPts.length >= 2) {
    const bridge = eqPts.length && isIso ? [eqPts[eqPts.length - 1], ...supPts] : supPts;
    svg += `<polyline points="${bridge.map((p) => `${x(p.x).toFixed(1)},${y(p.D).toFixed(1)}`).join(" ")}" fill="none" stroke="${P.warn}" stroke-width="2" stroke-dasharray="5 4"/>`;
  }
  (sweep.experimental || []).forEach((p, idx) => {
    svg += `<circle class="sw-exp-pt" data-sidx="${idx}" cx="${x(p.x).toFixed(1)}" cy="${y(p.D).toFixed(1)}" r="4" fill="${P.dbFill}" stroke="${P.ringStroke}" stroke-width="1.2" style="cursor:pointer"/>`;
  });

  if (activeRes && activeRes.condition && activeRes.final && activeRes.final.answer_type === "value") {
    const cond = activeRes.condition, clamp = (activeRes.route_result || {}).saturation_clamp;
    const axVal = isIso ? (clamp ? clamp.c_sat_mol_L : cond.concentration_mol_L) : cond.temperature_K;
    const ayVal = Number(activeRes.final.diffusion_1e9_m2_s);
    if (axVal >= xMin && axVal <= xMax && Number.isFinite(ayVal)) {
      const mx = x(axVal), my = y(ayVal), col = (activeRes.meta || {}).kind === "db_hit" ? P.db : P.ml;
      svg += `<line x1="${mx.toFixed(1)}" y1="${M.t}" x2="${mx.toFixed(1)}" y2="${M.t + ph}" stroke="${col}" stroke-opacity="0.28" stroke-width="1" stroke-dasharray="3 3"/>`;
      svg += `<line x1="${M.l}" y1="${my.toFixed(1)}" x2="${M.l + pw}" y2="${my.toFixed(1)}" stroke="${col}" stroke-opacity="0.28" stroke-width="1" stroke-dasharray="3 3"/>`;
      svg += `<circle cx="${mx.toFixed(1)}" cy="${my.toFixed(1)}" r="10" fill="${col}" fill-opacity="0.2"/>`;
      svg += `<circle cx="${mx.toFixed(1)}" cy="${my.toFixed(1)}" r="5.5" fill="${col}" stroke="${P.ringStroke}" stroke-width="2"/>`;
    }
  }

  svg += `<rect x="${M.l}" y="${M.t}" width="${pw}" height="${ph}" fill="none" stroke="${P.frame}" stroke-width="1.1"/>`;
  xTicks.forEach((tv) => {
    const xx = x(tv).toFixed(1);
    svg += `<line x1="${xx}" y1="${M.t + ph}" x2="${xx}" y2="${M.t + ph + 4}" stroke="${P.tick}"/>`;
    svg += `<text x="${xx}" y="${M.t + ph + 17}" text-anchor="middle" font-size="11" fill="${P.tick}" font-family="var(--font-mono)">${tv}</text>`;
  });
  yTicks.forEach((yv) => {
    const yy = y(yv).toFixed(1);
    svg += `<line x1="${M.l - 4}" y1="${yy}" x2="${M.l}" y2="${yy}" stroke="${P.tick}"/>`;
    svg += `<text x="${M.l - 8}" y="${(+yy + 3.5).toFixed(1)}" text-anchor="end" font-size="11" fill="${P.tick}" font-family="var(--font-mono)">${yv}</text>`;
  });
  const xLabel = isIso ? `Concentration c (mol/L)  [T = ${sweep.fixed_value} K]` : `Temperature T (K)  [c = ${sweep.fixed_value} mol/L]`;
  svg += `<text x="${M.l + pw / 2}" y="${H - 7}" text-anchor="middle" font-size="12.5" font-weight="600" fill="${P.axis}" font-family="var(--font-serif)">${xLabel}</text>`;
  svg += `<text x="16" y="${M.t + ph / 2}" text-anchor="middle" font-size="12.5" font-weight="600" fill="${P.axis}" font-family="var(--font-serif)" transform="rotate(-90 16 ${M.t + ph / 2})">D (×10⁻⁹ m² s⁻¹)</text>`;
  svg += `<text x="${M.l + pw - 6}" y="${M.t + 14}" text-anchor="end" font-size="10.5" fill="${P.tick}" font-family="var(--font-mono)">${esc(sweep.model)} · DB (${sweep.experimental.length} pts, ${esc(sweep.exp_tolerance)})</text></svg>`;
  host.innerHTML = svg;

  const tip = $("chartTooltip");
  host.querySelectorAll(".sw-exp-pt").forEach((el) => {
    el.addEventListener("mouseenter", (e) => {
      const p = sweep.experimental[+el.dataset.sidx];
      tip.innerHTML = `<strong>DB Record</strong> · D = ${p.D}<br>${isIso ? `c=${p.x} M · T=${p.T} K` : `T=${p.x} K · c=${p.c} M`} · ${esc(p.lineage)}`;
      tip.hidden = false; tip.style.left = `${e.clientX + 12}px`; tip.style.top = `${e.clientY - 12}px`;
    });
    el.addEventListener("mousemove", (e) => { tip.style.left = `${e.clientX + 12}px`; tip.style.top = `${e.clientY - 12}px`; });
    el.addEventListener("mouseleave", () => { tip.hidden = true; });
    el.addEventListener("click", (e) => {
      e.stopPropagation();
      const p = sweep.experimental[+el.dataset.sidx];
      if (isIso) jumpToSI(p.T, p.x); else jumpToSI(p.x, p.c);
    });
  });
  host.querySelector("svg").addEventListener("click", (e) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - rect.left) / rect.width) * W;
    if (px < M.l || px > M.l + pw) return;
    const val = invX(px);
    if (isIso) jumpToSI(sweep.fixed_value, Math.max(xMin, Math.min(xMax, +val.toFixed(3))));
    else jumpToSI(Math.max(xMin, Math.min(xMax, +val.toFixed(2))), sweep.fixed_value);
  });
}

function updateDetLegend() {
  const leg = $("detChartLegend");
  if (!leg) return;
  const zh = STATE.prefs.lang === "zh";
  leg.innerHTML = STATE.chartMode === "phase"
    ? `<span class="leg-item"><i class="leg-dot exp"></i><span>${zh ? "文献实测" : "Curated DB"}</span></span>
       <span class="leg-item"><i class="leg-line sat"></i><span>c<sub>sat</sub>(T)</span></span>
       <span class="leg-item"><i class="leg-box dom"></i><span>${zh ? "适用域" : "Domain"}</span></span>
       <span class="leg-item"><i class="leg-box ood"></i><span>${zh ? "域外" : "OOD"}</span></span>
       <span class="leg-item"><i class="leg-dot query"></i><span>${zh ? "当前点" : "Active"}</span></span>`
    : `<span class="leg-item"><i class="leg-line ml"></i><span>${zh ? "冻结 ML 曲线" : "Frozen ML"}</span></span>
       <span class="leg-item"><i class="leg-line sup"></i><span>${zh ? "过饱和区" : "Supersaturated"}</span></span>
       <span class="leg-item"><i class="leg-dot exp"></i><span>${zh ? "邻近文献" : "Nearby DB"}</span></span>
       <span class="leg-item"><i class="leg-line sat"></i><span>c<sub>sat</sub>(T)</span></span>
       <span class="leg-item"><i class="leg-dot query"></i><span>${zh ? "当前点" : "Active"}</span></span>`;
}

function renderSysMetrics(sysId) {
  const sys = STATE.sysMap[sysId];
  if (!sys) return;
  const zh = STATE.prefs.lang === "zh";
  $("detSysMetrics").innerHTML = `
    <div class="metric-tile"><div class="mlab">${zh ? "实测" : "DB"}</div><div class="mval">${sys.n_records} (${sys.n_lineages} lin)</div></div>
    <div class="metric-tile"><div class="mlab">${zh ? "模型" : "Model"}</div><div class="mval">${esc(sys.model)}</div></div>
    <div class="metric-tile"><div class="mlab">CV MdAPE</div><div class="mval">${sys.cv_mdape_percent}%</div></div>
    <div class="metric-tile"><div class="mlab">T Box</div><div class="mval">${sys.domain_T[0]}–${sys.domain_T[1]} K</div></div>
  `;
}

async function refreshDetChart(res) {
  const zh = STATE.prefs.lang === "zh";
  const sysId = (res && res.condition) ? res.condition.system : STATE.activeSystem;
  updateDetLegend();
  if (STATE.chartMode === "phase") {
    $("detChartTitle").innerHTML = `${fmtSysHtml(sysId)} · ${zh ? "相空间" : "Phase Space"}`;
    if (res && res.condition) {
      const clamp = (res.route_result || {}).saturation_clamp;
      renderPhaseChart("detPhaseChart", sysId, {
        T: res.condition.temperature_K, c: res.condition.concentration_mol_L,
        clamped_c: clamp ? clamp.c_sat_mol_L : null, kind: (res.meta || {}).kind || "refuse",
      }, true);
    } else renderPhaseChart("detPhaseChart", sysId, null, true);
    return;
  }
  const axis = STATE.chartMode === "isotherm" ? "c" : "T";
  const cond = res && res.condition;
  const fixedVal = axis === "c"
    ? (cond ? cond.temperature_K : parseFloat($("detT").value) || 298.15)
    : (cond ? cond.concentration_mol_L : parseFloat($("detC").value) || 1.0);
  $("detChartTitle").innerHTML = axis === "c"
    ? `${fmtSysHtml(sysId)} · ${zh ? "等温线 D(c)" : "Isotherm D(c)"}`
    : `${fmtSysHtml(sysId)} · ${zh ? "变温线 D(T)" : "Temp Sweep D(T)"}`;
  const sweep = await (await fetch("/api/sweep", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ system: sysId, axis, fixed_value: fixedVal, n_points: 80 }),
  })).json();
  STATE.lastSweepData = sweep;
  renderSweepChart("detPhaseChart", sweep, res);
}

document.querySelectorAll("#chartModeSeg .seg-btn").forEach((b) => {
  b.addEventListener("click", () => {
    STATE.chartMode = b.dataset.mode;
    document.querySelectorAll("#chartModeSeg .seg-btn").forEach((x) => x.classList.toggle("active", x === b));
    refreshDetChart(STATE.lastDetResult);
  });
});

function downloadBlob(name, content, mime) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([content], { type: mime }));
  a.download = name; a.click(); URL.revokeObjectURL(a.href);
}
$("exportChartSvgBtn").addEventListener("click", () => {
  const svgEl = $("detPhaseChart").querySelector("svg");
  if (!svgEl) return;
  downloadBlob(`aquadiff_${STATE.activeSystem}_${STATE.chartMode}.svg`, new XMLSerializer().serializeToString(svgEl), "image/svg+xml;charset=utf-8");
});
$("exportChartCsvBtn").addEventListener("click", () => {
  if (STATE.chartMode === "phase") {
    const sys = STATE.sysMap[STATE.activeSystem];
    if (!sys) return;
    const lines = ["system,temperature_K,concentration_mol_L,diffusion_1e9_m2_s,lineage"];
    (sys.points || []).forEach((p) => lines.push(`${sys.system},${p.T},${p.c},${p.D},"${p.lineage}"`));
    downloadBlob(`aquadiff_${sys.system}_db.csv`, lines.join("\n"), "text/csv;charset=utf-8");
    return;
  }
  const sw = STATE.lastSweepData;
  if (!sw || !sw.curve || !sw.curve.length) return;
  const xCol = sw.axis === "c" ? "concentration_mol_L" : "temperature_K";
  const fixedCol = sw.axis === "c" ? "fixed_temperature_K" : "fixed_concentration_mol_L";
  const lines = [`series,system,${fixedCol},${xCol},diffusion_1e9_m2_s,supersaturated_or_lineage`];
  sw.curve.forEach((p) => lines.push(`ml_curve,${sw.system},${sw.fixed_value},${p.x},${p.D},${p.supersaturated}`));
  (sw.experimental || []).forEach((p) => lines.push(`db_record,${sw.system},${sw.fixed_value},${p.x},${p.D},"${p.lineage}"`));
  downloadBlob(`aquadiff_${sw.system}_${STATE.chartMode}.csv`, lines.join("\n"), "text/csv;charset=utf-8");
});

/* ==================== TAB 2: CLAUDE-STYLE SLM CHAT & HISTORY ==================== */
document.querySelectorAll("#payloadModeSeg .seg-btn").forEach((b) => {
  b.addEventListener("click", () => {
    STATE.payloadMode = b.dataset.val;
    document.querySelectorAll("#payloadModeSeg .seg-btn").forEach((x) => x.classList.toggle("active", x === b));
  });
});
$("modelStatusPill").addEventListener("click", () => openSettingsModal("model"));
$("plusEndpointBtn").addEventListener("click", () => {
  $("plusPopover").hidden = true;
  $("plusMenuBtn").classList.remove("open");
  openSettingsModal("model");
});

function renderReplayChips() {
  const rb = $("replayChips");
  if (!rb) return;
  const zh = STATE.prefs.lang === "zh";
  rb.innerHTML = REPLAY_CASES.map((c, idx) => `
    <button class="chip" data-cidx="${idx}">
      <span class="chip-dot ${c.kind}"></span>
      <span>${esc(zh ? c.zh : c.en)}</span>
    </button>
  `).join("");
  rb.querySelectorAll(".chip").forEach((b) => b.addEventListener("click", () => {
    $("plusPopover").hidden = true;
    $("plusMenuBtn").classList.remove("open");
    const c = REPLAY_CASES[+b.dataset.cidx];
    if (c.discuss) sendSlmMessage({ question: zh ? c.zh : c.en });
    else if (STATE.llmOnline && c.prompt) sendSlmMessage({ question: c.prompt });
    else sendSlmMessage({ replay_case: c.key });
  }));
}

(function initPlusPopover() {
  const btn = $("plusMenuBtn"), pop = $("plusPopover");
  if (!btn || !pop) return;
  btn.addEventListener("click", (e) => {
    e.stopPropagation();
    pop.hidden = !pop.hidden;
    btn.classList.toggle("open", !pop.hidden);
  });
  document.addEventListener("click", (e) => {
    if (!pop.contains(e.target) && e.target !== btn) {
      pop.hidden = true;
      btn.classList.remove("open");
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { pop.hidden = true; btn.classList.remove("open"); }
  });
})();

function fmtShortTime(ts) {
  const d = new Date(ts);
  return `${d.getMonth() + 1}/${d.getDate()} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

function renderSessionList() {
  const box = $("histList");
  if (!STATE.sessions.length) {
    box.innerHTML = `<div class="hist-empty">${STATE.prefs.lang === "zh" ? "暂无对话" : "No conversations yet"}</div>`;
    return;
  }
  box.innerHTML = STATE.sessions.map((s) => `
    <div class="hist-item ${s.id === STATE.curSessionId ? "active" : ""}" data-sid="${s.id}">
      <div class="hist-title">${esc(s.title)}</div>
      <div class="hist-meta">${fmtShortTime(s.created)} · ${s.turns.length}</div>
      <button class="hist-del" title="Delete">×</button>
    </div>
  `).join("");
  box.querySelectorAll(".hist-item").forEach((el) => {
    el.addEventListener("click", (e) => {
      if (e.target.classList.contains("hist-del")) return;
      loadChatSession(el.dataset.sid);
      setTab("slm");
    });
    el.querySelector(".hist-del").addEventListener("click", async (e) => {
      e.stopPropagation();
      const sid = el.dataset.sid;
      const zh = STATE.prefs.lang === "zh";
      const sess = STATE.sessions.find((x) => x.id === sid);
      const ok = await confirmDialog({
        title: zh ? "删除这条对话？" : "Delete this conversation?",
        text: (sess ? `“${sess.title}”\n` : "") + (zh ? "删除后无法恢复。" : "This cannot be undone."),
        okLabel: zh ? "删除" : "Delete",
        cancelLabel: zh ? "取消" : "Cancel",
      });
      if (!ok) return;
      STATE.sessions = STATE.sessions.filter((x) => x.id !== sid);
      saveSessions();
      if (STATE.curSessionId === sid) startNewChat();
      renderSessionList();
    });
  });
}

function confirmDialog({ title, text, okLabel, cancelLabel }) {
  return new Promise((resolve) => {
    const m = $("confirmModal"), ok = $("confirmOk"), cancel = $("confirmCancel");
    $("confirmTitle").textContent = title;
    $("confirmText").textContent = text;
    ok.textContent = okLabel; cancel.textContent = cancelLabel;
    const done = (v) => {
      m.hidden = true;
      ok.removeEventListener("click", onOk); cancel.removeEventListener("click", onCancel);
      m.removeEventListener("click", onBackdrop); document.removeEventListener("keydown", onKey, true);
      resolve(v);
    };
    const onOk = () => done(true), onCancel = () => done(false);
    const onBackdrop = (e) => { if (e.target === m) done(false); };
    const onKey = (e) => { if (e.key === "Escape") { e.stopPropagation(); done(false); } };
    ok.addEventListener("click", onOk); cancel.addEventListener("click", onCancel);
    m.addEventListener("click", onBackdrop); document.addEventListener("keydown", onKey, true);
    m.hidden = false;
    cancel.focus();
  });
}

const GREETINGS = {
  en: [
    "Let's get started with aqueous property data.",
    "What would you like to know about aqueous solutions?",
    "Ask about diffusion in salt water.",
    "Which electrolyte shall we look at today?",
    "Every number here comes with its provenance.",
    "From NaCl to CaCl\u2082, ask away.",
  ],
  zh: [
    "让我们开始处理水溶液的物性数据吧",
    "今天想了解哪种水溶液的性质？",
    "问问盐水里的扩散行为吧",
    "今天我们来看哪种电解质？",
    "每个数值，都有据可查",
    "从 NaCl 到 CaCl\u2082，尽管问",
  ],
};
let greetIdx = Math.floor(Math.random() * GREETINGS.en.length);
function setGreeting(reroll) {
  const n = GREETINGS.en.length;
  if (reroll) greetIdx = (greetIdx + 1 + Math.floor(Math.random() * (n - 1))) % n;
  const el = $("chatGreeting");
  if (el) el.textContent = (GREETINGS[STATE.prefs.lang] || GREETINGS.en)[greetIdx];
}

function startNewChat() {
  STATE.curSessionId = null;
  STATE.lastSlmResult = null;
  $("chatFeed").innerHTML = "";
  $("chatFeed").hidden = true;
  $("chatEmpty").hidden = false;
  setGreeting(true);
  $("slmLayout").querySelector(".chat-column").classList.remove("has-messages");
  renderSessionList();
  $("slmInput").focus();
}

$("newChatBtn").addEventListener("click", () => { startNewChat(); setTab("slm"); });
$("railNewChatBtn").addEventListener("click", () => { startNewChat(); setTab("slm"); });

function buildDeterministicLead(turn) {
  const f = turn.final || {}, m = turn.meta || {}, c = turn.condition || {};
  const zh = STATE.prefs.lang === "zh";
  if (f.answer_type === "discussion") return "";
  if (f.answer_type === "value" && c.system) {
    if (m.kind === "db_hit") {
      return zh
        ? `在实验归档库中命中 ${m.n_records || 1} 条实测记录，${c.system}（T = ${c.temperature_K} K，c = ${c.concentration_mol_L} mol/L）的互扩散系数为：`
        : `Matched ${m.n_records || 1} curated experimental record(s) for ${c.system} at T = ${c.temperature_K} K, c = ${c.concentration_mol_L} mol/L:`;
    }
    return zh
      ? `经确定性路由校验处于适用域内，由冻结专用模型（${m.model_display || "ML"}，${m.registry_fp || "ffbc8b45"}）预测 ${c.system} 在 T = ${c.temperature_K} K、c = ${m.effective_concentration_mol_L ?? c.concentration_mol_L} mol/L 处的互扩散系数为：`
      : `Validated within applicability domain; frozen ${m.model_display || "ML"} (${m.registry_fp || "ffbc8b45"}) predicts for ${c.system} at T = ${c.temperature_K} K, c = ${m.effective_concentration_mol_L ?? c.concentration_mol_L} mol/L:`;
  }
  return "";
}

function buildTurnDom(turn, turnIdx) {
  const wrap = document.createElement("div");
  wrap.className = "chat-turn";
  const f = turn.final || {};
  const m = turn.meta || {};
  const isDiscuss = f.answer_type === "discussion";
  const cls = isDiscuss ? "discussion" : (f.answer_type === "value" ? (m.kind === "db_hit" ? "db" : "ml") : (f.answer_type === "refusal" ? "refusal" : "clarify"));
  const checks = (turn.faithfulness || {}).checks || {};
  const faithPills = Object.entries(checks).map(([k, ok]) =>
    `<span class="check-chip ${ok ? "pass" : "fail"}">${esc(k)} ${ok ? "✓" : "✗"}</span>`
  ).join("");
  const stages = turn.stages || [];
  const stepBtns = [1, 2, 3, 4, 5].map((n) => {
    const st = stages.find((s) => s.n === n);
    if (!st) return `<button class="step-pill" data-step="${n}" disabled>${n}</button>`;
    const sc = st.status === "fail" ? "done-fail" : (st.role === "llm" ? "done-llm" : "done-host");
    return `<button class="step-pill ${sc}" data-step="${n}">${n} · ${esc(st.code)}</button>`;
  }).join("");
  const lead = buildDeterministicLead(turn);

  wrap.innerHTML = `
    <div class="msg-user"><div class="msg-user-bubble">${esc(turn.question)}</div></div>
    <div class="msg-bot">
      <div class="bot-answer-head">
        <span class="badge ${cls}">${esc(isDiscuss ? "Discussion · Non-Numeric" : (f.answer_type === "value" ? f.source_type : (f.answer_type || "pending")))}</span>
        ${turn.replay ? '<span class="subtle-pill">R2 Replay</span>' : ""}
        ${turn.faithfulness ? `<span class="subtle-pill">${turn.faithfulness.faithful ? "R2 Verified ✓" : "Audit Failed ✗"}</span>` : ""}
      </div>
      ${lead ? `<div class="bot-lead">${esc(lead)}</div>` : ""}
      ${f.answer_type === "value"
        ? `<div class="bot-val-line">${esc(f.diffusion_1e9_m2_s)}<span class="unit">× 10<sup>−9</sup> m<sup>2</sup> s<sup>−1</sup></span></div>`
        : `<div class="bot-lead">${esc(f.notes || "…")}</div>`}
      ${f.source_reference ? `<div class="bot-src">${esc(f.source_reference)}</div>` : ""}
      ${f.answer_type === "value" && f.notes ? `<div class="bot-note">${esc(f.notes)}</div>` : ""}
      ${stages.length ? `<button class="trace-inline-toggle" data-tidx="${turnIdx}">Inspect 5-stage trace ▾</button>
      <div class="collapsible-details">
        <div>
          <div class="stepper-bar">${stepBtns}</div>
          <pre class="insp-pre"></pre>
          ${faithPills ? `<div class="faith-strip">${faithPills}</div>` : ""}
        </div>
      </div>` : ""}
    </div>
  `;

  if (stages.length) {
    const coll = wrap.querySelector(".collapsible-details");
    const pre = wrap.querySelector(".insp-pre");
    const toggleBtn = wrap.querySelector(".trace-inline-toggle");
    const showStep = (n) => {
      const st = stages.find((s) => s.n === n);
      if (!st) return;
      wrap.querySelectorAll(".step-pill").forEach((b) => b.classList.toggle("selected", +b.dataset.step === n));
      pre.textContent = st.tool_block
        ? st.tool_block
        : JSON.stringify(st.intent || st.condition || st.decision || { route: st.route, trace: st.trace, saturation: st.saturation, raw: st.raw, error: st.error }, null, 2);
    };
    showStep(stages[stages.length - 1].n);
    wrap.querySelectorAll(".step-pill").forEach((b) => b.addEventListener("click", () => showStep(+b.dataset.step)));
    toggleBtn.addEventListener("click", () => {
      coll.classList.toggle("force-open");
      toggleBtn.textContent = coll.classList.contains("force-open") ? "Hide 5-stage trace ▴" : "Inspect 5-stage trace ▾";
    });
  }
  return wrap;
}

function loadChatSession(sid) {
  const s = STATE.sessions.find((x) => x.id === sid);
  if (!s) return;
  STATE.curSessionId = sid;
  $("chatEmpty").hidden = true;
  $("chatFeed").hidden = false;
  $("slmLayout").querySelector(".chat-column").classList.add("has-messages");
  const feed = $("chatFeed");
  feed.innerHTML = "";
  s.turns.forEach((t, idx) => feed.appendChild(buildTurnDom(t, idx)));
  feed.scrollTop = feed.scrollHeight;
  const last = s.turns[s.turns.length - 1];
  if (last) {
    STATE.lastSlmResult = last;
    syncSlmChartFromTurn(last);
  }
  renderSessionList();
}

function syncSlmChartFromTurn(turn) {
  const routeStage = (turn.stages || []).find((s) => s.code === "route");
  if (routeStage && routeStage.meta) {
    const m = routeStage.meta, clamp = routeStage.saturation_clamp;
    $("slmChartTitle").innerHTML = `${fmtSysHtml(m.system)} · Phase Space`;
    renderPhaseChart("slmPhaseChart", m.system, {
      T: m.temperature_K, c: m.concentration_mol_L,
      clamped_c: clamp ? clamp.c_sat_mol_L : null, kind: m.kind,
    }, false);
  }
}

async function sendSlmMessage({ question = "", replay_case = null }) {
  const qText = question.trim();
  if (!replay_case && !qText) return;

  $("chatEmpty").hidden = true;
  $("chatFeed").hidden = false;
  $("slmLayout").querySelector(".chat-column").classList.add("has-messages");
  $("slmInput").value = "";
  $("runSlmBtn").disabled = true;

  const feed = $("chatFeed");
  const pending = document.createElement("div");
  pending.className = "chat-turn";
  pending.innerHTML = `<div class="msg-user"><div class="msg-user-bubble">${esc(replay_case ? "Running R2 replay…" : qText)}</div></div><div class="msg-bot"><div class="bot-note">Routing through Repaired-R2 backend…</div></div>`;
  feed.appendChild(pending);
  feed.scrollTop = feed.scrollHeight;

  const collectedStages = [];
  let finalEv = null;

  try {
    const sessNow = STATE.sessions.find((x) => x.id === STATE.curSessionId);
    const prevRouted = sessNow ? [...sessNow.turns].reverse().find((t) => t.condition && t.final && t.final.answer_type !== "discussion") : null;
    const contextPayload = prevRouted ? { question: prevRouted.question, condition: prevRouted.condition, final: prevRouted.final } : null;
    const historyPayload = sessNow
      ? sessNow.turns.slice(-3).flatMap((t) => {
          const out = [{ role: "user", content: t.question || "" }];
          const f = t.final || {};
          const reply = f.answer_type === "value"
            ? `D = ${f.diffusion_1e9_m2_s} x 10^-9 m^2/s (${f.source_type}: ${f.source_reference}). ${f.notes || ""}`
            : (f.notes || "");
          if (reply.trim()) out.push({ role: "assistant", content: reply.trim() });
          return out;
        })
      : [];
    const resp = await fetch("/api/ask_stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: qText,
        host_direct_payload: STATE.payloadMode === "host_direct",
        replay_case,
        context: contextPayload,
        history: historyPayload,
      }),
    });
    const reader = resp.body.getReader();
    const dec = new TextDecoder();
    let buf = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let idx;
      while ((idx = buf.indexOf("\n")) >= 0) {
        const line = buf.slice(0, idx).trim();
        buf = buf.slice(idx + 1);
        if (!line) continue;
        const ev = JSON.parse(line);
        if (ev.type === "stage") collectedStages.push(ev.stage);
        else if (ev.type === "final") finalEv = ev;
      }
    }
    if (finalEv) {
      const turnObj = {
        question: finalEv.question || qText,
        replay: !!finalEv.replay,
        condition: finalEv.condition,
        final: finalEv.final,
        faithfulness: finalEv.faithfulness,
        meta: finalEv.meta,
        stages: collectedStages,
      };
      let sess = STATE.sessions.find((x) => x.id === STATE.curSessionId);
      if (!sess) {
        STATE.curSessionId = "c" + Date.now();
        sess = { id: STATE.curSessionId, title: turnObj.question.slice(0, 32), created: Date.now(), turns: [] };
        STATE.sessions.unshift(sess);
      }
      sess.turns.push(turnObj);
      saveSessions();
      STATE.lastSlmResult = turnObj;
      pending.replaceWith(buildTurnDom(turnObj, sess.turns.length - 1));
      syncSlmChartFromTurn(turnObj);
      renderSessionList();
      feed.scrollTop = feed.scrollHeight;
    }
  } catch (err) {
    pending.querySelector(".msg-bot").innerHTML = `<div class="bot-note" style="color:var(--ref-ink)">Error: ${esc(err)}</div>`;
  } finally {
    $("runSlmBtn").disabled = false;
  }
}

$("runSlmBtn").addEventListener("click", () => sendSlmMessage({ question: $("slmInput").value }));
$("slmInput").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendSlmMessage({ question: $("slmInput").value });
  }
});
$("copySlmJsonBtn").addEventListener("click", () => {
  if (STATE.lastSlmResult) navigator.clipboard.writeText(JSON.stringify(STATE.lastSlmResult, null, 2));
});

/* ==================== TAB 3: BATCH ==================== */
function renderBatchTable() {
  const data = STATE.lastBatchData;
  if (!data) return;
  const rows = data.results.filter((r) => {
    if (STATE.batchFilter === "db") return r.route.startsWith("db_hit");
    if (STATE.batchFilter === "ml") return r.route === "ml";
    if (STATE.batchFilter === "clamp") return r.saturation_clamped;
    if (STATE.batchFilter === "ref") return r.answer_type !== "value";
    return true;
  });
  $("batchTbody").innerHTML = rows.map((r) => {
    const bcls = r.route.startsWith("db_hit") ? "db" : (r.route === "ml" ? "ml" : (r.answer_type === "refusal" ? "refusal" : "clarify"));
    const flags = [];
    if (r.saturation_clamped) flags.push("CLAMPED");
    if (r.supersaturation_advisory) flags.push("METASTABLE");
    return `<tr data-sys="${esc(r.system)}" data-t="${r.temperature_K ?? ""}" data-c="${r.concentration_mol_L ?? ""}">
      <td class="mono">${esc(r.id)}</td>
      <td>${fmtSysHtml(r.system)}</td>
      <td class="mono">${r.temperature_K != null ? Number(r.temperature_K).toFixed(2) : "—"}</td>
      <td class="mono">${r.concentration_mol_L != null ? Number(r.concentration_mol_L).toFixed(4) : "—"}</td>
      <td><span class="badge ${bcls}">${esc(r.route)}</span></td>
      <td class="mono"><strong>${r.diffusion_1e9_m2_s != null ? r.diffusion_1e9_m2_s : "—"}</strong></td>
      <td>${flags.length ? `<span class="lin-tag">${flags.join("·")}</span> ` : ""}${esc(r.source_reference || r.notes || "—")}</td>
    </tr>`;
  }).join("");
  $("batchTbody").querySelectorAll("tr").forEach((tr) => {
    tr.addEventListener("click", () => {
      const sys = tr.dataset.sys, t = parseFloat(tr.dataset.t), c = parseFloat(tr.dataset.c);
      if (!STATE.sysMap[sys] || !Number.isFinite(t) || !Number.isFinite(c)) return;
      setTab("deterministic");
      selectSystem(sys, false);
      jumpToSI(t, c);
    });
  });
}

function renderBatch(data) {
  STATE.lastBatchData = data;
  STATE.batchFilter = "all";
  const s = data.summary, fbar = $("batchFilterBar");
  fbar.hidden = false;
  const btns = [
    { k: "all", txt: `All (${s.total})` }, { k: "db", txt: `DB (${s.db_hit})` },
    { k: "ml", txt: `ML (${s.ml})` }, { k: "clamp", txt: `Clamped (${s.saturation_clamp})` },
    { k: "ref", txt: `Refusal (${s.refusal + s.clarify})` },
  ];
  fbar.innerHTML = btns.map((b) => `<button class="filter-btn ${b.k === "all" ? "active" : ""}" data-fk="${b.k}">${b.txt}</button>`).join("")
    + `<span class="rlat" style="align-self:center">${s.runtime_ms} ms</span>`;
  fbar.querySelectorAll(".filter-btn").forEach((b) => {
    b.addEventListener("click", () => {
      STATE.batchFilter = b.dataset.fk;
      fbar.querySelectorAll(".filter-btn").forEach((x) => x.classList.toggle("active", x === b));
      renderBatchTable();
    });
  });
  const dbar = $("batchDistBar");
  dbar.hidden = false;
  const tot = Math.max(1, s.total);
  dbar.innerHTML = `<div class="dist-seg db" style="width:${(s.db_hit / tot) * 100}%"></div><div class="dist-seg ml" style="width:${(s.ml / tot) * 100}%"></div><div class="dist-seg ref" style="width:${((s.refusal + s.clarify) / tot) * 100}%"></div>`;
  renderBatchTable();
  $("exportCsvBtn").disabled = false;
  $("exportJsonBtn").disabled = false;
}

async function runBatchPayload(payload) {
  const data = await (await fetch("/api/batch", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
  })).json();
  if (data.results) renderBatch(data);
}
$("loadFoBtn").addEventListener("click", () => runBatchPayload({ preset: "fo_57" }));
$("loadMixedBtn").addEventListener("click", () => runBatchPayload({ preset: "mixed_10" }));
$("csvFileInput").addEventListener("change", (e) => {
  const file = e.target.files[0]; if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    const lines = String(reader.result).split(/\r?\n/).filter((l) => l.trim());
    if (lines.length < 2) return;
    const headers = lines[0].split(",").map((h) => h.trim().replace(/^"|"$/g, ""));
    const rows = lines.slice(1).map((ln) => {
      const cols = ln.split(",").map((v) => v.trim().replace(/^"|"$/g, ""));
      const o = {}; headers.forEach((h, i) => { o[h] = cols[i]; }); return o;
    });
    runBatchPayload({ rows });
  };
  reader.readAsText(file);
});
$("exportCsvBtn").addEventListener("click", () => {
  if (!STATE.lastBatchData) return;
  const cols = ["id", "system", "temperature_K", "concentration_mol_L", "route", "answer_type", "diffusion_1e9_m2_s", "source_type", "source_reference", "saturation_clamped", "notes"];
  const lines = [cols.join(","), ...STATE.lastBatchData.results.map((r) => cols.map((c) => `"${String(r[c] ?? "").replace(/"/g, '""')}"`).join(","))];
  downloadBlob("aquadiff_batch.csv", lines.join("\n"), "text/csv;charset=utf-8");
});
$("exportJsonBtn").addEventListener("click", () => {
  if (!STATE.lastBatchData) return;
  downloadBlob("aquadiff_batch_audit.json", JSON.stringify(STATE.lastBatchData, null, 2), "application/json;charset=utf-8");
});

/* ==================== UNIFIED SETTINGS MODAL ==================== */
function renderSpecsContent() {
  if (!STATE.meta) return;
  const m = STATE.meta;
  $("specsBody").innerHTML = `
    <div class="pill-metrics" style="margin:0 0 12px">
      <span class="mpill">${m.total_records} Records</span>
      <span class="mpill">${m.total_lineages} Lineages</span>
      <span class="mpill">Registry ${esc(m.registry_fp)}</span>
      <span class="mpill">τ = ${m.tau_percent}%</span>
      <span class="mpill">Ext Acc@10% ${esc(m.external_in_domain_acc10)}</span>
    </div>
    <div class="specs-grid">
      ${m.systems.map((s) => `
        <div class="spec-card">
          <h4>${fmtSysHtml(s.system)}</h4>
          <div class="spec-line">Records: <b>${s.n_records}</b> (${s.n_lineages} lin) · Model: <b>${esc(s.model)}</b></div>
          <div class="spec-line">Domain: T <b>[${s.domain_T[0]}, ${s.domain_T[1]}] K</b> · c <b>[${s.domain_c[0]}, ${s.domain_c[1]}] M</b></div>
          <div class="spec-line">CV MdAPE: <b>${s.cv_mdape_percent}%</b> · CRC Sat: <b>${s.sat_points.length} pts</b></div>
          <div class="lin-tags" style="margin-top:6px">${s.lineages.map((l) => `<span class="lin-tag" title="${esc(l.ref)}">${esc(l.short)} ×${l.n}</span>`).join("")}</div>
        </div>
      `).join("")}
    </div>
  `;
}

function selectSettingsTab(tabKey) {
  document.querySelectorAll("#settingsTabs .set-tab").forEach((b) => b.classList.toggle("active", b.dataset.stab === tabKey));
  document.querySelectorAll("#settingsModal .set-pane").forEach((p) => p.classList.toggle("active", p.id === `setPane-${tabKey}`));
  if (tabKey === "specs") renderSpecsContent();
}

function openSettingsModal(tabKey = "general") {
  selectSettingsTab(tabKey);
  $("settingsModal").hidden = false;
}

document.querySelectorAll("#settingsTabs .set-tab").forEach((b) => {
  b.addEventListener("click", () => selectSettingsTab(b.dataset.stab));
});
$("openSettingsBtn").addEventListener("click", () => openSettingsModal("general"));

const MODEL_PROVIDERS = {
  lmstudio:    { base_url: "http://127.0.0.1:1234/v1", api_type: "openai", local: true, models: ["qwen3-4b-instruct-2507"] },
  ollama:      { base_url: "http://127.0.0.1:11434/v1", api_type: "openai", local: true, models: ["qwen3:4b", "llama3.1:8b"] },
  deepseek:    { base_url: "https://api.deepseek.com/v1", api_type: "openai", local: false, models: ["deepseek-chat", "deepseek-reasoner"] },
  kimi:        { base_url: "https://api.moonshot.cn/v1", api_type: "openai", local: false, models: ["kimi-k2.5", "moonshot-v1-8k", "moonshot-v1-32k"] },
  qwen:        { base_url: "https://dashscope.aliyuncs.com/compatible-mode/v1", api_type: "openai", local: false, models: ["qwen-plus", "qwen-turbo", "qwen-max", "qwen3-32b"] },
  zhipu:       { base_url: "https://open.bigmodel.cn/api/paas/v4", api_type: "openai", local: false, models: ["glm-4-flash", "glm-4-plus", "glm-4-air"] },
  siliconflow: { base_url: "https://api.siliconflow.cn/v1", api_type: "openai", local: false, models: ["deepseek-ai/DeepSeek-V3", "Qwen/Qwen2.5-7B-Instruct"] },
  openai:      { base_url: "https://api.openai.com/v1", api_type: "openai", local: false, models: ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini"] },
  anthropic:   { base_url: "https://api.anthropic.com/v1", api_type: "anthropic", local: false, models: ["claude-sonnet-4-20250514", "claude-3-7-sonnet-20250219", "claude-3-5-haiku-20241022"] },
  gemini:      { base_url: "https://generativelanguage.googleapis.com/v1beta/openai", api_type: "openai", local: false, models: ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"] },
  openrouter:  { base_url: "https://openrouter.ai/api/v1", api_type: "openai", local: false, models: ["openai/gpt-4o-mini", "anthropic/claude-3.5-sonnet", "deepseek/deepseek-chat"] },
  xai:         { base_url: "https://api.x.ai/v1", api_type: "openai", local: false, models: ["grok-3-mini", "grok-3"] },
  custom:      { base_url: "", api_type: "openai", local: false, models: [] },
};

function detectProviderKey(baseUrl, apiType) {
  const u = (baseUrl || "").toLowerCase();
  if (apiType === "anthropic" || u.includes("anthropic.com")) return "anthropic";
  if (u.includes("api.deepseek.com")) return "deepseek";
  if (u.includes("api.moonshot.cn")) return "kimi";
  if (u.includes("dashscope.aliyuncs.com")) return "qwen";
  if (u.includes("open.bigmodel.cn")) return "zhipu";
  if (u.includes("siliconflow.cn")) return "siliconflow";
  if (u.includes("api.openai.com")) return "openai";
  if (u.includes("generativelanguage.googleapis.com")) return "gemini";
  if (u.includes("openrouter.ai")) return "openrouter";
  if (u.includes("api.x.ai")) return "xai";
  if (u.includes(":11434")) return "ollama";
  if (u.includes(":1234")) return "lmstudio";
  return "custom";
}

function populateModelSelect(models, preferred) {
  const sel = $("cfgModelSelect"), customIn = $("cfgModel");
  const list = [];
  const seen = new Set();
  const add = (m) => {
    const v = String(m || "").trim();
    if (v && !seen.has(v)) { seen.add(v); list.push(v); }
  };
  if (preferred) add(preferred);
  (models || []).forEach(add);

  const zh = STATE.prefs.lang === "zh";
  sel.innerHTML = list.map((m) => `<option value="${esc(m)}">${esc(m)}</option>`).join("")
    + `<option value="__custom__">${zh ? "手动输入自定义模型 ID…" : "Custom model ID…"}</option>`;
  if (preferred && seen.has(preferred)) {
    sel.value = preferred;
    customIn.hidden = true;
    customIn.value = preferred;
  } else if (list.length) {
    sel.value = list[0];
    customIn.hidden = true;
    customIn.value = list[0];
  } else {
    sel.value = "__custom__";
    customIn.hidden = false;
  }
}

function getSelectedModelId() {
  const sel = $("cfgModelSelect");
  return sel.value === "__custom__" ? $("cfgModel").value.trim() : sel.value;
}

let _hasSavedApiKey = false;

function syncProviderUi(provKey, keepUrl = false) {
  const spec = MODEL_PROVIDERS[provKey] || MODEL_PROVIDERS.custom;
  const zh = STATE.prefs.lang === "zh";
  $("cfgProvider").value = provKey;
  if (!keepUrl && spec.base_url) $("cfgBaseUrl").value = spec.base_url;
  $("cfgKeyHint").textContent = spec.local
    ? (zh ? "（本地模型可留空）" : "(optional for local)")
    : (_hasSavedApiKey
      ? (zh ? "（已保存，留空即沿用）" : "(saved locally · leave blank to keep)")
      : (zh ? "（仅存本机，不上传第三方）" : "(stored locally only)"));
  $("cfgApiKey").placeholder = spec.local
    ? (zh ? "本地服务通常无需填写" : "Optional for local servers")
    : (_hasSavedApiKey
      ? (zh ? "••••••••（已保存，如需更换再重新粘贴）" : "•••••••• (saved · paste new key to replace)")
      : (zh ? "粘贴 API Key 后点击“获取模型”" : "Paste API key, then click Fetch Models"));
  if ($("cfgRememberRow")) $("cfgRememberRow").hidden = !!spec.local;
  $("cfgAdvanced").open = !!(spec.local || provKey === "custom");
}

function updateModelPill(ok, modelName) {
  STATE.llmOnline = !!ok;
  const shortM = modelName ? String(modelName).split("/").pop() : "SLM";
  $("llmDot").className = "sb-dot " + (ok ? "ok" : "warn");
  $("llmStatusText").textContent = ok ? `${shortM} ⌄` : "Offline · R2 ⌄";
}

async function refreshConfig(probe = false) {
  const cfg = await (await fetch(`/api/config${probe ? "?probe=1" : ""}`)).json();
  const provKey = detectProviderKey(cfg.base_url, cfg.api_type);
  const spec = MODEL_PROVIDERS[provKey] || MODEL_PROVIDERS.custom;
  _hasSavedApiKey = !!cfg.has_api_key;
  if ($("cfgRememberKey")) $("cfgRememberKey").checked = !!cfg.remember_api_key;
  $("cfgBaseUrl").value = cfg.base_url || "";
  $("cfgExtraBody").value = cfg.extra_body ? JSON.stringify(cfg.extra_body) : "";
  syncProviderUi(provKey, true);
  const liveModels = (cfg.probe && cfg.probe.reachable && cfg.probe.models && cfg.probe.models.length)
    ? cfg.probe.models
    : spec.models;
  populateModelSelect(liveModels, cfg.model || "");
  const ok = cfg.probe && cfg.probe.reachable;
  updateModelPill(ok, cfg.model);
}

let _clearApiKeyOnSave = false;
$("cfgProvider").addEventListener("change", () => {
  const provKey = $("cfgProvider").value;
  const spec = MODEL_PROVIDERS[provKey] || MODEL_PROVIDERS.custom;
  _hasSavedApiKey = false;
  syncProviderUi(provKey, false);
  populateModelSelect(spec.models, spec.models[0] || "");
  if (spec.local) {
    $("cfgApiKey").value = "";
    _clearApiKeyOnSave = true;
  } else {
    _clearApiKeyOnSave = false;
  }
  $("probeResult").hidden = true;
});
$("cfgModelSelect").addEventListener("change", () => {
  const isCustom = $("cfgModelSelect").value === "__custom__";
  $("cfgModel").hidden = !isCustom;
  if (isCustom) $("cfgModel").focus();
  else $("cfgModel").value = $("cfgModelSelect").value;
});
$("cfgApiKey").addEventListener("input", () => { _clearApiKeyOnSave = false; });

async function safeReadJson(resp) {
  const txt = await resp.text();
  try { return JSON.parse(txt); }
  catch { return { error: `HTTP ${resp.status}: ${txt.slice(0, 140) || resp.statusText}` }; }
}

async function fetchProviderModels() {
  const box = $("probeResult");
  const zh = STATE.prefs.lang === "zh";
  const provKey = $("cfgProvider").value;
  const spec = MODEL_PROVIDERS[provKey] || MODEL_PROVIDERS.custom;
  box.hidden = false; box.className = "probe-result";
  box.textContent = zh ? "正在获取可用模型列表…" : "Fetching available models…";
  try {
    const rawKey = $("cfgApiKey").value.trim();
    const apiKeyPayload = rawKey ? rawKey : (_clearApiKeyOnSave ? "" : "__KEEP__");
    const resp = await fetch("/api/models", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        base_url: $("cfgBaseUrl").value.trim() || spec.base_url,
        api_key: apiKeyPayload,
        api_type: spec.api_type || "auto",
      }),
    });
    const out = await safeReadJson(resp);
    if (out.base_url) $("cfgBaseUrl").value = out.base_url;
    if (out.reachable && out.models && out.models.length) {
      const cur = getSelectedModelId();
      const chosen = out.models.includes(cur) ? cur : out.models[0];
      populateModelSelect(out.models, chosen);
      box.className = "probe-result ok";
      box.textContent = zh
        ? `已获取 ${out.models.length} 个模型，请在上方下拉框选择后点击“保存并连接”。`
        : `Loaded ${out.models.length} models — pick one above and click Save & Connect.`;
    } else if (out.reachable) {
      box.className = "probe-result ok";
      box.textContent = zh ? "接口已连通，请从上方推荐模型中选择或手动输入模型名。" : "Endpoint reachable — select a recommended model or enter a custom ID.";
    } else {
      box.className = "probe-result err";
      box.textContent = zh
        ? `获取失败（${out.error || "无法连接"}）— 可直接选推荐模型或检查 API Key / 网络。`
        : `Could not fetch models (${out.error || "unreachable"}) — check API key or pick a default model.`;
    }
  } catch (err) {
    box.className = "probe-result err";
    box.textContent = `Request failed: ${err.message || err}`;
  }
}

$("fetchModelsBtn").addEventListener("click", fetchProviderModels);
$("cfgApiKey").addEventListener("keydown", (e) => {
  if (e.key === "Enter") { e.preventDefault(); fetchProviderModels(); }
});

$("saveCfgBtn").addEventListener("click", async () => {
  const box = $("probeResult");
  const zh = STATE.prefs.lang === "zh";
  const provKey = $("cfgProvider").value;
  const spec = MODEL_PROVIDERS[provKey] || MODEL_PROVIDERS.custom;
  box.hidden = false; box.className = "probe-result";
  box.textContent = zh ? "正在连接并验证…" : "Connecting & verifying…";
  try {
    const rawKey = $("cfgApiKey").value.trim();
    const apiKeyPayload = rawKey ? rawKey : (_clearApiKeyOnSave ? "" : "__KEEP__");
    const chosenModel = getSelectedModelId();
    const rememberKey = $("cfgRememberKey") ? $("cfgRememberKey").checked : false;
    const resp = await fetch("/api/config", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        base_url: $("cfgBaseUrl").value.trim() || spec.base_url,
        model: chosenModel,
        api_key: apiKeyPayload,
        remember_api_key: rememberKey,
        api_type: spec.api_type || "auto",
        extra_body: $("cfgExtraBody").value.trim() || null,
      }),
    });
    const out = await safeReadJson(resp);
    if (!resp.ok || out.error) {
      box.className = "probe-result err";
      box.textContent = `Configuration error: ${out.error || resp.statusText}`;
      return;
    }
    _clearApiKeyOnSave = false;
    _hasSavedApiKey = !!out.has_api_key;
    $("cfgApiKey").value = "";
    syncProviderUi(provKey, true);
    if (out.base_url) $("cfgBaseUrl").value = out.base_url;
    const ok = out.probe && out.probe.reachable;
    if (ok && out.probe.models && out.probe.models.length) {
      populateModelSelect(out.probe.models, out.model);
    }
    box.className = "probe-result " + (ok ? "ok" : "err");
    box.textContent = ok
      ? (zh ? `已连接 · ${out.model}` : `Connected · ${out.model}`)
      : (zh ? `已保存（探活未通过：${(out.probe || {}).error || "不可达"}，如接口支持聊天仍可直接使用）` : `Saved · Probe failed (${(out.probe || {}).error || "unreachable"})`);
    updateModelPill(ok, out.model);
  } catch (err) {
    box.className = "probe-result err";
    box.textContent = `Request failed: ${err.message || err}`;
  }
});

/* ==================== INIT ==================== */
async function init() {
  applyTheme(false);
  const meta = await (await fetch("/api/meta")).json();
  STATE.meta = meta;
  meta.systems.forEach((s) => { STATE.sysMap[s.system] = s; });

  const shortVer = formatShortVersion(meta.version);
  if ($("sbVersion")) {
    $("sbVersion").textContent = shortVer;
    $("sbVersion").title = `AquaDiff-Bench v${meta.version}`;
  }
  if ($("engineStatusBadge")) $("engineStatusBadge").textContent = `v${meta.version} · Offline Ready`;
  document.title = `AquaDiff-Bench · ${shortVer}`;

  applyLayoutPrefs();
  applyI18n();
  renderSessionList();
  selectSystem("NaCl-H2O", false);
  renderPhaseChart("slmPhaseChart", "NaCl-H2O", null, false);
  await runDeterministicQuery();
  refreshConfig(true);

  const qp = new URLSearchParams(window.location.search);
  if (qp.toString()) {
    if (qp.has("theme")) { STATE.prefs.theme = qp.get("theme"); applyTheme(false); }
    if (qp.has("lang")) { STATE.prefs.lang = qp.get("lang"); applyI18n(); }
    if (qp.has("sidebar")) STATE.prefs.sidebarOpen = qp.get("sidebar") === "1";
    if (qp.has("chart")) STATE.prefs.chartOpen = qp.get("chart") === "1";
    if (qp.has("details")) STATE.prefs.detailsOpen = qp.get("details") === "1";
    if (qp.has("tab")) STATE.prefs.activeTab = qp.get("tab");
    applyLayoutPrefs();

    if (qp.has("sys") && STATE.sysMap[qp.get("sys")]) selectSystem(qp.get("sys"), false);
    if (qp.has("T")) { $("detT").value = qp.get("T"); $("detTSlider").value = qp.get("T"); }
    if (qp.has("c")) { $("detC").value = qp.get("c"); $("detCSlider").value = qp.get("c"); }
    if (qp.has("mode")) {
      STATE.chartMode = qp.get("mode");
      document.querySelectorAll("#chartModeSeg .seg-btn").forEach((b) => b.classList.toggle("active", b.dataset.cmode === STATE.chartMode));
      updateDetLegend();
    }
    if (qp.has("sys") || qp.has("T") || qp.has("c") || qp.has("mode")) {
      await runDeterministicQuery();
    }
    if (qp.has("replay")) {
      await sendSlmMessage({ replay_case: qp.get("replay") });
      if (qp.get("trace") === "1") {
        const tbtn = $("chatFeed").querySelector(".trace-inline-toggle");
        if (tbtn) tbtn.click();
      }
    }
    if (qp.has("preset")) {
      await runBatchPayload({ preset: qp.get("preset") });
    }
  }
}

init();
