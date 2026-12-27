// Modular card, tile, and arena renderers:
// 4-Corner Playing Cards, WSOP Equity Bars, Ivory+Jade Vector Mahjong (Xuezhan badges),
// UNO, Blackjack, Balatro, Gwent, Hearthstone, Pokemon EX, Sanguosha (crimson-gold + magatama HP), Social arenas.

import { esc } from "./render_boards.js";

// ==================== 1. Authentic 3D Ivory + Jade Vector SVG Mahjong Tile ====================
const CN_NUMS = ["", "一", "二", "三", "四", "五", "六", "七", "八", "九"];
const WIND_CH = { E: "東", S: "南", W: "西", N: "北" };

function renderCirclePip(cx, cy, r, color) {
  return (
    `<circle cx="${cx}" cy="${cy}" r="${r}" fill="${color}" stroke="#1f2937" stroke-width="0.65"/>` +
    `<circle cx="${cx}" cy="${cy}" r="${(r * 0.62).toFixed(2)}" fill="none" stroke="#fffdf5" stroke-width="0.95" stroke-dasharray="1.8,1.1"/>` +
    `<circle cx="${cx}" cy="${cy}" r="${(r * 0.28).toFixed(2)}" fill="#fffdf5"/>`
  );
}

function renderBamboo(x, y, w, h, color, angle = 0) {
  const tf = angle ? ` transform="rotate(${angle} ${x} ${y})"` : "";
  const rx = w / 2;
  return (
    `<g${tf}>` +
    `<rect x="${(x - rx).toFixed(1)}" y="${(y - h / 2).toFixed(1)}" width="${w}" height="${h}" rx="${(rx * 0.72).toFixed(1)}" fill="${color}" stroke="#0f3d23" stroke-width="0.55"/>` +
    `<line x1="${(x - rx).toFixed(1)}" y1="${y}" x2="${(x + rx).toFixed(1)}" y2="${y}" stroke="#fffdf5" stroke-width="1.15"/>` +
    `<circle cx="${x}" cy="${(y - h * 0.28).toFixed(1)}" r="${(rx * 0.34).toFixed(1)}" fill="#fffdf5" opacity="0.7"/>` +
    `<circle cx="${x}" cy="${(y + h * 0.28).toFixed(1)}" r="${(rx * 0.34).toFixed(1)}" fill="#fffdf5" opacity="0.7"/>` +
    `</g>`
  );
}

