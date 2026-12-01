import shutil
from pathlib import Path

SIM_FILE = Path("docs/simulateur.html")
BACKUP_FILE = Path("docs/simulateur_avant_leviers.html")

if not BACKUP_FILE.exists():
    shutil.copy2(SIM_FILE, BACKUP_FILE)

html = BACKUP_FILE.read_text(encoding="utf-8")

CARTE_HTML = """      <!-- 2bis. LEVIERS ADDITIONNELS OPEN DATA & POLITIQUE -->
      <div class="card" id="extraLeversCard">
        <h2>
          <span>2bis. Leviers additionnels (Open Data)</span>
          <span id="extraWeightVal" style="font-size:0.82rem;color:#2563eb;">0.75 pt</span>
        </h2>
        <div class="subtitle" style="display:flex;justify-content:space-between;align-items:center;">
          <span>Intensité par levier coché</span>
          <span>
            <button type="button" class="reset-btn" id="checkAllExtra">Tout</button>
            <button type="button" class="reset-btn" id="uncheckAllExtra">Aucun</button>
          </span>
        </div>
        <div class="slider-row">
          <input type="range" id="extraWeight" min="0" max="5" step="0.25" value="0.75" />
        </div>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_diplome" checked />
          <span><b>Diplômes :</b> sup. élevé (Centre, Gauche) / sans diplôme élevé (ED)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_csp" checked />
          <span><b>CSP :</b> Agriculteurs (Droite, ED) · Cadres (Centre, Gauche) · Ouvriers/Empl. (ED, EG)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_precarite" checked />
          <span><b>Précarité emploi :</b> supérieure à la moy. dép. (EG, ED)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_voiture" checked />
          <span><b>Mobilité voiture :</b> &gt; 80 % (Droite, ED) / &lt; 65 % (Gauche, EG, Centre)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_equip" checked />
          <span><b>Équipements &amp; services (BPE) :</b> faible accès (ED) / fort accès (Centre, Gauche)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_habitat" checked />
          <span><b>Habitat &amp; densité :</b> maisons &gt; 75 % (Droite, ED) / habitat dense (Gauche, EG)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_vacance" checked />
          <span><b>Vacance &amp; rés. secondaires :</b> vacance &gt; 12 % (ED) / rés. sec. &gt; 15 % (Droite, Centre)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_famille" checked />
          <span><b>Structure familiale :</b> personnes seules / monoparentales &gt; moy. dép. (EG, ED)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_immo" checked />
          <span><b>Prix immobilier (DVF €/m²) :</b> &gt; moy. dép. (Centre, Droite) / &lt; moy. (ED, EG)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_delinq" checked />
          <span><b>Délinquance (SSMSI) :</b> &gt; moy. dép. pour 1 000 hab. (Droite, ED)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_fisc" checked />
          <span><b>Fiscalité locale (TFB) :</b> taxe foncière &gt; moy. dép. (Droite, ED)</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_momentum" checked />
          <span><b>Momentum 2017–2024 :</b> prolonge la pente historique locale de chaque bloc</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_euro" checked />
          <span><b>Effet candidat (vs Europ. 2024) :</b> prime au bloc surperformant localement</span></label>
        <label class="toggle-row"><input type="checkbox" class="x-lever" id="x_maire" checked />
          <span><b>Ancrage municipal :</b> bonus au bloc en tête aux municipales sur la commune</span></label>
      </div>

"""

