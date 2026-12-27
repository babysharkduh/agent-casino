// Main ES Module orchestrating SSE stream, replay scrubber, WebAudio SFX,
// AI thinking heartbeat (500ms tick), browser human action buttons & board click play.

import { isAudioEnabled, playCardDeal, playStoneClick, playWinFanfare, setAudioEnabled } from "./audio.js";
import {
  esc,
  renderChessBoard,
  renderChineseCheckers,
  renderCivBoard,
  renderMarsBoard,
  renderMonopolyBoard,
  renderWoodBoard,
} from "./render_boards.js";
import {
  renderBackpackTable,
  renderBalatroTable,
  renderBattlegroundsTable,
  renderCardTable,
  renderGwentTable,
  renderHearthstoneTable,
  renderMahjongTable,
  renderPokemonTable,
  renderSanguoshaTable,
  renderSocialArena,
  renderTftTable,
} from "./render_cards.js";

const state = {
  events: [],
  cursor: -1,
  followLive: true,
  playing: false,
  playTimer: null,
  showThoughts: true,
  thinking: { active: false, player: "", started_at: 0 },
  thinkingTimer: null,
  humanPrompt: null,
};

const $ = (id) => document.getElementById(id);

function playEventSfx(ev) {
  if (!ev) return;
  if (ev.kind === "game_end") {
    playWinFanfare();
    return;
  }
  if (ev.kind === "action") {
    if (["gomoku", "go", "chess", "chinese_checkers", "mars", "civ"].includes(ev.game)) {
      playStoneClick();
    } else {
      playCardDeal();
    }
  }
}

function renderStage(ev) {
  if (!ev) return `<div class="empty-stage">等待对局事件流接入…</div>`;
  const st = (ev.payload && ev.payload.state) || {};
  const g = ev.game || "";
  const boardClickable = Boolean(state.humanPrompt && state.humanPrompt.active && state.humanPrompt.board_clickable);
  if (g === "gomoku" || g === "go") return renderWoodBoard(st, g, boardClickable);
  if (g === "chess") return renderChessBoard(st);
  if (g === "chinese_checkers") return renderChineseCheckers(st);
  if (g === "mars") return renderMarsBoard(st);
  if (g === "monopoly") return renderMonopolyBoard(st);
  if (g === "civ") return renderCivBoard(st);
  if (g === "mahjong") return renderMahjongTable(st);
  if (g === "balatro") return renderBalatroTable(st);
  if (g === "gwent") return renderGwentTable(st);
  if (g === "hearthstone") return renderHearthstoneTable(st);
  if (g === "pokemon") return renderPokemonTable(st);
  if (g === "sanguosha") return renderSanguoshaTable(st);
  if (g === "tft") return renderTftTable(st);
  if (g === "battlegrounds") return renderBattlegroundsTable(st);
  if (g === "backpack") return renderBackpackTable(st);
  if (["holdem", "doudizhu", "uno", "blackjack"].includes(g)) return renderCardTable(st, g);
  return renderSocialArena(st, g);
}

async function submitHumanAction(action) {
  if (!state.humanPrompt || !state.humanPrompt.active) return;
  const turnId = state.humanPrompt.turn_id;
  try {
    const res = await fetch("/api/action", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ turn_id: turnId, action }),
    });
    if (res.ok) {
      state.humanPrompt = null;
      renderHumanPanel();
    }
  } catch (_err) {
    // ignore transient network error
  }
}

function renderHumanPanel() {
  const panel = $("human-panel");
  const hp = state.humanPrompt;
  if (!hp || !hp.active) {
    panel.style.display = "none";
    return;
  }
  panel.style.display = "block";
  $("human-hdr").textContent = `🎮 轮到你行动 [${hp.player_name}] (${hp.phase})` + (hp.board_clickable ? " — 可直接点击棋盘交叉点或下方按钮" : "");
  const btns = hp.buttons || [];
  $("human-btns").innerHTML = btns
    .map((b, i) => `<button class="human-btn" data-bidx="${i}">${esc(b.label)}</button>`)
    .join("");
}

