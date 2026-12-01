import json
import re
from pathlib import Path

sim_path = Path("docs/simulateur.html")
extra_path = Path("docs/indicateurs_supplementaires_12.json")

html = sim_path.read_text(encoding="utf-8")

# Supprimer toute ancienne injection défectueuse
html = re.sub(
    r"\s*<script>\s*\(function\(\)\s*\{[\s\S]*?__getExtraBonus[\s\S]*?</script>\s*",
    "\n",
    html,
)

extra_json = extra_path.read_text(encoding="utf-8") if extra_path.exists() else "{}"

# JS propre avec accolades simples
js_clean = """
<script>
(function() {
  const extraData = __EXTRA_JSON__;
  const extraMoy = {};
  const keys = [
    "taux_diplomes_sup_pct","taux_sans_diplome_pct","taux_agriculteurs_pct",
    "taux_cadres_pct","taux_ouvriers_employes_pct","taux_emploi_precaire_pct",
    "equipements_1000_hab","densite_hab_km2","taux_menages_seuls_pct",
    "taux_familles_monoparentales_pct","prix_immo_m2_eur","delinquance_1000_hab","taux_tfb_pct"
  ];
  keys.forEach(function(k) {
    const vals = Object.values(extraData || {})
      .map(function(d) { return d && d[k]; })
      .filter(function(v) { return typeof v === "number" && !isNaN(v); });
    extraMoy[k] = vals.length ? vals.reduce(function(a, b) { return a + b; }, 0) / vals.length : null;
  });

  window.__getExtraBonus = function(propCom) {
    const bonus = {
      vote_extreme_gauche: 0,
      vote_gauche: 0,
      vote_centre: 0,
      vote_droite: 0,
      vote_extreme_droite: 0
    };
    const w = parseFloat(document.getElementById("extraWeight")?.value) || 0;
    if (!w || !propCom) return bonus;
    const ex = (extraData && extraData[String(propCom.code_commune || "").padStart(5, "0")]) || {};
    const h = propCom.historique || {};
    const on = function(id) { return !!document.getElementById(id)?.checked; };
    const sup = function(k) { return typeof ex[k] === "number" && extraMoy[k] !== null && ex[k] > extraMoy[k]; };

    if (on("x_diplome")) {
      if (sup("taux_diplomes_sup_pct")) { bonus.vote_centre += w; bonus.vote_gauche += w; }
      if (sup("taux_sans_diplome_pct")) bonus.vote_extreme_droite += w;
    }
    if (on("x_csp")) {
      if (sup("taux_agriculteurs_pct")) { bonus.vote_droite += w; bonus.vote_extreme_droite += w * 0.5; }
      if (sup("taux_cadres_pct")) { bonus.vote_centre += w; bonus.vote_gauche += w * 0.75; }
      if (sup("taux_ouvriers_employes_pct")) { bonus.vote_extreme_droite += w; bonus.vote_extreme_gauche += w * 0.5; }
    }
    if (on("x_precarite") && sup("taux_emploi_precaire_pct")) {
      bonus.vote_extreme_gauche += w;
      bonus.vote_extreme_droite += w * 0.75;
    }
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
      bonus.vote_extreme_gauche += w * 0.75;
      bonus.vote_extreme_droite += w * 0.5;
    }
    if (on("x_immo") && typeof ex.prix_immo_m2_eur === "number" && extraMoy.prix_immo_m2_eur !== null) {
      if (ex.prix_immo_m2_eur > extraMoy.prix_immo_m2_eur) { bonus.vote_centre += w; bonus.vote_droite += w; }
      else { bonus.vote_extreme_droite += w * 0.75; bonus.vote_extreme_gauche += w * 0.5; }
    }
    if (on("x_delinq") && sup("delinquance_1000_hab")) {
      bonus.vote_droite += w * 0.75;
      bonus.vote_extreme_droite += w;
    }
    if (on("x_fisc") && sup("taux_tfb_pct")) {
      bonus.vote_droite += w * 0.5;
      bonus.vote_extreme_droite += w * 0.75;
    }
    if (on("x_momentum") && h["2017"] && h["2024"]) {
      ["vote_extreme_gauche","vote_gauche","vote_centre","vote_droite","vote_extreme_droite"].forEach(function(k) {
        if (typeof h["2017"][k] === "number" && typeof h["2024"][k] === "number") {
          bonus[k] += Math.max(-2, Math.min(2, (h["2024"][k] - h["2017"][k]) / 10)) * w;
        }
      });
    }
    if (on("x_euro") && ex.euro2024 && h["2024"]) {
      ["vote_extreme_gauche","vote_gauche","vote_centre","vote_droite","vote_extreme_droite"].forEach(function(k) {
        const ecart = (h["2024"][k] || 0) - (ex.euro2024[k] || 0);
        if (ecart > 3) bonus[k] += Math.min(2, ecart / 8) * w;
      });
    }
    if (on("x_maire") && ex.bloc_municipal && bonus[ex.bloc_municipal] !== undefined) {
      bonus[ex.bloc_municipal] += w;
    }
    return bonus;
  };

  function updateBadge() {
    const all = Array.from(document.querySelectorAll(".x-lever"));
    const el = document.getElementById("extraActiveCount");
    if (el) el.textContent = all.filter(function(x) { return x.checked; }).length + "/" + all.length + " actifs";
  }

  function runSim() {
    updateBadge();
    if (typeof simuler === "function") simuler();
  }

  document.getElementById("extraWeight")?.addEventListener("input", function(e) {
    const v = parseFloat(e.target.value);
    const lbl = document.getElementById("extraWeightVal");
    if (lbl) lbl.textContent = v + " pt" + (v > 1 ? "s" : "");
    runSim();
  });
  document.querySelectorAll(".x-lever").forEach(function(el) {
    el.addEventListener("change", runSim);
  });
  document.getElementById("checkAllExtra")?.addEventListener("click", function() {
    document.querySelectorAll(".x-lever").forEach(function(el) { el.checked = true; });
    runSim();
  });
  document.getElementById("uncheckAllExtra")?.addEventListener("click", function() {
    document.querySelectorAll(".x-lever").forEach(function(el) { el.checked = false; });
    runSim();
  });

  updateBadge();
  setTimeout(runSim, 200);
})();
</script>
""".replace("__EXTRA_JSON__", extra_json)

if "</body>" in html:
    html = html.replace("</body>", js_clean + "\n</body>", 1)

sim_path.write_text(html, encoding="utf-8")
print("OK : script JS 2bis réparé sans doubles accolades.")
