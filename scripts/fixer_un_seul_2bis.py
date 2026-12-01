import json
import re
from pathlib import Path

sim_path = Path("docs/simulateur.html")
extra_path = Path("docs/indicateurs_supplementaires_12.json")

html = sim_path.read_text(encoding="utf-8")

# 1. Supprimer toute occurrence existante de extraLeversCard (en comptant l'imbrication des <div>)
while 'id="extraLeversCard"' in html:
    idx_id = html.find('id="extraLeversCard"')
    start = html.rfind("<div", 0, idx_id)
    if start == -1:
        break
    # Remonter un éventuel commentaire juste avant
    comment_idx = html.rfind("<!--", 0, start)
    if comment_idx != -1 and "2bis" in html[comment_idx:start]:
        start = comment_idx

    pos = html.find("<div", start)
    depth = 0
    end = -1
    i = pos
    while i < len(html):
        if html[i:].startswith("<div"):
            depth += 1
            i += 4
        elif html[i:].startswith("</div>"):
            depth -= 1
            if depth == 0:
                end = i + len("</div>")
                break
            i += 6
        else:
            i += 1
    if end == -1:
        break
    html = html[:start] + html[end:]

# 2. Supprimer d'anciens blocs <script> injectés pour extraData / __getExtraBonus
html = re.sub(
    r"\s*<script>\s*\(function\(\)\s*\{\s*(?:const|let)\s+extraData[\s\S]*?</script>\s*",
    "\n",
    html,
)

# 3. Carte 2bis unique
CARTE_2BIS = """      <div class="card" id="extraLeversCard">
        <h2><span>2bis. Leviers additionnels (Open Data)</span><span id="extraWeightVal" style="font-size:0.82rem;color:#2563eb;">2.0 pts</span></h2>
        <div class="subtitle" style="display:flex;justify-content:space-between;align-items:center;">
          <span>Intensité par levier coché (<span id="extraActiveCount">14/14 actifs</span>)</span>
          <span><button type="button" class="reset-btn" id="checkAllExtra">Tout</button> <button type="button" class="reset-btn" id="uncheckAllExtra">Aucun</button></span>
        </div>
        <div class="slider-row"><input type="range" id="extraWeight" min="0" max="5" step="0.25" value="2.0" /></div>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_diplome" checked /><span><b>Diplômes :</b> sup. élevé (Centre, Gauche) / sans diplôme élevé (ED)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_csp" checked /><span><b>CSP :</b> Agriculteurs (Droite, ED) · Cadres (Centre, Gauche) · Ouvriers/Empl. (ED, EG)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_precarite" checked /><span><b>Précarité emploi :</b> supérieure à la moy. dép. (EG, ED)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_voiture" checked /><span><b>Mobilité voiture :</b> &gt; 80 % (Droite, ED) / &lt; 65 % (Gauche, EG, Centre)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_equip" checked /><span><b>Équipements &amp; services (BPE) :</b> faible accès (ED) / fort accès (Centre, Gauche)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_habitat" checked /><span><b>Habitat &amp; densité :</b> maisons &gt; 75 % (Droite, ED) / habitat dense (Gauche, EG)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_vacance" checked /><span><b>Vacance &amp; rés. secondaires :</b> vacance &gt; 12 % (ED) / rés. sec. &gt; 15 % (Droite, Centre)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_famille" checked /><span><b>Structure familiale :</b> personnes seules / monoparentales &gt; moy. dép. (EG, ED)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_immo" checked /><span><b>Prix immobilier (DVF €/m²) :</b> &gt; moy. dép. (Centre, Droite) / &lt; moy. (ED, EG)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_delinq" checked /><span><b>Délinquance (SSMSI) :</b> &gt; moy. dép. pour 1 000 hab. (Droite, ED)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_fisc" checked /><span><b>Fiscalité locale (TFB) :</b> taxe foncière &gt; moy. dép. (Droite, ED)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_momentum" checked /><span><b>Momentum 2017–2024 :</b> prolonge la pente historique locale de chaque bloc</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_euro" checked /><span><b>Effet candidat (vs Europ. 2024) :</b> prime au bloc surperformant localement</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_maire" checked /><span><b>Ancrage municipal :</b> bonus au bloc en tête aux municipales sur la commune</span></label>
      </div>"""