function renderMahjongFace(code) {
  if (/^[1-9]m$/.test(code)) {
    const n = Number(code[0]);
    return (
      `<text x="20" y="21" text-anchor="middle" font-size="16" font-weight="900" fill="#18181b" font-family="'Songti SC','STKaiti',serif">${CN_NUMS[n]}</text>` +
      `<text x="20" y="42" text-anchor="middle" font-size="18.5" font-weight="900" fill="#c81e1e" font-family="'Songti SC','STKaiti',serif">萬</text>`
    );
  }
  if (/^[1-9]p$/.test(code)) {
    const n = Number(code[0]);
    const R = "#dc2626";
    const G = "#15803d";
    const B = "#1d4ed8";
    if (n === 1) {
      let petals = "";
      for (let i = 0; i < 8; i++) {
        const a = (i * Math.PI) / 4;
        petals += `<circle cx="${(20 + Math.cos(a) * 8.4).toFixed(1)}" cy="${(26 + Math.sin(a) * 8.4).toFixed(1)}" r="2.3" fill="${i % 2 === 0 ? G : B}"/>`;
      }
      return (
        `<circle cx="20" cy="26" r="13.2" fill="#fef3c7" stroke="${G}" stroke-width="1.9"/>` +
        `<circle cx="20" cy="26" r="10.4" fill="none" stroke="${B}" stroke-width="1" stroke-dasharray="2,1.5"/>` +
        petals +
        `<circle cx="20" cy="26" r="4.8" fill="${R}" stroke="#7f1d1d" stroke-width="0.9"/>` +
        `<circle cx="20" cy="26" r="1.9" fill="#fef9c3"/>`
      );
    }
    const layouts = {
      2: [[20, 15, G], [20, 37, B]],
      3: [[12, 13, B], [20, 26, R], [28, 39, G]],
      4: [[13, 15, B], [27, 15, G], [13, 37, G], [27, 37, B]],
      5: [[12, 14, B], [28, 14, G], [20, 26, R], [12, 38, G], [28, 38, B]],
      6: [[13, 13, G], [27, 13, G], [13, 27, R], [27, 27, R], [13, 39, R], [27, 39, R]],
      7: [[11, 11, G], [20, 14, G], [29, 17, G], [13, 29, R], [27, 29, R], [13, 40, R], [27, 40, R]],
      8: [[13, 11, B], [27, 11, B], [13, 21, B], [27, 21, B], [13, 31, B], [27, 31, B], [13, 41, B], [27, 41, B]],
      9: [[11, 13, B], [20, 13, B], [29, 13, B], [11, 26, R], [20, 26, R], [29, 26, R], [11, 39, G], [20, 39, G], [29, 39, G]],
    };
    const r = n <= 4 ? 5.6 : (n <= 6 ? 4.8 : 4.1);
    return (layouts[n] || []).map(([x, y, c]) => renderCirclePip(x, y, r, c)).join("");
  }
  if (/^[1-9]s$/.test(code)) {
    const n = Number(code[0]);
    const R = "#dc2626";
    const G = "#15803d";
    const B = "#1d4ed8";
    if (n === 1) {
      return (
        `<g><ellipse cx="21" cy="29" rx="8.6" ry="6.2" fill="${G}" stroke="#14532d" stroke-width="0.8"/>` +
        `<circle cx="15" cy="19" r="5.1" fill="${G}" stroke="#14532d" stroke-width="0.8"/>` +
        `<polygon points="10,18 6,20 10,21.5" fill="${R}"/><circle cx="14" cy="18" r="1.2" fill="#fcf9ef"/>` +
        `<path d="M18,27 Q25,22 30,27 Q26,33 19,32 Z" fill="${R}"/>` +
        `<path d="M27,32 L33,40 L24,36 Z" fill="${B}"/>` +
        `<path d="M18,35 L16,43 M22,35 L24,43" stroke="#92400e" stroke-width="1.3" stroke-linecap="round"/></g>`
      );
    }
    if (n === 8) {
      return (
        renderBamboo(10, 14, 4, 14, G) + renderBamboo(30, 14, 4, 14, G) +
        renderBamboo(16, 16, 3.8, 15, B, 32) + renderBamboo(24, 16, 3.8, 15, B, -32) +
        renderBamboo(10, 38, 4, 14, G) + renderBamboo(30, 38, 4, 14, G) +
        renderBamboo(16, 36, 3.8, 15, R, -32) + renderBamboo(24, 36, 3.8, 15, R, 32)
      );
    }
    const layouts = {
      2: [[20, 15, B, 15], [20, 37, G, 15]],
      3: [[20, 14, B, 14], [13, 36, G, 15], [27, 36, G, 15]],
      4: [[13, 15, B, 15], [27, 15, G, 15], [13, 37, G, 15], [27, 37, B, 15]],
      5: [[11, 15, G, 14], [29, 15, B, 14], [20, 26, R, 14], [11, 37, B, 14], [29, 37, G, 14]],
      6: [[12, 15, G, 14], [20, 15, G, 14], [28, 15, G, 14], [12, 37, B, 14], [20, 37, B, 14], [28, 37, B, 14]],
      7: [[20, 11, R, 11], [12, 24, G, 11], [20, 24, G, 11], [28, 24, G, 11], [12, 39, B, 11], [20, 39, B, 11], [28, 39, B, 11]],
      9: [[11, 12, G, 11], [20, 12, R, 11], [29, 12, B, 11], [11, 26, G, 11], [20, 26, R, 11], [29, 26, B, 11], [11, 40, G, 11], [20, 40, R, 11], [29, 40, B, 11]],
    };
    return (layouts[n] || []).map(([x, y, c, h]) => renderBamboo(x, y, 4.4, h, c)).join("");
  }
  if (WIND_CH[code]) return `<text x="20" y="34" text-anchor="middle" font-size="24" font-weight="900" fill="#18181b" font-family="'Songti SC','STKaiti',serif">${WIND_CH[code]}</text>`;
  if (code === "C") return `<text x="20" y="35" text-anchor="middle" font-size="26" font-weight="900" fill="#dc2626" font-family="'Songti SC','STKaiti',serif">中</text>`;
  if (code === "F") return `<text x="20" y="35" text-anchor="middle" font-size="25" font-weight="900" fill="#15803d" font-family="'Songti SC','STKaiti',serif">發</text>`;
  if (code === "B") return `<rect x="7" y="7" width="26" height="38" rx="3" fill="none" stroke="#1d4ed8" stroke-width="2.2"/><rect x="10.5" y="10.5" width="19" height="31" rx="2" fill="none" stroke="#1d4ed8" stroke-width="1.1" stroke-dasharray="2,1"/>`;
  return `<text x="20" y="32" text-anchor="middle" font-size="13" fill="#18181b">${esc(code)}</text>`;
}

export function renderMahjongTileSVG(code, size = "md", highlight = false) {
  const dims = { sm: [32, 45], md: [42, 58], lg: [50, 68] }[size] || [42, 58];
  const [w, h] = dims;
  if (code === "BACK") {
    return (
      `<svg class="mj-tile" width="${w}" height="${h}" viewBox="0 0 46 62">` +
      `<rect x="4" y="6" width="38" height="53" rx="6.5" fill="#064e3b"/>` +
      `<rect x="2" y="3" width="38" height="53" rx="6.5" fill="#047857"/>` +
      `<rect x="1" y="1" width="38" height="52" rx="6" fill="#10b981" stroke="#065f46" stroke-width="1.4"/>` +
      `<rect x="4.5" y="4.5" width="31" height="45" rx="4" fill="none" stroke="#a7f3d0" stroke-width="1.1"/>` +
      `<path d="M20,11 L29,27 L20,43 L11,27 Z" fill="none" stroke="#d1fae5" stroke-width="1.2"/>` +
      `<circle cx="20" cy="27" r="4.2" fill="#ecfdf5" opacity="0.72"/></svg>`
    );
  }
  const stroke = highlight ? "#f59e0b" : "#cfc3a4";
  const sw = highlight ? "2.4" : "1.1";
  return (
    `<svg class="mj-tile${highlight ? " mj-hi" : ""}" width="${w}" height="${h}" viewBox="0 0 46 62">` +
    `<rect x="4.5" y="6.5" width="38" height="52.5" rx="6.5" fill="#065f46"/>` +
    `<rect x="3" y="4.5" width="38" height="52" rx="6.2" fill="#0d9488"/>` +
    `<rect x="1.8" y="2.6" width="38" height="51.5" rx="6" fill="#dfd5bc"/>` +
    `<rect x="1" y="1" width="38" height="51" rx="5.5" fill="#fbf7eb" stroke="${stroke}" stroke-width="${sw}"/>` +
    `<rect x="2.4" y="2.2" width="35.2" height="16" rx="4" fill="#ffffff" opacity="0.6"/>` +
    renderMahjongFace(code) + `</svg>`
  );
}

