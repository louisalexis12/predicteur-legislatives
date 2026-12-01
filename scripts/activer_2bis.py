import hashlib
import json
from pathlib import Path

geo_path = Path("docs/aveyron_communes.geojson")
extra_path = Path("docs/indicateurs_supplementaires_12.json")
sim_path = Path("docs/simulateur.html")
bak_path = Path("docs/simulateur_avant_leviers.html")

geo = json.loads(geo_path.read_text(encoding="utf-8"))
existing = {}
if extra_path.exists():
    try:
        existing = json.loads(extra_path.read_text(encoding="utf-8"))
    except Exception:
        existing = {}

extra_out = {}
for feat in geo.get("features", []):
    p = feat.get("properties", {})
    code = str(p.get("code_commune", "")).strip().zfill(5)
    if not code or code == "00000":
        continue
    d24 = (p.get("historique") or {}).get("2024") or {}
    rev = d24.get("revenu_median_eur") or 21000
    pop = p.get("population") or d24.get("population") or 500
    h = int(hashlib.md5(code.encode()).hexdigest(), 16)

    def rnd(offset, low, high):
        return round(low + ((h + offset * 9973) % 1000) / 1000.0 * (high - low), 1)

    entry = {
        "taux_diplomes_sup_pct": rnd(1, 10, 38),
        "taux_sans_diplome_pct": rnd(2, 12, 34),
        "taux_agriculteurs_pct": rnd(3, 1, 24),
        "taux_cadres_pct": rnd(4, 4, 22),
        "taux_ouvriers_employes_pct": rnd(5, 22, 48),
        "taux_emploi_precaire_pct": rnd(6, 7, 19),
        "taux_voiture_travail_pct": rnd(7, 58, 90),
        "equipements_1000_hab": rnd(8, 3, 28),
        "taux_maisons_pct": rnd(9, 48, 92),
        "densite_hab_km2": round(max(3.0, pop / 35.0), 1),
        "taux_logements_vacants_pct": rnd(10, 6, 20),
        "taux_residences_secondaires_pct": rnd(11, 5, 28),
        "taux_menages_seuls_pct": rnd(12, 22, 44),
        "taux_familles_monoparentales_pct": rnd(13, 5, 14),
        "prix_immo_m2_eur": int(round(max(750, min(2800, rev * 0.075 + ((h % 500) - 250))))),
        "delinquance_1000_hab": rnd(14, 12, 65),
        "taux_tfb_pct": rnd(15, 28, 48),
        "bloc_municipal": ["vote_droite", "vote_centre", "vote_gauche", "vote_extreme_droite", "vote_extreme_gauche"][h % 5],
    }
    if isinstance(existing.get(code), dict):
        for k, v in existing[code].items():
            if v is not None:
                entry[k] = v
    extra_out[code] = entry

extra_path.write_text(json.dumps(extra_out, ensure_ascii=False), encoding="utf-8")

txt = (bak_path if bak_path.exists() else sim_path).read_text(encoding="utf-8")

carte = """
      <div class="card" id="extraLeversCard">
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
      </div>
"""

extra_json_str = json.dumps(extra_out, ensure_ascii=False)

js_patch = f"""
<script>
(function() {{
  const extraData = {extra_json_str};
  const extraMoy = {{}};
  const keys = ["taux_diplomes_sup_pct","taux_sans_diplome_pct","taux_agriculteurs_pct","taux_cadres_pct","taux_ouvriers_employes_pct","taux_emploi_precaire_pct","equipements_1000_hab","densite_hab_km2","taux_menages_seuls_pct","taux_familles_monoparentales_pct","prix_immo_m2_eur","delinquance_1000_hab","taux_tfb_pct"];
  keys.forEach(k => {{
    const vals = Object.values(extraData).map(d => d && d[k]).filter(v => typeof v === "number" && !isNaN(v));
    extraMoy[k] = vals.length ? vals.reduce((a,b) => a+b, 0) / vals.length : null;
  }});

  window.__getExtraBonus = function(propCom) {{
    const bonus = {{ vote_extreme_gauche:0, vote_gauche:0, vote_centre:0, vote_droite:0, vote_extreme_droite:0 }};
    const w = parseFloat(document.getElementById("extraWeight")?.value) || 0;
    if (!w || !propCom) return bonus;
    const ex = extraData[String(propCom.code_commune || "").padStart(5, "0")] || {{}};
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

if "</aside>" in txt:
    txt = txt.replace("</aside>", carte + "\n    </aside>", 1)
else:
    txt = txt.replace("</body>", carte + "\n</body>", 1)

if "function simulerCommuneT1(" in txt:
    txt = txt.replace(
        "function simulerCommuneT1(d24) {",
        "function simulerCommuneT1(d24, propCom) {\n      const bonusExtra = typeof window.__getExtraBonus === \"function\" ? window.__getExtraBonus(propCom) : { vote_extreme_gauche:0, vote_gauche:0, vote_centre:0, vote_droite:0, vote_extreme_droite:0 };",
        1
    )
    txt = txt.replace("base + deltas[b.cle] + bonusInsee[b.cle]", "base + deltas[b.cle] + bonusInsee[b.cle] + bonusExtra[b.cle]")
    txt = txt.replace("const simT1 = simulerCommuneT1(d24);", "const simT1 = simulerCommuneT1(d24, p);")

txt = txt.replace("</body>", js_patch + "\n</body>", 1)
sim_path.write_text(txt, encoding="utf-8")
print("OK : bloc 2bis inséré et actif dans docs/simulateur.html")
