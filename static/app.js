let allGames = [];
let activeGameId = null;

document.addEventListener("DOMContentLoaded", () => {
  loadGames();
});

function switchPOV(pov) {
  document.getElementById("btn-fan-pov").classList.toggle("active", pov === "fan");
  document.getElementById("btn-creator-pov").classList.toggle("active", pov === "creator");
  document.getElementById("view-fan").style.display = pov === "fan" ? "block" : "none";
  document.getElementById("view-creator").style.display = pov === "creator" ? "block" : "none";
  loadGames();
}

function showFanScreen(screenId) {
  document.querySelectorAll("#view-fan .screen").forEach(s => s.classList.remove("active"));
  document.getElementById(screenId).classList.add("active");
}

function showCreatorScreen(screenId) {
  document.querySelectorAll("#view-creator .screen").forEach(s => s.classList.remove("active"));
  document.getElementById(screenId).classList.add("active");
}

async function loadGames() {
  const res = await fetch("/api/games?user=fan_demo");
  allGames = await res.json();
  renderFanFeed();
  renderCreatorDashboard();
}

function renderFanFeed() {
  const list = document.getElementById("games-list");
  list.innerHTML = allGames.map(g => {
    const isClaimed = g.status !== "ACTIVE";
    return `
      <div class="card">
        <div class="meta-row" style="margin-top:0;">
          <strong>${g.creator}</strong>
          <span class="status-pill ${isClaimed ? 'claimed' : ''}">
            ${isClaimed ? 'Claimed by @' + g.winner_username : 'LIVE • 02:14:35'}
          </span>
        </div>
        <img src="${g.image_url}" alt="${g.prize_name}" class="game-img" />
        <h3>${g.prize_name}</h3>
        <p class="muted">${g.description}</p>
        <div class="meta-row">
          <span>${g.participants.toLocaleString()} playing</span>
          <span>${g.max_attempts - g.attempts_used} attempts left</span>
        </div>
        <button class="btn-primary" onclick="openGame(${g.id})">
          ${isClaimed ? 'View Results' : 'Play Now'}
        </button>
      </div>
    `;
  }).join("");
}

function openGame(gameId) {
  activeGameId = gameId;
  const g = allGames.find(item => item.id === gameId);
  const remaining = g.max_attempts - g.attempts_used;
  const isClaimed = g.status !== "ACTIVE";

  const container = document.getElementById("play-container");
  container.innerHTML = `
    <div class="card">
      <div class="meta-row" style="margin-top:0;">
        <strong>${g.creator}</strong>
        <span>4-Digit Secret PIN</span>
      </div>
      <img src="${g.image_url}" alt="${g.prize_name}" class="game-img" />
      <h3>${g.prize_name}</h3>
      <p class="muted">${g.description}</p>

      <div class="clue-box">
        <strong style="font-size:0.82rem; color:#818cf8;">CREATOR CLUE</strong>
        <p style="margin-top:6px; font-size:0.92rem;">${g.clue}</p>
        <button class="btn-secondary" style="font-size:0.8rem; padding:7px;" onclick="document.getElementById('extra-hint').style.display='block'">
          Need Help? View Extra Hint
        </button>
        <p id="extra-hint" class="muted" style="display:none; margin-top:8px;">💡 Hint: ${g.hint}</p>
      </div>

      ${isClaimed ? `
        <div class="pill-success" style="width:100%; text-align:center;">
          Loot Claimed by @${g.winner_username}
        </div>
      ` : `
        <div style="text-align:center; margin-top:14px;">
          <span class="badge-user">${remaining} of ${g.max_attempts} attempts remaining</span>
          <div class="pin-inputs">
            <input type="text" maxlength="1" class="pin-digit" oninput="moveNext(this, 0)" />
            <input type="text" maxlength="1" class="pin-digit" oninput="moveNext(this, 1)" />
            <input type="text" maxlength="1" class="pin-digit" oninput="moveNext(this, 2)" />
            <input type="text" maxlength="1" class="pin-digit" oninput="moveNext(this, 3)" />
          </div>
          <div id="pin-feedback" class="feedback"></div>
          <button class="btn-primary" onclick="submitPin()">Submit PIN</button>
          <button class="btn-secondary" onclick="showFanScreen('fan-invite')">Invite Friends for Bonus Hints</button>
        </div>
      `}
    </div>
  `;
  showFanScreen("fan-play");
}

function moveNext(el, idx) {
  if (el.value.length === 1) {
    const inputs = document.querySelectorAll(".pin-digit");
    if (inputs[idx + 1]) inputs[idx + 1].focus();
  }
}

async function submitPin() {
  const digits = Array.from(document.querySelectorAll(".pin-digit")).map(i => i.value).join("");
  const feedback = document.getElementById("pin-feedback");

  if (digits.length !== 4) {
    feedback.textContent = "Please enter all 4 digits.";
    return;
  }

  const res = await fetch("/api/guess", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ game_id: activeGameId, username: "fan_demo", pin: digits })
  });
  const data = await res.json();

  if (data.won) {
    const g = allGames.find(item => item.id === activeGameId);
    document.getElementById("win-img").src = g.image_url;
    document.getElementById("win-prize").textContent = g.prize_name;
    document.getElementById("win-creator").textContent = g.creator;
    document.getElementById("win-claim-id").textContent = data.claim_id;
    await loadGames();
    showFanScreen("fan-win");
  } else {
    feedback.textContent = data.message;
    await loadGames();
  }
}

function renderCreatorDashboard() {
  const totalPlayers = allGames.reduce((sum, g) => sum + g.participants, 0);
  const totalRefs = allGames.reduce((sum, g) => sum + g.referrals, 0);

  document.getElementById("kpi-games").textContent = allGames.length;
  document.getElementById("kpi-players").textContent = totalPlayers.toLocaleString();
  document.getElementById("kpi-referrals").textContent = totalRefs.toLocaleString();

  const list = document.getElementById("creator-games-list");
  list.innerHTML = allGames.map(g => `
    <div class="card">
      <div class="meta-row" style="margin-top:0;">
        <strong>${g.prize_name}</strong>
        <span class="status-pill ${g.status !== 'ACTIVE' ? 'claimed' : ''}">${g.status}</span>
      </div>
      <div class="meta-row">
        <span>${g.participants.toLocaleString()} players • ${g.attempts_total.toLocaleString()} PIN tries</span>
        <span>${g.referrals} referrals</span>
      </div>
    </div>
  `).join("");
}

async function handleCreateGame(e) {
  e.preventDefault();
  const payload = {
    creator: "@alexgaming",
    prize_name: document.getElementById("new-prize").value,
    description: document.getElementById("new-desc").value,
    secret_pin: document.getElementById("new-pin").value,
    clue: document.getElementById("new-clue").value,
    hint: document.getElementById("new-hint").value,
    max_attempts: document.getElementById("new-attempts").value
  };

  const res = await fetch("/api/games", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });

  if (res.ok) {
    e.target.reset();
    await loadGames();
    showCreatorScreen("creator-dashboard");
  }
}

function copyInviteLink() {
  const input = document.getElementById("ref-link");
  input.select();
  navigator.clipboard.writeText(input.value);
  alert("Referral link copied!");
}

async function simulateReferral(platform) {
  const targetId = activeGameId || (allGames[0] && allGames[0].id);
  if (targetId) {
    await fetch("/api/referral", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ game_id: targetId })
    });
  }
  const refEl = document.getElementById("ref-count");
  refEl.textContent = parseInt(refEl.textContent, 10) + 1;
  await loadGames();
  alert(`Shared to ${platform}! +1 Referral visit recorded in SQL database.`);
}