// Modular SVG & grid renderers for board/map games:
// Gomoku, Go (clickable intersections), Chess (vector Staunton SVG pieces),
// Chinese Checkers (73-hex), Terraforming Mars (19-hex), Monopoly (24-tile loop), Civ 4X (37-hex + alliance banner).

let uidCounter = 0;
function nextUid(prefix) {
  uidCounter += 1;
  return `${prefix}_${uidCounter}`;
}

export function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

// ==================== 1 & 2. Gomoku / Go Kaya Wood Board ====================
export function renderWoodBoard(st, game, clickable = false) {
  const N = st.board_size || (game === "go" ? 9 : 15);
  const board = st.board || [];
  const pad = 34;
  const cell = N <= 9 ? 46 : 30;
  const size = pad * 2 + cell * (N - 1);
  const cols = "ABCDEFGHIJKLMNOPQRS";
  const winSet = new Set(st.winning_line || []);
  const last = st.last_move || "";

  let grain = "";
  for (let y = 12; y < size - 8; y += 14) {
    const wave = y % 28 === 0 ? 2.5 : -2;
    grain += `<path d="M6,${y} Q${(size / 2).toFixed(0)},${y + wave} ${size - 6},${y}" fill="none" stroke="#b9833b" stroke-width="1" opacity="0.22"/>`;
  }

  let grid = "";
  for (let i = 0; i < N; i++) {
    const p = pad + i * cell;
    const sw = i === 0 || i === N - 1 ? "1.6" : "0.95";
    grid += `<line x1="${pad}" y1="${p}" x2="${size - pad}" y2="${p}" stroke="#4e3215" stroke-width="${sw}"/>`;
    grid += `<line x1="${p}" y1="${pad}" x2="${p}" y2="${size - pad}" stroke="#4e3215" stroke-width="${sw}"/>`;
    grid += `<text x="${p}" y="20" text-anchor="middle" font-size="11" fill="#4e3215" font-weight="700">${cols[i]}</text>`;
    grid += `<text x="${p}" y="${size - 10}" text-anchor="middle" font-size="10" fill="#6b441f" font-weight="600">${cols[i]}</text>`;
    grid += `<text x="15" y="${p + 4}" text-anchor="middle" font-size="11" fill="#4e3215" font-weight="700">${i + 1}</text>`;
    grid += `<text x="${size - 14}" y="${p + 4}" text-anchor="middle" font-size="10" fill="#6b441f" font-weight="600">${i + 1}</text>`;
  }

  const stars = N === 15 ? [3, 7, 11] : (N === 9 ? [2, 4, 6] : []);
  for (const r of stars) {
    for (const c of stars) {
      grid += `<circle cx="${pad + c * cell}" cy="${pad + r * cell}" r="3.4" fill="#3f260e"/>`;
    }
  }

  let stones = "";
  let hitTargets = "";
  const stoneR = cell * 0.44;
  for (let r = 0; r < N; r++) {
    for (let c = 0; c < N; c++) {
      const v = Number((board[r] && board[r][c]) || 0);
      const cx = pad + c * cell;
      const cy = pad + r * cell;
      const coord = `${cols[c]}${r + 1}`;
      if (v !== 1 && v !== 2) {
        if (clickable) {
          hitTargets += `<circle class="board-hit" data-coord="${coord}" cx="${cx}" cy="${cy}" r="${(cell * 0.45).toFixed(1)}" fill="transparent"/>`;
        }
        continue;
      }

      stones += `<circle cx="${(cx + 1.5).toFixed(1)}" cy="${(cy + 2.0).toFixed(1)}" r="${stoneR.toFixed(1)}" fill="#000000" opacity="0.28"/>`;
      if (v === 1) {
        stones +=
          `<circle cx="${cx}" cy="${cy}" r="${stoneR.toFixed(1)}" fill="#18181b" stroke="#09090b" stroke-width="1"/>` +
          `<circle cx="${(cx - stoneR * 0.14).toFixed(1)}" cy="${(cy - stoneR * 0.14).toFixed(1)}" r="${(stoneR * 0.72).toFixed(1)}" fill="#27272a" opacity="0.72"/>` +
          `<ellipse cx="${(cx - stoneR * 0.28).toFixed(1)}" cy="${(cy - stoneR * 0.3).toFixed(1)}" rx="${(stoneR * 0.32).toFixed(1)}" ry="${(stoneR * 0.2).toFixed(1)}" fill="#a1a1aa" opacity="0.55" transform="rotate(-30 ${(cx - stoneR * 0.28).toFixed(1)} ${(cy - stoneR * 0.3).toFixed(1)})"/>`;
      } else {
        stones +=
          `<circle cx="${cx}" cy="${cy}" r="${stoneR.toFixed(1)}" fill="#e2e8f0" stroke="#64748b" stroke-width="1.1"/>` +
          `<circle cx="${(cx - stoneR * 0.08).toFixed(1)}" cy="${(cy - stoneR * 0.1).toFixed(1)}" r="${(stoneR * 0.85).toFixed(1)}" fill="#f8fafc"/>` +
          `<ellipse cx="${(cx - stoneR * 0.28).toFixed(1)}" cy="${(cy - stoneR * 0.3).toFixed(1)}" rx="${(stoneR * 0.36).toFixed(1)}" ry="${(stoneR * 0.24).toFixed(1)}" fill="#ffffff" opacity="0.95" transform="rotate(-28 ${(cx - stoneR * 0.28).toFixed(1)} ${(cy - stoneR * 0.3).toFixed(1)})"/>`;
      }

      if (winSet.has(coord)) {
        stones += `<circle cx="${cx}" cy="${cy}" r="${(stoneR + 2.4).toFixed(1)}" fill="none" stroke="#facc15" stroke-width="3"/>`;
      } else if (coord === last) {
        stones +=
          `<circle cx="${cx}" cy="${cy}" r="${(stoneR * 0.34).toFixed(1)}" fill="none" stroke="${v === 1 ? "#fbbf24" : "#ef4444"}" stroke-width="2.2"/>` +
          `<circle cx="${cx}" cy="${cy}" r="${(stoneR * 0.14).toFixed(1)}" fill="${v === 1 ? "#fbbf24" : "#ef4444"}"/>`;
      }
    }
  }

  const colors = st.colors || {};
  const playerChips = Object.entries(colors).map(([nm, col]) => {
    const isActive = nm === st.current_player;
    const dot = col === "black" ? `<span class="stone-badge stone-blk"></span>` : `<span class="stone-badge stone-wht"></span>`;
    const cap = st.captures && st.captures[nm] !== undefined ? ` <small>提子 ${st.captures[nm]}</small>` : "";
    return `<div class="player-chip${isActive ? " player-chip-active" : ""}">${dot}<b>${esc(nm)}</b>${cap}</div>`;
  }).join("");

  const extra = st.komi !== undefined
    ? `<span class="meta-pill">贴目 <b>${st.komi}</b></span>`
    : `<span class="meta-pill">第 <b>${st.move_count || 0}</b> 手</span>`;
  const clickHint = clickable ? `<span class="pill-gold">👆 可直接点击交叉点落子</span>` : "";
  const gradId = nextUid("woodBg");

  return (
    `<div class="board-wrap">` +
    `<div class="match-banner">${playerChips}${extra}${last ? `<span class="meta-pill">末手 <b>${esc(last)}</b></span>` : ""}${clickHint}</div>` +
    `<svg viewBox="0 0 ${size} ${size}" class="board-svg">` +
    `<defs><linearGradient id="${gradId}" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#ebd09a"/><stop offset="50%" stop-color="#dfb572"/><stop offset="100%" stop-color="#cc9a51"/></linearGradient></defs>` +
    `<rect x="0" y="0" width="${size}" height="${size}" rx="14" fill="#dfb572"/>` +
    `<rect x="0" y="0" width="${size}" height="${size}" rx="14" fill="url(#${gradId})" stroke="#6b4220" stroke-width="6"/>` +
    grain + grid + stones + hitTargets +
    `</svg></div>`
  );
}