export function renderMahjongTable(st) {
  const players = st.players || [];
  const lastD = st.last_discard || {};
  const modeBadge = st.mode === "xuezhan" ? `<span class="pill-fire">🔥血战到底</span>` : `<span class="meta-pill">标准局</span>`;
  const seatsHtml = players.map((p) => {
    const active = p.name === st.current_player && !p.hu_done;
    const huTag = p.hu_done ? `<span class="pill-gold">🎉已胡</span>` : "";
    const handSvg = (p.hand || []).map((t) => renderMahjongTileSVG(t, "md")).join("");
    const meldsHtml = (p.melds || []).map((m) =>
      `<span class="meld-grp"><small>${esc(m.type)}</small>${(m.tiles || []).map((t) => renderMahjongTileSVG(t, "sm")).join("")}</span>`
    ).join("");
    const discSvg = (p.discards || []).map((t, idx) =>
      renderMahjongTileSVG(t, "sm", lastD.player === p.name && idx === p.discards.length - 1)
    ).join("");
    const waitHtml = (p.waiting && p.waiting.length)
      ? `<div class="wait-row"><span class="pill-gold">🔔 听牌</span>${p.waiting.map((t) => renderMahjongTileSVG(t, "sm")).join("")}</div>`
      : "";
    return (
      `<div class="mj-seat${active ? " active-seat" : ""}">` +
      `<div class="seat-hdr"><span class="seat-name"><span class="wind-badge">${esc(p.wind || "")}</span><b>${esc(p.name)}</b>${huTag}</span><span class="pill-dim">${p.hand_count}张 · ${p.score ?? 0}分</span></div>` +
      `<div class="mj-hand">${handSvg}</div>` +
      (meldsHtml ? `<div class="mj-melds"><small class="dim">副露</small>${meldsHtml}</div>` : "") +
      waitHtml +
      `<div class="mj-river"><small class="dim">牌河</small>${discSvg || "<span class='dim'>暂无</span>"}</div></div>`
    );
  }).join("");

  const winBanner = st.win_info
    ? `<div class="win-banner">🀄 <b>${esc(st.win_info.winner)}</b> ${esc(st.win_info.type)} ${renderMahjongTileSVG(st.win_info.tile, "sm", true)} · <b>${st.win_info.fan} 番</b>（${esc((st.win_info.patterns || []).join(" + "))}）</div>`
    : "";

  return (
    `<div class="felt-table mj-table">` +
    `<div class="meta-strip">${modeBadge}<span class="meta-pill">🧱 牌墙余牌 <b>${st.wall_remaining ?? "?"}</b></span><span class="meta-pill">当前行动 <b>${esc(st.current_player || "—")}</b></span></div>` +
    winBanner + `<div class="mj-grid">${seatsHtml}</div></div>`
  );
}

// ==================== 2. 4-Corner Physical Playing Cards & UNO ====================
function parsePlayingCard(card) {
  if (card === "SJ") return { joker: "small", rank: "JOKER", suit: "★", red: false };
  if (card === "BJ") return { joker: "big", rank: "JOKER", suit: "👑", red: true };
  const suits = ["♠", "♥", "♣", "♦"];
  if (suits.includes(card[0])) {
    const suit = card[0];
    return { joker: null, rank: card.slice(1), suit, red: suit === "♥" || suit === "♦" };
  }
  const last = card[card.length - 1];
  if (suits.includes(last)) {
    return { joker: null, rank: card.slice(0, -1).replace("T", "10"), suit: last, red: last === "♥" || last === "♦" };
  }
  return { joker: null, rank: card, suit: "", red: false };
}