JS_EXTRA = """    let extraData = {};
    let extraMoy = {};

    function initExtraMoyennes() {
      ["taux_diplomes_sup_pct","taux_sans_diplome_pct","taux_agriculteurs_pct","taux_cadres_pct","taux_ouvriers_employes_pct","taux_emploi_precaire_pct","equipements_1000_hab","densite_hab_km2","taux_menages_seuls_pct","taux_familles_monoparentales_pct","prix_immo_m2_eur","delinquance_1000_hab","taux_tfb_pct"].forEach(k => {
        const vals = Object.values(extraData).map(d => d?.[k]).filter(v => typeof v === "number" && !isNaN(v));
        extraMoy[k] = vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : null;
      });
    }

    function calculerBonusExtra(propCom) {
      const bonus = { vote_extreme_gauche: 0, vote_gauche: 0, vote_centre: 0, vote_droite: 0, vote_extreme_droite: 0 };
      if (!propCom) return bonus;
      const w = parseFloat(document.getElementById("extraWeight")?.value) || 0;
      if (w === 0) return bonus;
      const ex = extraData[String(propCom.code_commune || "").padStart(5, "0")] || {};
      const h = propCom.historique || {};
      const on = id => document.getElementById(id)?.checked;
      const sup = k => typeof ex[k] === "number" && extraMoy[k] !== null && ex[k] > extraMoy[k];

      if (on("x_diplome")) {
        if (sup("taux_diplomes_sup_pct")) { bonus.vote_centre += w; bonus.vote_gauche += w; }
        if (sup("taux_sans_diplome_pct")) bonus.vote_extreme_droite += w;
      }
      if (on("x_csp")) {
        if (sup("taux_agriculteurs_pct")) { bonus.vote_droite += w; bonus.vote_extreme_droite += w * 0.5; }
        if (sup("taux_cadres_pct")) { bonus.vote_centre += w; bonus.vote_gauche += w * 0.75; }
        if (sup("taux_ouvriers_employes_pct")) { bonus.vote_extreme_droite += w; bonus.vote_extreme_gauche += w * 0.5; }
      }
      if (on("x_precarite") && sup("taux_emploi_precaire_pct")) { bonus.vote_extreme_gauche += w; bonus.vote_extreme_droite += w * 0.75; }
      if (on("x_voiture") && typeof ex.taux_voiture_travail_pct === "number") {
        if (ex.taux_voiture_travail_pct > 80) { bonus.vote_droite += w; bonus.vote_extreme_droite += w; }
        else if (ex.taux_voiture_travail_pct < 65) { bonus.vote_gauche += w; bonus.vote_extreme_gauche += w * 0.75; bonus.vote_centre += w * 0.5; }
      }
      if (on("x_equip") && typeof ex.equipements_1000_hab === "number" && extraMoy.equipements_1000_hab !== null) {
        if (ex.equipements_1000_hab < extraMoy.equipements_1000_hab) bonus.vote_extreme_droite += w;
        else bonus.vote_centre += w * 0.75;
      }
      if (on("x_habitat") && typeof ex.taux_maisons_pct === "number") {
        if (ex.taux_maisons_pct > 75) { bonus.vote_droite += w * 0.75; bonus.vote_extreme_droite += w * 0.75; }
        else if (ex.taux_maisons_pct < 55) { bonus.vote_gauche += w; bonus.vote_extreme_gauche += w; }
      }
      if (on("x_vacance")) {
        if (typeof ex.taux_logements_vacants_pct === "number" && ex.taux_logements_vacants_pct > 12) bonus.vote_extreme_droite += w;
        if (typeof ex.taux_residences_secondaires_pct === "number" && ex.taux_residences_secondaires_pct > 15) { bonus.vote_droite += w * 0.75; bonus.vote_centre += w * 0.75; }
      }
      if (on("x_famille") && (sup("taux_menages_seuls_pct") || sup("taux_familles_monoparentales_pct"))) {
        bonus.vote_extreme_gauche += w * 0.75; bonus.vote_extreme_droite += w * 0.5;
      }
      if (on("x_immo") && typeof ex.prix_immo_m2_eur === "number" && extraMoy.prix_immo_m2_eur !== null) {
        if (ex.prix_immo_m2_eur > extraMoy.prix_immo_m2_eur) { bonus.vote_centre += w; bonus.vote_droite += w; }
        else { bonus.vote_extreme_droite += w * 0.75; bonus.vote_extreme_gauche += w * 0.5; }
      }
      if (on("x_delinq") && sup("delinquance_1000_hab")) { bonus.vote_droite += w * 0.75; bonus.vote_extreme_droite += w; }
      if (on("x_fisc") && sup("taux_tfb_pct")) { bonus.vote_droite += w * 0.5; bonus.vote_extreme_droite += w * 0.75; }
      if (on("x_momentum") && h["2017"] && h["2024"]) {
        BLOCS.forEach(b => {
          if (typeof h["2017"][b.cle] === "number" && typeof h["2024"][b.cle] === "number")
            bonus[b.cle] += Math.max(-2, Math.min(2, (h["2024"][b.cle] - h["2017"][b.cle]) / 10)) * w;
        });
      }
      if (on("x_euro") && ex.euro2024 && h["2024"]) {
        BLOCS.forEach(b => {
          const ecart = (h["2024"][b.cle] || 0) - (ex.euro2024[b.cle] || 0);
          if (ecart > 3) bonus[b.cle] += Math.min(2, ecart / 8) * w;
        });
      }
      if (on("x_maire") && ex.bloc_municipal && bonus[ex.bloc_municipal] !== undefined) bonus[ex.bloc_municipal] += w;
      return bonus;
    }

    function formatExtraTooltip(propCom) {
      const ex = extraData[String(propCom?.code_commune || "").padStart(5, "0")];
      if (!ex) return "";
      return `<div class="insee-meta">Sup: ${ex.taux_diplomes_sup_pct ?? "—"}% · Agri: ${ex.taux_agriculteurs_pct ?? "—"}% · Voit: ${ex.taux_voiture_travail_pct ?? "—"}% · Immo: ${ex.prix_immo_m2_eur ?? "—"}€/m² · TFB: ${ex.taux_tfb_pct ?? "—"}%</div>`;
    }
"""