function updateThinkingPill() {
  const pill = $("thinking-pill");
  if (!state.thinking.active) {
    pill.style.display = "none";
    return;
  }
  const elapsed = Math.max(0, (Date.now() - (state.thinking.started_at || Date.now())) / 1000);
  pill.style.display = "inline-flex";
  pill.textContent = `🧠 ${state.thinking.player} 思考中… ${elapsed.toFixed(1)}s`;
}

function setThinking(info) {
  state.thinking = {
    active: Boolean(info && info.active),
    player: (info && info.player) || "",
    started_at: (info && info.started_at) || Date.now(),
  };
  if (state.thinkingTimer) {
    clearInterval(state.thinkingTimer);
    state.thinkingTimer = null;
  }
  if (state.thinking.active) {
    updateThinkingPill();
    state.thinkingTimer = setInterval(updateThinkingPill, 500);
  } else {
    updateThinkingPill();
  }
}

function renderInterviewPanel() {
  const box = $("interview-panel");
  const ivEv = [...state.events].reverse().find((e) => e.kind === "interview");
  if (!ivEv || !ivEv.payload || !Array.isArray(ivEv.payload.interviews) || !ivEv.payload.interviews.length) {
    box.style.display = "none";
    return;
  }
  box.style.display = "block";
  box.innerHTML =
    `<div class="interview-title">🎤 赛后采访</div>` +
    ivEv.payload.interviews
      .map((it) => `<div class="interview-item"><b>${esc(it.player)}</b>（${esc(it.role)}）：「${esc(it.quote)}」</div>`)
      .join("");
}

function render() {
  const total = state.events.length;
  const idx = total ? Math.max(0, Math.min(state.cursor, total - 1)) : -1;
  const ev = idx >= 0 ? state.events[idx] : null;

  $("frame-slider").max = Math.max(0, total - 1);
  $("frame-slider").value = Math.max(0, idx);
  $("frame-label").textContent = total ? `${idx + 1} / ${total}` : "0 / 0";
  $("status-bar").textContent =
    (ev && ev.payload && (ev.payload.status || (ev.payload.state && ev.payload.state.status) || ev.payload.summary || ev.payload.message)) || "就绪";

  $("stage").innerHTML = renderStage(ev);
  renderHumanPanel();
  renderInterviewPanel();

  const thoughtBox = $("thought-spotlight");
  if (state.showThoughts && ev && ev.thought) {
    thoughtBox.style.display = "block";
    thoughtBox.innerHTML = `<span class="thought-tag">💭 ${esc(ev.actor || "AI")} 内心 OS</span><span>${esc(ev.thought)}</span>`;
  } else {
    thoughtBox.style.display = "none";
  }

  const slice = state.events.slice(0, idx + 1).slice(-45).reverse();
  $("log-list").innerHTML = slice.map((item) => {
    const msg = (item.payload && (item.payload.message || item.payload.summary || item.payload.title)) || item.kind;
    const th = state.showThoughts && item.thought ? `<div class="log-thought">💭 ${esc(item.thought)}</div>` : "";
    return (
      `<div class="log-item${item.seq === (ev && ev.seq) ? " log-cur" : ""}" data-idx="${item.seq - 1}">` +
      `<span class="log-seq">#${item.seq}</span>` +
      (item.actor ? `<b class="log-actor">${esc(item.actor)}</b> ` : "") +
      `<span>${esc(msg)}</span>${th}</div>`
    );
  }).join("");
}

function pushEvent(ev) {
  if (state.events.some((e) => e.seq === ev.seq)) return;
  state.events.push(ev);
  if (state.followLive) {
    state.cursor = state.events.length - 1;
    playEventSfx(ev);
  }
  render();
}