export function renderCardPill(card, kind = "poker", size = "md") {
  const szCls = size === "lg" ? " pcard-lg" : (size === "sm" ? " pcard-sm" : "");
  if (card === "🂠" || card === "UNO") {
    if (kind === "uno") return `<span class="uno-card uno-back${szCls}"><span class="uno-oval uno-oval-red"><span class="uno-logo">UNO</span></span></span>`;
    return `<span class="pcard pcard-back${szCls}"><span class="pcard-back-inner"></span></span>`;
  }
  if (kind === "uno") {
    const m = card.match(/^([RYGB])-(.+)$/);
    const colMap = { R: "#dc2626", Y: "#eab308", G: "#16a34a", B: "#2563eb" };
    const bg = m ? colMap[m[1]] : "#181825";
    const symMap = { Skip: "⊘", Reverse: "⇄", Draw2: "+2", Wild: "✦", Wild4: "+4" };
    const sym = symMap[m ? m[2] : card] || (m ? m[2] : card);
    return (
      `<span class="uno-card${szCls}" style="background:${bg}">` +
      `<span class="uno-corner uno-tl">${esc(sym)}</span>` +
      `<span class="uno-oval">${!m ? `<span class="uno-wild-ring"></span>` : ""}<span class="uno-center" style="color:${m ? bg : "#111827"}">${esc(sym)}</span></span>` +
      `<span class="uno-corner uno-br">${esc(sym)}</span></span>`
    );
  }
  const info = parsePlayingCard(card);
  if (info.joker) {
    const isBig = info.joker === "big";
    return (
      `<span class="pcard ${isBig ? "pcard-red" : "pcard-blk"}${szCls}">` +
      `<span class="pcard-idx pcard-tl"><b>${isBig ? "大" : "小"}</b><i>王</i></span>` +
      `<span class="pcard-center pcard-joker-art">${isBig ? "👑" : "🃏"}<small>JOKER</small></span>` +
      `<span class="pcard-idx pcard-br"><b>${isBig ? "大" : "小"}</b><i>王</i></span></span>`
    );
  }
  const colCls = info.red ? "pcard-red" : "pcard-blk";
  const courtGlyphs = { K: "♚", Q: "♛", J: "♞" };
  const centerHtml = courtGlyphs[info.rank]
    ? `<span class="pcard-court"><span class="court-fig">${courtGlyphs[info.rank]}</span><span class="court-suit">${esc(info.suit)}</span></span>`
    : `<span class="pcard-bigsuit${info.rank === "A" ? " pcard-ace" : ""}">${esc(info.suit)}</span>`;
  // 4-corner suit indices (TL, TR, BL, BR)
  return (
    `<span class="pcard ${colCls}${szCls}" title="${esc(card)}">` +
    `<span class="pcard-idx pcard-tl"><b>${esc(info.rank)}</b><i>${esc(info.suit)}</i></span>` +
    `<span class="pcard-idx pcard-tr"><b>${esc(info.rank)}</b><i>${esc(info.suit)}</i></span>` +
    `<span class="pcard-center">${centerHtml}</span>` +
    `<span class="pcard-idx pcard-bl"><b>${esc(info.rank)}</b><i>${esc(info.suit)}</i></span>` +
    `<span class="pcard-idx pcard-br"><b>${esc(info.rank)}</b><i>${esc(info.suit)}</i></span></span>`
  );
}

// ==================== 3. Poker (4 Variants + WSOP Equity Bars) / Doudizhu / UNO / Blackjack ====================
export function renderCardTable(st, game) {
  if (game === "holdem") {
    const board = (st.board || []).map((c) => renderCardPill(c, "poker", "lg")).join("") || "<span class='dim'>等待翻牌 / 无公共牌</span>";
    const pots = (st.side_pots || []).map((p, i) => `<span class="pot-chip">${i === 0 ? "主池" : `边池${i}`}: ${p.amount}</span>`).join("");
    const folded = new Set(st.folded || []);
    const equities = st.equities || {};
    const blinds = st.blinds ? `${st.blinds[0]}/${st.blinds[1]}` : "10/20";
    const playersHtml = Object.entries(st.stacks || {}).map(([nm, chips]) => {
      const cards = (st.holes && st.holes[nm] ? st.holes[nm] : []).map((c) => renderCardPill(c, "poker", "md")).join("");
      const badges = [
        nm === st.dealer ? `<span class="dealer-btn">D</span>` : "",
        nm === st.sb ? `<span class="pill-dim">SB</span>` : "",
        nm === st.bb ? `<span class="pill-dim">BB</span>` : "",
        folded.has(nm) ? `<span class="pill-red">弃牌</span>` : "",
      ].filter(Boolean).join("");
      const eqVal = equities[nm];
      const eqHtml = eqVal !== undefined
        ? `<div class="eq-bar-wrap"><div class="eq-label"><span>WSOP 实时胜率</span><span>${eqVal}%</span></div><div class="eq-bar-bg"><div class="eq-bar-fill" style="width:${Math.min(100, eqVal)}%"></div></div></div>`
        : "";
      return (
        `<div class="felt-seat${nm === st.current_player ? " active-seat" : ""}${folded.has(nm) ? " folded" : ""}">` +
        `<div class="seat-hdr"><span class="seat-name"><b>${esc(nm)}</b>${badges}</span><span class="chip-stack">🪙 ${chips}</span></div>` +
        `<div class="card-row">${cards}</div>${eqHtml}</div>`
      );
    }).join("");
    return (
      `<div class="felt-table poker-table">` +
      `<div class="meta-strip"><span class="pill-gold">${esc((st.variant || "nlh").toUpperCase())}</span><span class="meta-pill">第 <b>${st.hand_no || 1}</b> 手</span><span class="meta-pill">盲注 <b>${blinds}</b></span><span class="pot-chip">🏆 底池 ${st.pot || 0}</span>${pots}</div>` +
      `<div class="community-box"><div class="felt-watermark">WSOP ARENA · ${esc((st.variant || "nlh").toUpperCase())}</div><div class="card-row">${board}</div></div>` +
      `<div class="seat-grid">${playersHtml}</div></div>`
    );
  }

  if (game === "doudizhu") {
    const kitty = (st.kitty || []).map((c) => renderCardPill(c, "poker", "sm")).join("");
    const lp = st.last_play || {};
    const lastCards = (lp.cards || []).map((c) => renderCardPill(c, "poker", "lg")).join("") || "<span class='dim'>自由出牌</span>";
    const seatsHtml = Object.entries(st.hands || {}).map(([nm, cards]) => {
      const isLL = nm === st.landlord;
      return `<div class="felt-seat${nm === st.current_player ? " active-seat" : ""}"><div class="seat-hdr"><span class="seat-name"><b>${esc(nm)}</b><span class="${isLL ? "pill-gold" : "pill-dim"}">${isLL ? "👑 地主" : "农民"}</span></span><span class="pill-dim">${cards.length} 张</span></div><div class="card-row card-fan">${cards.map((c) => renderCardPill(c, "poker", "sm")).join("")}</div></div>`;
    }).join("");
    return (
      `<div class="felt-table"><div class="meta-strip"><span class="meta-pill">底分 <b>${st.base_bid || 1}</b></span><span class="pot-chip">⚡ 倍率 ${st.multiplier || 1}x</span><span class="meta-pill">💣 炸弹 <b>${st.bombs || 0}</b></span><span class="kitty-tray"><small>底牌</small>${kitty}</span></div>` +
      `<div class="community-box"><small class="dim">桌面最新出牌 · ${esc(lp.player || "—")} ${esc(lp.type || "")}</small><div class="card-row">${lastCards}</div></div><div class="seat-grid">${seatsHtml}</div></div>`
    );
  }

  if (game === "uno") {
    const colNames = { R: "红", Y: "黄", G: "绿", B: "蓝" };
    const colHex = { R: "#ef4444", Y: "#eab308", G: "#22c55e", B: "#3b82f6" };
    const seatsHtml = Object.entries(st.hands || {}).map(([nm, cards]) =>
      `<div class="felt-seat${nm === st.current_player ? " active-seat" : ""}"><div class="seat-hdr"><b>${esc(nm)}</b><span class="pill-dim">${cards.length} 张${cards.length === 1 ? " 🔥UNO!" : ""}</span></div><div class="card-row">${cards.map((c) => renderCardPill(c, "uno", "sm")).join("")}</div></div>`
    ).join("");
    return `<div class="felt-table"><div class="meta-strip"><span class="meta-pill">方向 <b>${esc(st.direction || "")}</b></span><span class="meta-pill">当前色 <i class="dot" style="background:${colHex[st.active_color] || "#fff"}"></i><b>${colNames[st.active_color] || st.active_color}</b></span><span class="meta-pill">牌堆余 <b>${st.deck_remaining ?? "?"}</b></span></div><div class="community-box"><small class="dim">桌面顶牌</small><div class="card-row">${renderCardPill(st.top_card || "", "uno", "lg")}</div></div><div class="seat-grid">${seatsHtml}</div></div>`;
  }

  const dCards = (st.dealer || []).map((c) => renderCardPill(c, "poker", "lg")).join("");
  const seatsHtml = Object.entries(st.hands || {}).map(([nm, info]) =>
    `<div class="felt-seat${nm === st.current_player ? " active-seat" : ""}"><div class="seat-hdr"><b>${esc(nm)}</b><span class="pill-gold">${info.total} 点</span><span class="chip-stack">🪙 ${st.bankrolls ? st.bankrolls[nm] : ""}</span></div><div class="card-row">${(info.cards || []).map((c) => renderCardPill(c, "poker", "md")).join("")}</div></div>`
  ).join("");
  return `<div class="felt-table poker-table"><div class="meta-strip"><span class="meta-pill">第 <b>${st.hand_no || 1}</b> 手</span><span class="pot-chip">BLACKJACK PAYS 3 TO 2</span></div><div class="community-box"><small class="dim">庄家 (${st.dealer_total ?? 0} 点)</small><div class="card-row">${dCards}</div></div><div class="seat-grid">${seatsHtml}</div></div>`;
}