// ==================== 3. High-Contrast Vector Staunton SVG Chess ====================
function renderStauntonPiece(piece, x, y, sq) {
  const isW = piece === piece.toUpperCase();
  const type = piece.toUpperCase();
  const fill = isW ? "#fffdf7" : "#18181b";
  const stroke = isW ? "#111827" : "#f1f5f9";
  const detail = isW ? "#334155" : "#cbd5e1";
  const scale = sq / 45;
  const shapes = {
    K: `<path d="M22.5 7v6M19.5 10h6M16 36h13l2-9c2-4-1-8-5-8-1.8 0-3 1-3.5 2-.5-1-1.7-2-3.5-2-4 0-7 4-5 8l2 9zM13 39h19v-3H13v3z" fill="${fill}" stroke="${stroke}" stroke-width="1.8" stroke-linejoin="round"/>`,
    Q: `<path d="M9 17l4 16h19l4-16-7 7-3-10-3.5 9L19 14l-3 10-7-7zM13 36h19v3H13v-3z" fill="${fill}" stroke="${stroke}" stroke-width="1.8" stroke-linejoin="round"/><circle cx="9" cy="15" r="2.2" fill="${fill}" stroke="${stroke}" stroke-width="1.3"/><circle cx="19" cy="12" r="2.2" fill="${fill}" stroke="${stroke}" stroke-width="1.3"/><circle cx="26" cy="12" r="2.2" fill="${fill}" stroke="${stroke}" stroke-width="1.3"/><circle cx="36" cy="15" r="2.2" fill="${fill}" stroke="${stroke}" stroke-width="1.3"/>`,
    R: `<path d="M12 39h21v-3H12v3zm3-3h15V19H15v17zm-2-17h19v-7h-4v3h-3.5v-3h-4v3H17v-3h-4v7z" fill="${fill}" stroke="${stroke}" stroke-width="1.8" stroke-linejoin="round"/>`,
    B: `<path d="M13 39h19v-3H13v3zm3-3h13c2-6 4-11 0-17-2-3-4-5-6.5-6.5C20 14 18 16 16 19c-4 6-2 11 0 17z" fill="${fill}" stroke="${stroke}" stroke-width="1.8" stroke-linejoin="round"/><circle cx="22.5" cy="10" r="2.5" fill="${fill}" stroke="${stroke}" stroke-width="1.4"/><line x1="19" y1="23" x2="26" y2="23" stroke="${detail}" stroke-width="1.6"/>`,
    N: `<path d="M13 39h19v-3H13v3zm3-3h14c1-7 1-14-3-19-2-3-5-5-9-5l-4 6 3 4 5-2c-1 4-5 6-6 10v6z" fill="${fill}" stroke="${stroke}" stroke-width="1.8" stroke-linejoin="round"/><circle cx="19" cy="17" r="1.4" fill="${detail}"/>`,
    P: `<circle cx="22.5" cy="15" r="5" fill="${fill}" stroke="${stroke}" stroke-width="1.8"/><path d="M16 36h13c-1-6-3-10-3-14h-7c0 4-2 8-3 14zm-2 3h17v-3H14v3z" fill="${fill}" stroke="${stroke}" stroke-width="1.8" stroke-linejoin="round"/>`,
  };
  return `<g transform="translate(${x} ${y}) scale(${scale.toFixed(3)})">${shapes[type] || ""}</g>`;
}

