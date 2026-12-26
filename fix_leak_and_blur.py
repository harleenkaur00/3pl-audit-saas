# 1. Mask order_id inside d["calculation"] in backend/app/main.py when locked
mp = "backend/app/main.py"
ms = open(mp, encoding="utf-8").read()
old_mask = '''    if is_locked:
        for d in report["details"]:
            d["order_id"] = "ORD-**** (Pro)"'''
new_mask = '''    if is_locked:
        for d in report["details"]:
            orig_oid = str(d["order_id"])
            if "calculation" in d and d["calculation"]:
                d["calculation"] = d["calculation"].replace(orig_oid, "ORD-****")
            d["order_id"] = "ORD-**** (Pro)"'''
assert old_mask in ms, "Backend mask block not found"
open(mp, "w", encoding="utf-8").write(ms.replace(old_mask, new_mask, 1))

# 2. Replace plain locked email text with a realistic blurred Dispute Email + Unlock overlay in frontend/index.html
fp = "frontend/index.html"
fs = open(fp, encoding="utf-8").read()

old_email_box = '''<div id="email-claim-box" style="display:none;margin-bottom:1.5rem;"><label>📧 Ready-to-Send 3PL Dispute Email</label><textarea id="dispute-email-text" rows="5" readonly style="background:#f8fafc;font-family:monospace;font-size:.82rem;"></textarea><button onclick="copyDisputeEmail()" style="margin-top:.5rem;background:#0f172a;color:#fff;border:none;padding:.55rem 1rem;border-radius:.5rem;font-weight:700;cursor:pointer;">📋 Copy Dispute Email</button></div>'''

new_email_box = '''<div id="email-claim-box" style="display:none;margin-bottom:1.5rem;">
  <label>📧 Ready-to-Send 3PL Dispute Email</label>
  <div style="position:relative;border:1px solid #cbd5e1;border-radius:.65rem;overflow:hidden;background:#f8fafc;">
    <textarea id="dispute-email-text" rows="5" readonly style="border:none;background:transparent;font-family:monospace;font-size:.82rem;resize:none;display:block;"></textarea>
    <div id="email-blur-overlay" style="display:none;position:absolute;inset:0;backdrop-filter:blur(4px);background:rgba(248,250,252,.65);align-items:center;justify-content:center;">
      <button onclick="promptUpgrade()" style="background:#4f46e5;color:#fff;border:none;padding:.65rem 1.25rem;border-radius:.6rem;font-weight:800;cursor:pointer;box-shadow:0 8px 20px rgba(79,70,229,.3);">🔒 Unlock Full Dispute Email (Pro)</button>
    </div>
  </div>
  <button id="copy-email-btn" onclick="copyDisputeEmail()" style="margin-top:.5rem;background:#0f172a;color:#fff;border:none;padding:.55rem 1rem;border-radius:.5rem;font-weight:700;cursor:pointer;">📋 Copy Dispute Email</button>
</div>'''

assert old_email_box in fs, "Email box HTML not found"
fs = fs.replace(old_email_box, new_email_box, 1)

old_gate_js = '''  if (!ok) {
    g.style.background = "#fef2f2";
    g.style.borderColor = "#fecaca";
    g.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:1rem;"><div><strong style="color:#991b1b;">🔒 ${currentUser ? "Free Trial Used (1 of 1) — Upgrade to Pro" : "Create Account or Log In to Unlock 1st Free Audit"}</strong><p style="font-size:.85rem;color:#b91c1c;">Click below to upgrade and unlock full Order IDs, Dispute CSV & Claim Email.</p></div><div style="display:flex;gap:.5rem;flex-wrap:wrap;"><button class="unlock-btn" style="background:#64748b" onclick="promptUpgrade()">🔒 Download Dispute CSV</button><button class="unlock-btn" style="background:#4f46e5" onclick="openProModal()">💳 Upgrade Pro</button></div></div>`;
    document.getElementById("dispute-email-text").value = "🔒 Upgrade to AuditFlow Pro ($49/mo or ₹2,999/mo) to unlock the itemized Order ID claim email template for your 3PL account manager.";
    document.getElementById("email-claim-box").style.display = "block";
  } else {
    g.style.background = "#ecfdf5";
    g.style.borderColor = "#a7f3d0";
    g.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:1rem;"><div><strong style="color:#065f46;">✅ Full Audit Breakdown Unlocked!</strong><p style="font-size:.85rem;color:#047857;">Download the Dispute CSV and copy your claim email below.</p></div><button class="unlock-btn" onclick="downloadCSV()">⬇ Download Dispute CSV</button></div>`;
    document.getElementById("dispute-email-text").value = "Subject: Invoice Discrepancy Claim (" + d.discrepancies_found + " Orders)\n\nHi Team,\n\nWe identified " + d.discrepancies_found + " billing discrepancies totaling " + fmtMoney(d.total_recoverable_usd) + ". Please find the itemized Order ID breakdown attached and issue a credit note.\n\nRegards,";
    document.getElementById("email-claim-box").style.display = "block";
  }'''

new_gate_js = '''  const emailText = "Subject: Invoice Discrepancy & Credit Note Claim (" + d.discrepancies_found + " Orders)\n\nHi Billing & Account Team,\n\nDuring our warehouse invoice reconciliation, we identified " + d.discrepancies_found + " billing discrepancies totaling " + fmtMoney(d.total_recoverable_usd) + " across duplicate order charges, contracted pick-fee variances, and weight slab calculations.\n\nPlease review the attached itemized Order ID CSV and issue a credit note on our next billing cycle.\n\nBest regards,";
  document.getElementById("dispute-email-text").value = emailText;
  document.getElementById("email-claim-box").style.display = "block";
  if (!ok) {
    g.style.background = "#fef2f2";
    g.style.borderColor = "#fecaca";
    g.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:1rem;"><div><strong style="color:#991b1b;">🔒 ${currentUser ? "Free Trial Used (1 of 1) — Upgrade to Pro" : "Create Account or Log In to Unlock 1st Free Audit"}</strong><p style="font-size:.85rem;color:#b91c1c;">Click below to upgrade and unlock full Order IDs, Dispute CSV & Claim Email.</p></div><div style="display:flex;gap:.5rem;flex-wrap:wrap;"><button class="unlock-btn" style="background:#64748b" onclick="promptUpgrade()">🔒 Download Dispute CSV</button><button class="unlock-btn" style="background:#4f46e5" onclick="openProModal()">💳 Upgrade Pro</button></div></div>`;
    document.getElementById("email-blur-overlay").style.display = "flex";
    document.getElementById("copy-email-btn").innerText = "🔒 Copy Dispute Email (Pro)";
  } else {
    g.style.background = "#ecfdf5";
    g.style.borderColor = "#a7f3d0";
    g.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:1rem;"><div><strong style="color:#065f46;">✅ Full Audit Breakdown Unlocked!</strong><p style="font-size:.85rem;color:#047857;">Download the Dispute CSV and copy your claim email below.</p></div><button class="unlock-btn" onclick="downloadCSV()">⬇ Download Dispute CSV</button></div>`;
    document.getElementById("email-blur-overlay").style.display = "none";
    document.getElementById("copy-email-btn").innerText = "📋 Copy Dispute Email";
  }'''

assert old_gate_js in fs, "Gate JS block not found"
fs = fs.replace(old_gate_js, new_gate_js, 1)

open(fp, "w", encoding="utf-8").write(fs)
print("Masked Order IDs in formula text & added blurred Dispute Email preview!")