// ==================== 4. Balatro / Gwent / Hearthstone / Pokemon / Sanguosha / Social ====================
export function renderBalatroTable(st) {
  const cards = Object.entries(st.players || {}).map(([nm, p]) => {
    const jks = (p.jokers || []).map((j) => `<span class="pill-gold" title="${esc(j.desc)}">🃏 ${esc(j.name)}</span>`).join(" ");
    const combo = p.last_combo
      ? `<div class="pot-chip" style="margin:6px 0">${esc(p.last_combo.hand)} · ${p.last_combo.chips} × ${p.last_combo.mult} = ${p.last_combo.score}</div>`
      : "";
    return (
      `<div class="felt-seat${nm === st.current_player ? " active-seat" : ""}">` +
      `<div class="seat-hdr"><b>${esc(nm)}</b><span class="chip-stack">总分 ${p.total_score} · $${p.gold}</span></div>` +
      `<div class="dim">本关 ${p.ante_score}/${st.blind_target || 220} · 余牌 ${p.hands_left} · 弃牌 ${p.discards_left}</div>` +
      `<div style="margin-top:5px;display:flex;gap:4px;flex-wrap:wrap">${jks || "<span class='dim'>暂无小丑</span>"}</div>${combo}` +
      `<div class="card-row card-fan">${(p.hand || []).map((c) => renderCardPill(c, "poker", "sm")).join("")}</div></div>`
    );
  }).join("");
  return `<div class="felt-table social-table"><div class="meta-strip"><span class="pill-fire">🃏 Balatro 第 ${st.ante || 1}/${st.total_antes || 2} 关</span><span class="pot-chip">目标盲注 ${st.blind_target || 220}</span></div><div class="seat-grid">${cards}</div></div>`;
}

export function renderGwentTable(st) {
  const w = st.weather || {};
  const wTags = [w.melee ? "❄️冰霜" : "", w.ranged ? "🌫️浓雾" : "", w.siege ? "🌧️暴雨" : ""].filter(Boolean).join(" ") || "☀️ 晴朗";
  const rowsHtml = (st.players || []).map((p) => {
    const rowBlocks = ["melee", "ranged", "siege"].map((rk) => {
      const r = (p.rows && p.rows[rk]) || { power: 0, cards: [] };
      const rZh = { melee: "⚔️近战", ranged: "🏹远程", siege: "💣攻城" }[rk];
      const cs = (r.cards || []).map((c) => `<span class="${c.hero ? "pill-gold" : "pill-dim"}">${esc(c.name)}(${c.power})</span>`).join("");
      return `<div class="gwent-row"><b>${rZh} [${r.power}]${r.horn ? "📯" : ""}</b> ${cs || "<span class='dim'>空</span>"}</div>`;
    }).join("");
    return `<div class="felt-seat${p.name === st.current_player ? " active-seat" : ""}"><div class="seat-hdr"><b>${esc(p.name)} ${"💎".repeat(p.gems || 0)}</b><span class="pot-chip">总战力 ${p.total}</span></div>${rowBlocks}</div>`;
  }).join("");
  return `<div class="felt-table"><div class="meta-strip"><span class="pill-gold">昆特牌 第 ${st.round || 1} 小局</span><span class="meta-pill">天气：${wTags}</span></div><div class="seat-grid">${rowsHtml}</div></div>`;
}