export function renderChessBoard(st) {
  const fen = (st.fen || "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR").split(" ")[0];
  const rows = fen.split("/");
  const sq = 56;
  const pad = 26;
  const size = pad * 2 + sq * 8;
  const last = st.last_uci || "";
  const fromSq = last.slice(0, 2);
  const toSq = last.slice(2, 4);
  const files = "abcdefgh";

  let svg = "";
  for (let r = 0; r < 8; r++) {
    let c = 0;
    for (const ch of (rows[r] || "")) {
      if (/\d/.test(ch)) {
        for (let k = 0; k < Number(ch); k++) {
          svg += drawSq(r, c, null);
          c++;
        }
      } else {
        svg += drawSq(r, c, ch);
        c++;
      }
    }
    svg += `<text x="12" y="${pad + r * sq + sq / 2 + 5}" text-anchor="middle" font-size="12" fill="#e6c37a" font-weight="700">${8 - r}</text>`;
  }
  for (let c = 0; c < 8; c++) {
    svg += `<text x="${pad + c * sq + sq / 2}" y="${size - 8}" text-anchor="middle" font-size="12" fill="#e6c37a" font-weight="700">${files[c]}</text>`;
  }

  function drawSq(r, c, piece) {
    const name = `${files[c]}${8 - r}`;
    const isDark = (r + c) % 2 === 1;
    let fill = isDark ? "#5d7e52" : "#f0e8d0";
    if (name === fromSq || name === toSq) fill = isDark ? "#b8c744" : "#f4ec7a";
    const x = pad + c * sq;
    const y = pad + r * sq;
    return `<rect x="${x}" y="${y}" width="${sq}" height="${sq}" fill="${fill}"/>` + (piece ? renderStauntonPiece(piece, x, y, sq) : "");
  }

  const mat = st.material || {};
  return (
    `<div class="board-wrap">` +
    `<div class="match-banner">` +
    `<div class="player-chip${st.current_player === st.white ? " player-chip-active" : ""}"><span class="stone-badge stone-wht"></span><b>${esc(st.white || "白方")}</b> <small>子力 ${mat[st.white] ?? ""}</small></div>` +
    `<div class="player-chip${st.current_player === st.black ? " player-chip-active" : ""}"><span class="stone-badge stone-blk"></span><b>${esc(st.black || "黑方")}</b> <small>子力 ${mat[st.black] ?? ""}</small></div>` +
    `<span class="meta-pill">末步 <b>${esc(st.last_san || "—")}</b></span>` +
    `</div>` +
    `<svg viewBox="0 0 ${size} ${size}" class="board-svg"><rect width="${size}" height="${size}" rx="12" fill="#2d2016" stroke="#c9a24b" stroke-width="3"/>${svg}</svg>` +
    `</div>`
  );
}