function togglePlay() {
  state.playing = !state.playing;
  $("btn-play").textContent = state.playing ? "⏸ 暂停" : "▶ 自动回放";
  if (state.playing) {
    state.followLive = false;
    if (state.cursor >= state.events.length - 1) state.cursor = 0;
    state.playTimer = setInterval(() => {
      if (state.cursor < state.events.length - 1) {
        state.cursor += 1;
        render();
      } else {
        togglePlay();
      }
    }, 650);
  } else if (state.playTimer) {
    clearInterval(state.playTimer);
    state.playTimer = null;
  }
}

function bindControls() {
  $("frame-slider").addEventListener("input", (e) => {
    state.followLive = false;
    state.cursor = Number(e.target.value);
    render();
  });
  $("btn-prev").addEventListener("click", () => {
    state.followLive = false;
    state.cursor = Math.max(0, state.cursor - 1);
    render();
  });
  $("btn-next").addEventListener("click", () => {
    state.followLive = false;
    state.cursor = Math.min(state.events.length - 1, state.cursor + 1);
    render();
  });
  $("btn-latest").addEventListener("click", () => {
    state.followLive = true;
    state.cursor = state.events.length - 1;
    render();
  });
  $("btn-play").addEventListener("click", togglePlay);
  $("btn-sound").addEventListener("click", () => {
    const nxt = !isAudioEnabled();
    setAudioEnabled(nxt);
    $("btn-sound").textContent = nxt ? "🔊 音效开" : "🔇 音效关";
  });
  $("toggle-thoughts").addEventListener("change", (e) => {
    state.showThoughts = e.target.checked;
    render();
  });
  $("log-list").addEventListener("click", (e) => {
    const row = e.target.closest(".log-item");
    if (!row) return;
    state.followLive = false;
    state.cursor = Number(row.dataset.idx);
    render();
  });
  $("human-btns").addEventListener("click", (e) => {
    const btn = e.target.closest(".human-btn");
    if (!btn || !state.humanPrompt) return;
    const item = state.humanPrompt.buttons[Number(btn.dataset.bidx)];
    if (item && item.action) {
      submitHumanAction(item.action);
    }
  });
  $("stage").addEventListener("click", (e) => {
    const hit = e.target.closest(".board-hit");
    if (!hit || !state.humanPrompt || !state.humanPrompt.active) return;
    const coord = hit.getAttribute("data-coord");
    if (!coord) return;
    const act = state.humanPrompt.game === "go" ? { action: "play", coord } : { coord };
    submitHumanAction(act);
  });
}

async function boot() {
  bindControls();
  try {
    const [evRes, stRes] = await Promise.all([fetch("/api/events"), fetch("/state")]);
    const list = await evRes.json();
    const snap = await stRes.json();
    state.events = list;
    state.cursor = list.length - 1;
    if (snap.thinking) setThinking(snap.thinking);
    if (snap.human_prompt) state.humanPrompt = snap.human_prompt;
    render();
  } catch (_err) {
    render();
  }

  const es = new EventSource("/events");
  es.onopen = () => {
    $("conn-badge").textContent = "LIVE SSE";
    $("conn-badge").className = "badge-live";
  };
  es.onmessage = (msg) => {
    try {
      pushEvent(JSON.parse(msg.data));
    } catch (_e) {
      // ignore keepalive
    }
  };
  es.addEventListener("thinking", (msg) => {
    try {
      setThinking(JSON.parse(msg.data));
    } catch (_e) {
      // ignore
    }
  });
  es.addEventListener("human_prompt", (msg) => {
    try {
      state.humanPrompt = JSON.parse(msg.data);
      render();
    } catch (_e) {
      // ignore
    }
  });
  es.onerror = () => {
    $("conn-badge").textContent = "REPLAY";
    $("conn-badge").className = "badge-replay";
  };
}

window.addEventListener("DOMContentLoaded", boot);