export function renderHearthstoneTable(st) {
  const blocks = (st.players || []).map((p) => {
    const minions = (p.board || []).map((m) =>
      `<span class="minion-chip${m.taunt ? " minion-taunt" : ""}">${m.taunt ? "🛡️" : ""}${m.shield ? "✨" : ""}<b>${esc(m.name)}</b> ${m.atk}/${m.hp}</span>`
    ).join("");
    return (
      `<div class="felt-seat${p.name === st.current_player ? " active-seat" : ""}">` +
      `<div class="seat-hdr"><b>${esc(p.name)} (${esc(p.class)})</b><span class="pill-red">❤️ ${p.hp}${p.armor ? ` +🛡️${p.armor}` : ""}</span><span class="pill-dim">💎 ${p.mana}/${p.max_mana}</span></div>` +
      `<div class="dim">技能：${esc(p.power)} · 手牌 ${p.hand_count} · 牌库 ${p.deck_count}</div>` +
      `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px">${minions || "<span class='dim'>场上无随从</span>"}</div></div>`
    );
  }).join("");
  return `<div class="felt-table social-table"><div class="meta-strip"><span class="pill-gold">🔥 迷你炉石传说 · 第 ${st.turn || 1} 回合</span></div><div class="seat-grid">${blocks}</div></div>`;
}

export function renderPokemonTable(st) {
  const blocks = (st.players || []).map((p) => {
    const act = p.active;
    const actHtml = act
      ? `<div class="community-box" style="margin:8px 0"><b>${esc(act.name)}${act.ex ? " ⭐EX" : ""}</b> · ❤️ ${act.hp}/${act.max_hp} · ⚡ ${act.energy}/${act.cost}</div>`
      : `<div class="dim">无战斗宝可梦</div>`;
    const bench = (p.bench || []).map((b) => `<span class="pill-dim">${esc(b.name)}(${b.hp}HP ⚡${b.energy})</span>`).join(" ");
    return (
      `<div class="felt-seat${p.name === st.current_player ? " active-seat" : ""}">` +
      `<div class="seat-hdr"><b>${esc(p.name)}</b><span class="pill-gold">🏆 奖赏 ${p.points}/3</span></div>` +
      `<div class="dim">${esc(p.deck_title)}</div>${actHtml}` +
      `<div style="display:flex;gap:5px;flex-wrap:wrap">备战：${bench || "<span class='dim'>空</span>"}</div></div>`
    );
  }).join("");
  return `<div class="felt-table"><div class="meta-strip"><span class="pill-gold">⚡ PTCG Pocket · 第 ${st.turn || 1} 回合</span></div><div class="seat-grid">${blocks}</div></div>`;
}

export function renderSanguoshaTable(st) {
  const cards = (st.players || []).map((p) => {
    const active = p.name === st.current_player && p.alive;
    const full = Math.max(0, p.hp || 0);
    const empty = Math.max(0, (p.max_hp || 4) - full);
    const magatama = `<span class="magatama" style="color:#4ade80">${"●".repeat(full)}</span><span class="magatama" style="color:#475569">${"○".repeat(empty)}</span>`;
    const eq = Object.values(p.equip || {}).filter(Boolean).map((e) => `<span class="pill-gold">🛡️${esc(e)}</span>`).join(" ");
    const del = (p.delayed || []).map((d) => `<span class="pill-red">🎵${esc(d)}</span>`).join(" ");
    const roleCls = p.role === "主公" ? "pill-gold" : (p.role === "反贼" ? "pill-red" : "pill-dim");
    const handHtml = (p.hand || []).slice(0, 10).map((c) => `<span class="pill-dim">${esc(c)}</span>`).join(" ");
    return (
      `<div class="sgs-seat${active ? " active-seat" : ""}${p.alive ? "" : " folded"}">` +
      `<div class="seat-hdr"><span class="seat-name"><span class="kingdom-${esc(p.kingdom || "群")}">${esc(p.kingdom || "")}</span><b>${esc(p.general)} · ${esc(p.name)}</b></span><span class="${roleCls}">${esc(p.role)}</span></div>` +
      `<div class="seat-hdr"><div>${magatama} (${full}/${p.max_hp})</div><span class="dim">${p.alive ? `手牌 ${p.hand_count}` : "💀 阵亡"}</span></div>` +
      `<div class="dim" style="margin-bottom:6px">${esc(p.skill)}</div>` +
      `<div style="display:flex;gap:4px;flex-wrap:wrap;margin-bottom:5px">${eq}${del}</div>` +
      `<div style="display:flex;gap:4px;flex-wrap:wrap">${handHtml}</div></div>`
    );
  }).join("");
  return (
    `<div class="felt-table sgs-table">` +
    `<div class="meta-strip"><span class="pill-gold">⚔️ 三国杀身份局</span><span class="meta-pill">第 <b>${st.round || 1}</b> 轮</span><span class="meta-pill">牌堆余 <b>${st.deck_remaining ?? "?"}</b></span></div>` +
    `<div class="seat-grid">${cards}</div></div>`
  );
}