JS_EVENTS = """    document.getElementById("extraWeight").addEventListener("input", e => {
      const v = parseFloat(e.target.value);
      document.getElementById("extraWeightVal").textContent = v + " pt" + (v > 1 ? "s" : "");
      simuler();
    });
    document.querySelectorAll(".x-lever").forEach(el => el.addEventListener("change", simuler));
    document.getElementById("checkAllExtra").addEventListener("click", () => { document.querySelectorAll(".x-lever").forEach(el => el.checked = true); simuler(); });
    document.getElementById("uncheckAllExtra").addEventListener("click", () => { document.querySelectorAll(".x-lever").forEach(el => el.checked = false); simuler(); });
"""

html = html.replace("      <!-- 3. OPTIONS DE REPORTS 2ND TOUR -->", CARTE_HTML + "      <!-- 3. OPTIONS DE REPORTS 2ND TOUR -->", 1)
html = html.replace("    let moyRevenuDep = null;", "    let moyRevenuDep = null;\n" + JS_EXTRA, 1)
html = html.replace("function simulerCommuneT1(d24) {", "function simulerCommuneT1(d24, propCom) {\n      const bonusExtra = calculerBonusExtra(propCom);", 1)
html = html.replace("base + deltas[b.cle] + bonusInsee[b.cle]", "base + deltas[b.cle] + bonusInsee[b.cle] + bonusExtra[b.cle]", 1)
html = html.replace("const simT1 = simulerCommuneT1(d24);", "const simT1 = simulerCommuneT1(d24, p);", 1)
html = html.replace("` + lignes + inseeLine", "` + lignes + inseeLine + formatExtraTooltip(p)", 1)
html = html.replace('    document.getElementById("resetBtn").addEventListener("click", () => {', JS_EVENTS + '\n    document.getElementById("resetBtn").addEventListener("click", () => {', 1)
html = html.replace('document.getElementById("inseeWeightVal").textContent = "0 pt";', 'document.getElementById("inseeWeightVal").textContent = "0 pt";\n      document.getElementById("extraWeight").value = 0;\n      document.getElementById("extraWeightVal").textContent = "0 pt";', 1)
html = html.replace(
    'fetch("./aveyron_communes.geojson?_=" + Date.now())\n      .then(r => r.json())\n      .then(data => {',
    'Promise.all([\n      fetch("./aveyron_communes.geojson?_=" + Date.now()).then(r => r.json()),\n      fetch("./indicateurs_supplementaires_12.json?_=" + Date.now()).then(r => r.ok ? r.json() : {}).catch(() => ({}))\n    ]).then(([data, extra]) => {\n        extraData = extra || {};\n        initExtraMoyennes();',
    1
)

assert "extraLeversCard" in html and "indicateurs_supplementaires_12.json" in html, "Échec de la greffe"
SIM_FILE.write_text(html, encoding="utf-8")
print("SUCCÈS : bloc 2bis greffé dans docs/simulateur.html")