// ==================== 4. 73-Cell Hex Star Chinese Checkers ====================
export function renderChineseCheckers(st) {
  const cells = st.cells || [];
  const pieces = st.pieces || {};
  const pColors = st.player_colors || {};
  const path = st.last_path || [];
  const step = 30;
  const cx0 = 260;
  const cy0 = 250;
  const proj = (q, r) => [cx0 + step * (q + r * 0.5), cy0 + step * (r * Math.sqrt(3) / 2)];

  let pathSvg = "";
  if (path.length >= 2) {
    const pts = path.map((k) => {
      const [q, r] = k.split(",").map(Number);
      return proj(q, r).map((v) => v.toFixed(1)).join(",");
    }).join(" ");
    pathSvg = `<polyline points="${pts}" fill="none" stroke="#facc15" stroke-width="4.2" stroke-dasharray="6,4" stroke-linecap="round" stroke-linejoin="round"/>`;
  }

  let dots = "";
  for (const [q, r] of cells) {
    const [x, y] = proj(q, r);
    const key = `${q},${r}`;
    const owner = pieces[key];
    const hasPiece = owner !== undefined && owner !== null;
    const fill = hasPiece ? (pColors[owner] || pColors[String(owner)] || "#cba6f7") : "#262c3a";
    if (hasPiece) {
      dots += `<circle cx="${(x + 1.4).toFixed(1)}" cy="${(y + 1.8).toFixed(1)}" r="11.2" fill="#000000" opacity="0.35"/>`;
    }
    dots += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${hasPiece ? 11.2 : 7.4}" fill="${fill}" stroke="${hasPiece ? "#0f172a" : "#475569"}" stroke-width="${hasPiece ? 1.8 : 1.1}"/>`;
    if (hasPiece) {
      dots += `<circle cx="${(x - 3.2).toFixed(1)}" cy="${(y - 3.2).toFixed(1)}" r="3.1" fill="#ffffff" opacity="0.62"/>`;
    }
  }

  const legend = (st.player_names || []).map((nm, i) => {
    const col = pColors[i] || pColors[String(i)] || "#cba6f7";
    const prog = st.progress ? st.progress[nm] : "";
    return `<div class="player-chip${nm === st.current_player ? " player-chip-active" : ""}"><i class="dot" style="background:${col}"></i><b>${esc(nm)}</b> <small>进度 ${prog}</small></div>`;
  }).join("");

  return (
    `<div class="board-wrap"><div class="match-banner">${legend}</div>` +
    `<svg viewBox="0 0 520 500" class="board-svg"><rect width="520" height="500" rx="16" fill="#161b26" stroke="#c9a24b" stroke-width="3"/>${pathSvg}${dots}</svg></div>`
  );
}

// ==================== Helper: Hex Polygon Points ====================
function hexPoints(cx, cy, r) {
  const pts = [];
  for (let i = 0; i < 6; i++) {
    const a = (Math.PI / 180) * (60 * i - 30);
    pts.push(`${(cx + r * Math.cos(a)).toFixed(1)},${(cy + r * Math.sin(a)).toFixed(1)}`);
  }
  return pts.join(" ");
}

