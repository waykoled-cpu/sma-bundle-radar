<!DOCTYPE html>
<html lang="mr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>SMA Bundle Radar</title>
  <link rel="manifest" href="manifest.json" />
  <link rel="icon" type="image/png" href="icon-192.png" />
  <link rel="apple-touch-icon" href="apple-touch-icon.png" />
  <meta name="theme-color" content="#0b0f14" />
  <style>
    :root {
      --bg: #0b0f14;
      --card: #121821;
      --border: #233042;
      --text: #e6edf3;
      --muted: #8b9bb4;
      --green: #16c784;
      --green-bg: rgba(22, 199, 132, 0.14);
      --red: #ea3943;
      --red-bg: rgba(234, 57, 67, 0.14);
    }
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, sans-serif; }
    body { background: var(--bg); color: var(--text); padding: 14px; max-width: 1120px; margin: auto; }
    header { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 14px; }
    h1 { font-size: 1.35rem; }
    .meta { color: var(--muted); font-size: 0.85rem; }
    .stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-bottom: 14px; }
    .stat { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 10px; text-align: center; }
    .stat .val { font-size: 1.25rem; font-weight: 700; margin-top: 2px; }
    .controls { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
    input, select {
      background: var(--card); color: var(--text); border: 1px solid var(--border);
      border-radius: 8px; padding: 8px 10px; font-size: 0.9rem; outline: none;
    }
    input { flex: 1; min-width: 180px; }
    .copy-box { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 12px; margin-bottom: 14px; }
    .copy-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 8px; }
    .copy-btn { background: var(--green); color: #0b0f14; border: none; border-radius: 6px; padding: 6px 12px; font-weight: 700; cursor: pointer; font-size: 0.82rem; }
    textarea { width: 100%; height: 100px; background: #0f151e; color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 8px; font-size: 0.85rem; resize: vertical; }
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 12px; }
    .card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 14px; cursor: pointer; transition: border-color .15s; }
    .card:hover { border-color: var(--green); }
    .top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
    .sym { font-size: 1.15rem; font-weight: 700; }
    .badge { font-size: 0.72rem; font-weight: 700; padding: 3px 8px; border-radius: 999px; }
    .genuine { color: var(--green); background: var(--green-bg); border: 1px solid var(--green); }
    .trap { color: var(--red); background: var(--red-bg); border: 1px solid var(--red); }
    .row { display: grid; grid-template-columns: 1fr 1fr; gap: 6px 10px; font-size: 0.85rem; margin-bottom: 8px; }
    .lbl { color: var(--muted); }
    .green-txt { color: var(--green); font-weight: 600; }
    .red-txt { color: var(--red); font-weight: 600; }
    .reason { color: #cbd5e1; font-size: 0.8rem; line-height: 1.4; background: #0f151e; border: 1px solid var(--border); border-radius: 8px; padding: 8px; margin-bottom: 10px; }
    .btn {
      display: block; width: 100%; text-align: center; text-decoration: none;
      background: #1d2838; color: var(--text); border: 1px solid var(--border);
      padding: 8px; border-radius: 8px; font-size: 0.85rem; font-weight: 600; margin-top: 8px;
    }
    .modal-bg { position: fixed; inset: 0; background: rgba(0,0,0,.78); display: none; align-items: center; justify-content: center; padding: 14px; z-index: 50; }
    .modal-bg.open { display: flex; }
    .modal { background: var(--card); border: 1px solid var(--border); border-radius: 14px; max-width: 640px; width: 100%; max-height: 88vh; overflow-y: auto; padding: 16px; }
    .modal-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
    .close-btn { background: #1d2838; color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 5px 10px; cursor: pointer; }
    .sec { margin-bottom: 12px; background: #0f151e; border: 1px solid var(--border); border-radius: 10px; padding: 10px; }
    .sec h3 { font-size: 0.92rem; margin-bottom: 6px; color: var(--green); }
    .sec.bad h3 { color: var(--red); }
    ul { padding-left: 18px; font-size: 0.85rem; line-height: 1.5; }
    .empty { text-align: center; color: var(--muted); padding: 30px; grid-column: 1 / -1; }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>SMA Bundle Radar (Tech + Fundamental)</h1>
      <div class="meta" id="updated">डेटा लोड होत आहे...</div>
    </div>
    <div class="meta">₹80–₹1,000 | MCap ₹2k–20k Cr</div>
  </header>

  <div class="stats">
    <div class="stat"><div class="lbl">Scanned</div><div class="val" id="sTotal">-</div></div>
    <div class="stat"><div class="lbl">Matched</div><div class="val green-txt" id="sMatch">-</div></div>
    <div class="stat"><div class="lbl">Trap Risk</div><div class="val red-txt" id="sTrap">-</div></div>
  </div>

  <div class="controls">
    <input id="search" type="text" placeholder="Stock शोधा (उदा. IOC)..." />
    <select id="flagFilter">
      <option value="ALL">सर्व Flags</option>
      <option value="GENUINE_WATCH">Genuine Watch</option>
      <option value="TRAP_RISK">Trap Risk</option>
    </select>
  </div>

  <div class="copy-box">
    <div class="copy-head">
      <strong style="font-size:0.9rem;">Copy-Paste Symbols List (एकाखाली एक)</strong>
      <button class="copy-btn" id="copyBtn" type="button">Copy All</button>
    </div>
    <textarea id="symbolBox" readonly placeholder="Symbols येथे दिसतील..."></textarea>
  </div>

  <div class="grid" id="list"></div>

  <div class="modal-bg" id="modalBg">
    <div class="modal" id="modalBox"></div>
  </div>

  <script>
    let allStocks = [];

    function openReport(sym) {
      const s = allStocks.find(x => x.symbol === sym);
      if (!s) return;

      const goodHtml = (s.good_points || []).length
        ? s.good_points.map(g => `<li>${g.title} — <strong>Impact: ${g.impact}</strong></li>`).join("")
        : "<li>डेटा मर्यादित</li>";
      const badHtml = (s.bad_points || []).length
        ? s.bad_points.map(b => `<li>${b.title} — <strong>Impact: ${b.impact}</strong></li>`).join("")
        : "<li>मोठा धोका नोंदवलेला नाही</li>";
      const peersTxt = (s.peers || []).length ? s.peers.join(", ") : "उपलब्ध नाहीत";
      const tvUrl = `https://www.tradingview.com/chart/?symbol=NSE:${s.symbol}`;

      document.getElementById("modalBox").innerHTML = `
        <div class="modal-head">
          <div>
            <h2>${s.symbol} — Fundamental & Technical Report</h2>
            <div class="meta">${s.sector || "General"} | ${s.fundamental_verdict || ""}</div>
          </div>
          <button class="close-btn" id="closeModal" type="button">बंद करा ✕</button>
        </div>

        <div class="sec">
          <h3>हा Stock का निवडला गेला? (Selection Reason)</h3>
          <div style="font-size:0.86rem;line-height:1.45;">${s.selection_reason || s.reason || "-"}</div>
        </div>

        <div class="sec">
          <h3>मुख्य आर्थिक आकडे (Key Metrics)</h3>
          <div class="row">
            <div><span class="lbl">Price:</span> <strong>₹${s.price ?? "-"}</strong></div>
            <div><span class="lbl">MCap:</span> <strong>${s.mcap_cr ? "₹" + s.mcap_cr + " Cr" : "-"}</strong></div>
            <div><span class="lbl">P/E:</span> <strong>${s.pe ?? "-"}</strong></div>
            <div><span class="lbl">ROE:</span> <strong>${s.roe_pct != null ? s.roe_pct + "%" : "-"}</strong></div>
            <div><span class="lbl">Revenue YoY:</span> <strong>${s.rev_yoy_pct != null ? s.rev_yoy_pct + "%" : "-"}</strong></div>
            <div><span class="lbl">Profit YoY / QoQ:</span> <strong>${s.profit_yoy_pct ?? "-"}% / ${s.profit_qoq_pct ?? "-"}%</strong></div>
            <div><span class="lbl">Cashflow (OCF):</span> <strong>${s.ocf_status || "-"}</strong></div>
            <div><span class="lbl">Loan / Debt:</span> <strong>${s.debt_trend || "-"}</strong></div>
          </div>
          <div style="font-size:0.84rem;"><span class="lbl">Peers (समान क्षेत्र):</span> <strong>${peersTxt}</strong></div>
        </div>

        <div class="sec">
          <h3>चांगल्या बाबी (Good Signs & Impact)</h3>
          <ul>${goodHtml}</ul>
        </div>

        <div class="sec bad">
          <h3>धोके / कमकुवत बाबी (Bad Signs & Impact)</h3>
          <ul>${badHtml}</ul>
        </div>

        <a class="btn" href="${tvUrl}" target="_blank" rel="noopener">TradingView Chart उघडा ↗</a>
      `;

      document.getElementById("modalBg").classList.add("open");
      document.getElementById("closeModal").addEventListener("click", () => {
        document.getElementById("modalBg").classList.remove("open");
      });
    }

    function render() {
      const q = document.getElementById("search").value.trim().toUpperCase();
      const fl = document.getElementById("flagFilter").value;
      const list = document.getElementById("list");
      const box = document.getElementById("symbolBox");

      const filtered = allStocks.filter(s => {
        const matchQ = !q || (s.symbol || "").toUpperCase().includes(q);
        const matchF = fl === "ALL" || s.flag === fl;
        return matchQ && matchF;
      });

      box.value = filtered.map(s => "NSE:" + s.symbol).join("\n");

      if (!filtered.length) {
        list.innerHTML = `<div class="empty">सध्या कोणताही stock filter मध्ये बसला नाही.</div>`;
        return;
      }

      list.innerHTML = filtered.map(s => {
        const isTrap = s.flag === "TRAP_RISK";
        const badgeCls = isTrap ? "trap" : "genuine";
        const badgeTxt = isTrap ? "TRAP RISK" : (s.fundamental_verdict || "GENUINE WATCH");
        const dist = Number(s.dist_200_pct ?? 0);
        const distCls = dist >= 0 ? "green-txt" : "red-txt";

        return `
          <div class="card" onclick="openReport('${s.symbol}')">
            <div class="top">
              <div class="sym">${s.symbol}</div>
              <span class="badge ${badgeCls}">${badgeTxt}</span>
            </div>
            <div class="row">
              <div><span class="lbl">Price:</span> <strong>₹${s.price ?? "-"}</strong></div>
              <div><span class="lbl">Combined:</span> <strong class="green-txt">${s.score ?? 0}/100</strong></div>
              <div><span class="lbl">Tech / Fund:</span> <strong>${s.tech_score ?? "-"} / ${s.fundamental_score ?? "-"}</strong></div>
              <div><span class="lbl">P/E:</span> <strong>${s.pe ?? "-"}</strong></div>
              <div><span class="lbl">Rev YoY:</span> <strong>${s.rev_yoy_pct != null ? s.rev_yoy_pct + "%" : "-"}</strong></div>
              <div><span class="lbl">OCF / Debt:</span> <strong>${s.ocf_status || "-"}</strong></div>
            </div>
            <div class="reason">${s.selection_reason || s.reason || "Report पाहण्यासाठी क्लिक कर."}</div>
            <div class="meta">पूर्ण Fundamental Report पाहण्यासाठी Card वर क्लिक कर ▸</div>
          </div>
        `;
      }).join("");
    }

    async function load() {
      try {
        const res = await fetch("data.json?t=" + Date.now());
        if (!res.ok) throw new Error("data.json सापडली नाही");
        const data = await res.json();
        allStocks = data.stocks || [];
        document.getElementById("updated").textContent = "Last Updated: " + (data.updated_at || "-");
        document.getElementById("sTotal").textContent = data.total_scanned ?? 0;
        document.getElementById("sMatch").textContent = data.matched ?? allStocks.length;
        document.getElementById("sTrap").textContent = allStocks.filter(x => x.flag === "TRAP_RISK").length;
        render();
      } catch (e) {
        document.getElementById("updated").textContent = "आधी Actions मधून scanner run कर.";
        document.getElementById("list").innerHTML = `<div class="empty">${e.message}</div>`;
      }
    }

    document.getElementById("modalBg").addEventListener("click", (e) => {
      if (e.target.id === "modalBg") e.target.classList.remove("open");
    });
    document.getElementById("search").addEventListener("input", render);
    document.getElementById("flagFilter").addEventListener("change", render);
    document.getElementById("copyBtn").addEventListener("click", async () => {
      const box = document.getElementById("symbolBox");
      box.select();
      try { await navigator.clipboard.writeText(box.value); } catch (_) { document.execCommand("copy"); }
      const btn = document.getElementById("copyBtn");
      btn.textContent = "Copied!";
      setTimeout(() => (btn.textContent = "Copy All"), 1500);
    });
    load();
  </script>
</body>
</html>