export function renderSocialArena(st, game) {
  if (game === "pd") {
    const scoreCards = Object.entries(st.scores || {}).map(([nm, sc]) =>
      `<div class="felt-seat"><div class="seat-hdr"><b>${esc(nm)}</b><span class="pill-gold">${sc} 分</span></div></div>`
    ).join("");
    const hist = (st.history || []).map((h) => {
      const mv = Object.entries(h.moves || {}).map(([k, v]) => `${esc(k)}: <b>${v === "cooperate" ? "合作🤝" : "背叛🗡️"}</b>(${h.delta[k] >= 0 ? "+" : ""}${h.delta[k]})`).join(" vs ");
      return `<div class="speech-item"><b>第 ${h.round} 轮</b> · ${mv}</div>`;
    }).join("");
    return `<div class="felt-table social-table"><div class="meta-strip"><span class="meta-pill">第 <b>${st.round || 0}/${st.total_rounds || 5}</b> 轮</span></div><div class="seat-grid">${scoreCards}</div><div class="speech-list">${hist || "<span class='dim'>谈判即将开始…</span>"}</div></div>`;
  }

  const alive = new Set(st.alive || []);
  const roles = st.roles || {};
  const words = st.words || {};
  const allNames = Array.from(new Set([...(st.alive || []), ...((st.eliminated || st.dead || []).map((x) => x.player))]));
  const cards = allNames.map((nm) => {
    const isAlive = alive.has(nm);
    const sh = st.sheriff === nm ? `<span class="pill-gold">⭐ 警长(1.5票)</span>` : "";
    const badge = roles[nm] ? `<span class="pill-gold">${esc(roles[nm])}</span>` : "";
    const wd = words[nm] ? `<span class="pill-dim">词：${esc(words[nm])}</span>` : "";
    return `<div class="felt-seat${isAlive ? "" : " folded"}"><div class="seat-hdr"><b>${esc(nm)}</b><span>${isAlive ? "🟢 存活" : "💀 出局"}</span></div><div style="display:flex;gap:6px;flex-wrap:wrap">${sh}${badge}${wd}</div></div>`;
  }).join("");
  const speeches = (st.speeches || st.clues || []).slice(-8).map((s) =>
    `<div class="speech-item"><b>${esc(s.player)}</b>：${esc(s.text || s.clue || "")}</div>`
  ).join("");
  const roll = (st.rolling_summary || []).length
    ? `<div class="alliance-banner" style="margin-bottom:10px">📌 局势摘要：${esc(st.rolling_summary.join(" ｜ "))}</div>`
    : "";
  return `<div class="felt-table social-table">${roll}<div class="meta-strip"><span class="meta-pill">阶段 <b>${esc(st.phase || "")}</b></span><span class="meta-pill">${esc(st.status || "")}</span></div><div class="seat-grid">${cards}</div><div class="speech-list">${speeches}</div></div>`;
}

// ==================== 5. Auto-Battlers: Mini TFT / Battlegrounds / Backpack Battles ====================
export function renderTftTable(st) {
  const carousel = (st.carousel || []).length
    ? `<div class="carousel-strip"><div class="carousel-title">🎡 共享选秀转盘（低血量优先）</div><div class="carousel-items">` +
      st.carousel.map((c) => `<span class="carousel-pill">#${c.idx} <b>${esc(c.champ)}</b>(${c.cost}费) + <span style="color:#fde047">${esc(c.item)}</span></span>`).join("") +
      `</div></div>`
    : "";
  const cards = (st.players || []).map((p) => {
    const augs = (p.augments || []).map((a) => `<span class="hex-badge">🔮 ${esc(a)}</span>`).join("");
    const syns = Object.entries(p.synergies || {}).map(([k, v]) =>
      `<span class="${v >= 2 ? "pill-gold" : "pill-dim"}">${esc(k)} ${v}</span>`
    ).join("");
    const units = (p.board || []).map((u) => {
      const starCls = u.star >= 3 ? "tft-star3" : (u.star === 2 ? "tft-star2" : "tft-star1");
      const items = (u.items || []).length ? `<small class="tft-items">${esc(u.items.join("·"))}</small>` : "";
      return `<span class="tft-unit ${starCls}"><b>${esc(u.name)}</b> <span style="color:#facc15">${"★".repeat(u.star || 1)}</span>${items}</span>`;
    }).join("");
    return (
      `<div class="felt-seat${p.name === st.current_player && p.alive ? " active-seat" : ""}${p.alive ? "" : " folded"}">` +
      `<div class="seat-hdr"><b>${esc(p.name)}</b><span><span class="pill-red">❤️ ${p.hp}</span> <span class="chip-stack">🪙 ${p.gold}</span> <span class="pill-dim">Lv.${p.level}</span></span></div>` +
      `<div style="display:flex;gap:4px;flex-wrap:wrap;margin-bottom:6px">${augs || "<span class='dim'>待选海克斯</span>"}</div>` +
      `<div style="display:flex;gap:4px;flex-wrap:wrap;margin-bottom:7px">${syns || "<span class='dim'>无羁绊</span>"}</div>` +
      `<div style="display:flex;gap:6px;flex-wrap:wrap">${units || "<span class='dim'>空阵</span>"}</div></div>`
    );
  }).join("");
  const logs = (st.combats || []).slice(-4).map((l) => `<div class="speech-item">${esc(l)}</div>`).join("");
  return (
    `<div class="felt-table tft-table">` +
    `<div class="meta-strip"><span class="pill-gold">♟️ 迷你金铲铲 TFT</span><span class="meta-pill">第 <b>${st.round || 1}/${st.max_rounds || 8}</b> 回合</span><span class="meta-pill">阶段 <b>${esc(st.phase || "")}</b></span></div>` +
    `${carousel}<div class="seat-grid">${cards}</div>` +
    (logs ? `<div class="speech-list">${logs}</div>` : "") +
    `</div>`
  );
}