// ==================== 5. Terraforming Mars 19-Hex Map ====================
export function renderMarsBoard(st) {
  const hexes = st.hexes || [];
  const tiles = st.tiles || {};
  const oceanSpots = new Set(st.ocean_spots || []);
  const R = 36;
  const cx0 = 260;
  const cy0 = 225;
  const proj = (q, r) => [cx0 + R * Math.sqrt(3) * (q + r / 2), cy0 + R * 1.5 * r];

  let svg = "";
  for (const [q, r] of hexes) {
    const [x, y] = proj(q, r);
    const key = `${q},${r}`;
    const t = tiles[key];
    let fill = oceanSpots.has(key) ? "#3b2c35" : "#7c341d";
    let stroke = oceanSpots.has(key) ? "#38bdf8" : "#c2592c";
    let icon = "";
    if (t) {
      if (t.type === "ocean") {
        fill = "#0369a1";
        stroke = "#7dd3fc";
        icon = "🌊";
      } else if (t.type === "greenery") {
        fill = "#15803d";
        stroke = "#86efac";
        icon = "🌲";
      } else if (t.type === "city") {
        fill = "#475569";
        stroke = "#facc15";
        icon = "🏙️";
      }
    }
    svg += `<polygon points="${hexPoints(x, y, R - 2)}" fill="${fill}" stroke="${stroke}" stroke-width="2"/>`;
    if (icon) {
      svg += `<text x="${x.toFixed(1)}" y="${(y + 4).toFixed(1)}" text-anchor="middle" font-size="20">${icon}</text>`;
    }
    svg += `<text x="${x.toFixed(1)}" y="${(y + 22).toFixed(1)}" text-anchor="middle" font-size="9.5" fill="#fed7aa" opacity="0.85">${key}</text>`;
  }

  const pCards = Object.entries(st.players || {}).map(([nm, p]) =>
    `<div class="player-chip${nm === st.current_player ? " player-chip-active" : ""}"><b>${esc(nm)}</b> <small>${esc(p.corp)} · TR:${p.tr} · $${p.mc} · VP:${p.vp}</small></div>`
  ).join("");

  return (
    `<div class="board-wrap">` +
    `<div class="match-banner">` +
    `<span class="meta-pill">🌡️ 温度 <b>${st.temp ?? -30}°C</b></span>` +
    `<span class="meta-pill">🫁 氧气 <b>${st.oxygen ?? 0}%</b></span>` +
    `<span class="meta-pill">🌊 海洋 <b>${st.oceans ?? 0}/9</b></span>` +
    `<span class="meta-pill">世代 <b>${st.gen ?? 1}</b></span>` +
    `</div>` +
    `<svg viewBox="0 0 520 450" class="board-svg"><rect width="520" height="450" rx="18" fill="#1b1111" stroke="#c2592c" stroke-width="3"/>${svg}</svg>` +
    `<div class="match-banner">${pCards}</div></div>`
  );
}

// ==================== 6. Monopoly 24-Tile Square Loop ====================
const MONO_COLORS = {
  brown: "#92400e", sky: "#38bdf8", pink: "#ec4899", orange: "#f97316",
  red: "#ef4444", gold: "#eab308", blue: "#2563eb", rail: "#64748b",
};
const P_PALETTE = ["#f43f5e", "#38bdf8", "#22c55e", "#facc15", "#c084fc", "#fb923c"];

function monoGridPos(idx) {
  // 7x7 outer ring = 24 tiles clockwise starting bottom-left (row 7, col 1)
  if (idx <= 6) return [7, idx + 1];
  if (idx <= 12) return [7 - (idx - 6), 7];
  if (idx <= 18) return [1, 7 - (idx - 12)];
  return [1 + (idx - 18), 1];
}