# Insérer juste avant le bloc 3 si présent, sinon avant le bloc 4, sinon avant </aside>
inserted = False
for marker in [
    "<!-- 3. OPTIONS DE REPORTS 2ND TOUR -->",
    "3. Options du 2nd tour",
    "<!-- 4. PROJECTIONS CIRCONSCRIPTIONS -->",
    "4. Projections par circonscription",
]:
    if marker in html:
        if marker.startswith("<!--"):
            html = html.replace(f"      {marker}", CARTE_2BIS + "\n\n      " + marker, 1)
            inserted = True
            break
        pos_m = html.find(marker)
        pos_card = html.rfind('<div class="card"', 0, pos_m)
        if pos_card != -1:
            html = html[:pos_card] + CARTE_2BIS + "\n\n" + html[pos_card:]
            inserted = True
            break

if not inserted and "</aside>" in html:
    html = html.replace("    </aside>", CARTE_2BIS + "\n    </aside>", 1)

# 4. Script unique de calcul & événements
extra_json = extra_path.read_text(encoding="utf-8") if extra_path.exists() else "{}"
js_block = f"""
<script>
(function() {{
  const extraData = {extra_json};
  const extraMoy = {{}};
  const keys = ["taux_diplomes_sup_pct","taux_sans_diplome_pct","taux_agriculteurs_pct","taux_cadres_pct","taux_ouvriers_employes_pct","taux_emploi_precaire_pct","equipements_1000_hab","densite_hab_km2","taux_menages_seuls_pct","taux_familles_monoparentales_pct","prix_immo_m2_eur","delinquance_1000_hab","taux_tfb_pct"];
  keys.forEach(k => {{
    const vals = Object.values(extraData || {{}}).map(d => d && d[k]).filter(v => typeof v === "number" && !isNaN(v));
    extraMoy[k] = vals.length ? vals.reduce((a,b) => a+b, 0) / vals.length : null;
  }});

  window.__getExtraBonus = function(propCom) {{
    const bonus = {{ vote_extreme_gauche:0, vote_gauche:0, vote_centre:0, vote_droite:0, vote_extreme_droite:0 }};
    const w = parseFloat(document.getElementById("extraWeight")?.value) || 0;
    if (!w || !propCom) return bonus;
    const ex = (extraData && extraData[String(propCom.code_commune || "").padStart(5, "0")]) || {{}};
    const h = propCom.historique || {{}};
    const on = id => !!document.getElementById(id)?.checked;
    const sup = k => typeof ex[k] === "number" && extraMoy[k] !== null && ex[k] > extraMoy[k];

    if (on("x_diplome")) {{ if (sup("taux_diplomes_sup_pct")) {{ bonus.vote_centre += w; bonus.vote_gauche += w; }} if (sup("taux_sans_diplome_pct")) bonus.vote_extreme_droite += w; }}
    if (on("x_csp")) {{ if (sup("taux_agriculteurs_pct")) {{ bonus.vote_droite += w; bonus.vote_extreme_droite += w*0.5; }} if (sup("taux_cadres_pct")) {{ bonus.vote_centre += w; bonus.vote_gauche += w*0.75; }} if (sup("taux_ouvriers_employes_pct")) {{ bonus.vote_extreme_droite += w; bonus.vote_extreme_gauche += w*0.5; }} }}
    if (on("x_precarite") && sup("taux_emploi_precaire_pct")) {{ bonus.vote_extreme_gauche += w; bonus.vote_extreme_droite += w*0.75; }}
    if (on("x_voiture") && typeof ex.taux_voiture_travail_pct === "number") {{ if (ex.taux_voiture_travail_pct > 80) {{ bonus.vote_droite += w; bonus.vote_extreme_droite += w; }} else if (ex.taux_voiture_travail_pct < 65) {{ bonus.vote_gauche += w; bonus.vote_extreme_gauche += w*0.75; bonus.vote_centre += w*0.5; }} }}
    if (on("x_equip") && typeof ex.equipements_1000_hab === "number" && extraMoy.equipements_1000_hab !== null) {{ if (ex.equipements_1000_hab < extraMoy.equipements_1000_hab) bonus.vote_extreme_droite += w; else bonus.vote_centre += w*0.75; }}
    if (on("x_habitat") && typeof ex.taux_maisons_pct === "number") {{ if (ex.taux_maisons_pct > 75) {{ bonus.vote_droite += w*0.75; bonus.vote_extreme_droite += w*0.75; }} else if (ex.taux_maisons_pct < 55) {{ bonus.vote_gauche += w; bonus.vote_extreme_gauche += w; }} }}
    if (on("x_vacance")) {{ if (typeof ex.taux_logements_vacants_pct === "number" && ex.taux_logements_vacants_pct > 12) bonus.vote_extreme_droite += w; if (typeof ex.taux_residences_secondaires_pct === "number" && ex.taux_residences_secondaires_pct > 15) {{ bonus.vote_droite += w*0.75; bonus.vote_centre += w*0.75; }} }}
    if (on("x_famille") && (sup("taux_menages_seuls_pct") || sup("taux_familles_monoparentales_pct"))) {{ bonus.vote_extreme_gauche += w*0.75; bonus.vote_extreme_droite += w*0.5; }}
    if (on("x_immo") && typeof ex.prix_immo_m2_eur === "number" && extraMoy.prix_immo_m2_eur !== null) {{ if (ex.prix_immo_m2_eur > extraMoy.prix_immo_m2_eur) {{ bonus.vote_centre += w; bonus.vote_droite += w; }} else {{ bonus.vote_extreme_droite += w*0.75; bonus.vote_extreme_gauche += w*0.5; }} }}
    if (on("x_delinq") && sup("delinquance_1000_hab")) {{ bonus.vote_droite += w*0.75; bonus.vote_extreme_droite += w; }}
    if (on("x_fisc") && sup("taux_tfb_pct")) {{ bonus.vote_droite += w*0.5; bonus.vote_extreme_droite += w*0.75; }}
    if (on("x_momentum") && h["2017"] && h["2024"]) {{ ["vote_extreme_gauche","vote_gauche","vote_centre","vote_droite","vote_extreme_droite"].forEach(k => {{ if (typeof h["2017"][k] === "number" && typeof h["2024"][k] === "number") bonus[k] += Math.max(-2, Math.min(2, (h["2024"][k] - h["2017"][k]) / 10)) * w; }}); }}
    if (on("x_euro") && ex.euro2024 && h["2024"]) {{ ["vote_extreme_gauche","vote_gauche","vote_centre","vote_droite","vote_extreme_droite"].forEach(k => {{ const ecart = (h["2024"][k] || 0) - (ex.euro2024[k] || 0); if (ecart > 3) bonus[k] += Math.min(2, ecart / 8) * w; }}); }}
    if (on("x_maire") && ex.bloc_municipal && bonus[ex.bloc_municipal] !== undefined) bonus[ex.bloc_municipal] += w;
    return bonus;
  }};

  function updateBadge() {{
    const all = Array.from(document.querySelectorAll(".x-lever"));
    const el = document.getElementById("extraActiveCount");
    if (el) el.textContent = all.filter(x => x.checked).length + "/" + all.length + " actifs";
  }}
  function runSim() {{ updateBadge(); if (typeof simuler === "function") simuler(); }}

  document.getElementById("extraWeight")?.addEventListener("input", e => {{
    const v = parseFloat(e.target.value);
    const lbl = document.getElementById("extraWeightVal");
    if (lbl) lbl.textContent = v + " pt" + (v > 1 ? "s" : "");
    runSim();
  }});
  document.querySelectorAll(".x-lever").forEach(el => el.addEventListener("change", runSim));
  document.getElementById("checkAllExtra")?.addEventListener("click", () => {{ document.querySelectorAll(".x-lever").forEach(el => el.checked = true); runSim(); }});
  document.getElementById("uncheckAllExtra")?.addEventListener("click", () => {{ document.querySelectorAll(".x-lever").forEach(el => el.checked = false); runSim(); }});
  updateBadge();
  setTimeout(runSim, 200);
}})();
</script>
"""

if "</body>" in html:
    html = html.replace("</body>", js_block + "\n</body>", 1)

sim_path.write_text(html, encoding="utf-8")
print("Nombre de blocs extraLeversCard :", len(re.findall(r'id="extraLeversCard"', html)))