export function renderBattlegroundsTable(st) {
  const kwIcon = { shield: "✨", taunt: "🛡️", poison: "☠️", reborn: "♻️", windfury: "🌪️" };
  const cards = (st.players || []).map((p) => {
    const minions = (p.board || []).map((m) => {
      const kws = (m.kw || []).map((k) => kwIcon[k] || "").join("");
      return (
        `<span class="minion-chip${m.golden ? " bg-golden" : ""}${(m.kw || []).includes("taunt") ? " minion-taunt" : ""}">` +
        `${kws}<b>${esc(m.name)}</b> <small class="dim">★${m.tier} ${esc(m.tribe)}</small> <span class="bg-stat">${m.atk}/${m.hp}</span></span>`
      );
    }).join("");
    return (
      `<div class="felt-seat${p.name === st.current_player && p.alive ? " active-seat" : ""}${p.alive ? "" : " folded"}">` +
      `<div class="seat-hdr"><b>${esc(p.name)} · ${esc(p.hero)}</b><span><span class="pill-red">❤️ ${p.hp}</span> <span class="pill-gold">★${p.tier}酒馆</span> <span class="chip-stack">🪙 ${p.gold}</span>${p.frozen ? " ❄️" : ""}</span></div>` +
      `<div class="dim" style="margin-bottom:6px">${esc(p.power_desc)} · 三连 ${p.triples || 0} · ${p.wins || 0}胜</div>` +
      `<div style="display:flex;gap:6px;flex-wrap:wrap">${minions || "<span class='dim'>酒馆招募中…</span>"}</div></div>`
    );
  }).join("");
  const logs = (st.combats || []).slice(-4).map((l) => `<div class="speech-item">${esc(l)}</div>`).join("");
  return (
    `<div class="felt-table bg-table">` +
    `<div class="meta-strip"><span class="pill-gold">🍺 炉石酒馆战棋</span><span class="meta-pill">第 <b>${st.round || 1}/${st.max_rounds || 8}</b> 回合</span><span class="meta-pill">阶段 <b>${esc(st.phase || "")}</b></span></div>` +
    `<div class="seat-grid">${cards}</div>` +
    (logs ? `<div class="speech-list">${logs}</div>` : "") +
    `</div>`
  );
}

export function renderBackpackTable(st) {
  const kindColors = {
    weapon: "#7f1d1d",
    armor: "#334155",
    star: "#581c87",
    food: "#14532d",
    poison: "#065f46",
    potion: "#0c4a6e",
  };
  const cards = (st.players || []).map((p) => {
    const cols = p.cols || 5;
    const rows = p.rows || 4;
    // Empty background cells + overlaid placed items using CSS Grid coordinates
    const bgCells = [];
    for (let r = 1; r <= rows; r++) {
      for (let c = 1; c <= cols; c++) {
        bgCells.push(`<div class="bp-cell" style="grid-column:${c};grid-row:${r}"></div>`);
      }
    }
    const itemsHtml = (p.bag || []).map((it) => {
      const bg = kindColors[it.kind] || "#1e293b";
      const cls = it.crafted ? "bp-item bp-crafted" : "bp-item";
      const starBadge = it.stars > 0 ? `<span class="bp-star">★${it.stars}</span>` : "";
      return (
        `<div class="${cls}" style="grid-column:${it.x + 1} / span ${it.w};grid-row:${it.y + 1} / span ${it.h};background:${bg}">` +
        `<div class="bp-icon">${esc(it.icon)}</div><div class="bp-name">${esc(it.name)}</div>${starBadge}</div>`
      );
    }).join("");
    return (
      `<div class="felt-seat${p.name === st.current_player ? " active-seat" : ""}">` +
      `<div class="seat-hdr"><b>🎒 ${esc(p.name)}</b><span><span class="pill-gold">🏆 ${p.wins}胜</span> <span class="chip-stack">🪙 ${p.gold}</span> <span class="pill-dim">★${p.stars || 0} ⚒️${p.crafts || 0}</span></span></div>` +
      `<div class="bp-grid" style="grid-template-columns:repeat(${cols},1fr);grid-template-rows:repeat(${rows},46px)">${bgCells.join("")}${itemsHtml}</div></div>`
    );
  }).join("");
  const logs = (st.duels || []).slice(-4).map((l) => `<div class="speech-item">${esc(l)}</div>`).join("");
  return (
    `<div class="felt-table bp-table">` +
    `<div class="meta-strip"><span class="pill-gold">🎒 背包乱斗 Backpack Battles</span><span class="meta-pill">第 <b>${st.round || 1}/${st.max_rounds || 5}</b> 轮</span><span class="meta-pill">阶段 <b>${esc(st.phase || "")}</b></span></div>` +
    `<div class="seat-grid">${cards}</div>` +
    (logs ? `<div class="speech-list">${logs}</div>` : "") +
    `</div>`
  );
}