export function renderMonopolyBoard(st) {
  const board = st.board || [];
  const owners = st.owners || {};
  const houses = st.houses || {};
  const players = st.players || {};
  const pNames = Object.keys(players);
  const pColorMap = Object.fromEntries(pNames.map((nm, i) => [nm, P_PALETTE[i % P_PALETTE.length]]));

  let cellsHtml = "";
  for (const tile of board) {
    const [gr, gc] = monoGridPos(tile.pos);
    const band = tile.group ? `<div class="mono-band" style="background:${MONO_COLORS[tile.group] || "#475569"}"></div>` : "";
    const ow = owners[String(tile.pos)];
    const hCnt = houses[String(tile.pos)] || 0;
    const hTxt = hCnt === 5 ? "🏨" : (hCnt > 0 ? "🏠".repeat(hCnt) : "");
    const here = pNames.filter((nm) => !players[nm].bankrupt && players[nm].pos === tile.pos);
    const toks = here.map((nm) => `<span class="mono-tok" style="background:${pColorMap[nm]}" title="${esc(nm)}"></span>`).join("");
    const owDot = ow ? `<span style="color:${pColorMap[ow]};font-weight:900">●</span>` : "";
    cellsHtml +=
      `<div class="mono-cell" style="grid-row:${gr};grid-column:${gc}">` +
      `<div>${band}<b>${esc(tile.name)}</b></div>` +
      `<div>${owDot} ${hTxt} ${tile.price ? `$${tile.price}` : ""}</div>` +
      `<div class="mono-tokens">${toks}</div></div>`;
  }

  const diceTxt = (st.dice && st.dice.length === 2) ? `🎲 ${st.dice[0]} + ${st.dice[1]}` : "🎲 等待掷骰";
  const pList = pNames.map((nm) => {
    const p = players[nm];
    return `<div class="player-chip${nm === st.current_player ? " player-chip-active" : ""}${p.bankrupt ? " folded" : ""}"><i class="dot" style="background:${pColorMap[nm]}"></i><b>${esc(nm)}</b> <small>$${p.cash} (净$${p.net_worth})${p.jail ? " 🔒" : ""}</small></div>`;
  }).join("");

  return (
    `<div class="board-wrap">` +
    `<div class="mono-grid">${cellsHtml}` +
    `<div class="mono-center"><div style="font-size:16px;font-weight:900;color:#e6c37a">🏙️ 环球大富翁</div><div class="pot-chip">${diceTxt}</div><div class="dim">第 ${st.round || 1} 轮</div></div>` +
    `</div>` +
    `<div class="match-banner">${pList}</div></div>`
  );
}

// ==================== 7. Mini Civ 4X 37-Hex Continent + Alliance Banner ====================
export function renderCivBoard(st) {
  const hexes = st.hexes || [];
  const players = st.players || {};
  const alliances = st.alliances || [];
  const R = 28;
  const cx0 = 260;
  const cy0 = 235;
  const proj = (q, r) => [cx0 + R * Math.sqrt(3) * (q + r / 2), cy0 + R * 1.5 * r];

  const capMap = {};
  const armyMap = {};
  for (const [nm, p] of Object.entries(players)) {
    if (!p.alive) continue;
    capMap[`${p.capital[0]},${p.capital[1]}`] = { nm, ...p };
    armyMap[`${p.army_pos[0]},${p.army_pos[1]}`] = { nm, ...p };
  }

  let svg = "";
  for (const [q, r] of hexes) {
    const [x, y] = proj(q, r);
    const key = `${q},${r}`;
    const cap = capMap[key];
    const arm = armyMap[key];
    const fill = cap ? cap.color : ((q + r) % 3 === 0 ? "#1f3a2e" : "#243447");
    svg += `<polygon points="${hexPoints(x, y, R - 1.5)}" fill="${fill}" fill-opacity="${cap ? "0.78" : "0.9"}" stroke="#475569" stroke-width="1.3"/>`;
    if (cap) {
      svg += `<text x="${x.toFixed(1)}" y="${(y + 4).toFixed(1)}" text-anchor="middle" font-size="14" font-weight="900" fill="#ffffff">🏰</text>`;
    } else if (arm) {
      svg += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="10" fill="${arm.color}" stroke="#fff" stroke-width="1.5"/><text x="${x.toFixed(1)}" y="${(y + 4).toFixed(1)}" text-anchor="middle" font-size="10" fill="#fff">⚔</text>`;
    }
  }

  const allianceBanner = alliances.length
    ? `<div class="alliance-banner">🤝 正式外交盟约：${alliances.map(([a, b]) => `${esc(a)} ⇄ ${esc(b)}`).join(" ｜ ")}</div>`
    : "";

  const pCards = Object.entries(players).map(([nm, p]) =>
    `<div class="player-chip${nm === st.current_player ? " player-chip-active" : ""}${p.alive ? "" : " folded"}"><i class="dot" style="background:${p.color}"></i><b>${esc(nm)}(${esc(p.civ)})</b> <small>时代${p.era}/4 · 🪙${p.gold} 🔬${p.science} 🎭${p.culture} ⚔️${p.army} 🏛️${(p.wonders || []).length}</small></div>`
  ).join("");

  return (
    `<div class="board-wrap">${allianceBanner}` +
    `<svg viewBox="0 0 520 470" class="board-svg"><rect width="520" height="470" rx="18" fill="#0f172a" stroke="#c9a24b" stroke-width="3"/>${svg}</svg>` +
    `<div class="match-banner">${pCards}</div></div>`
  );
}
