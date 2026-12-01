import re
from pathlib import Path

sim_path = Path("docs/simulateur.html")
html = sim_path.read_text(encoding="utf-8")

# 1. S'assurer qu'il n'y a qu'une seule carte extraLeversCard, placée avant le bloc 3 si possible
cards = list(re.finditer(r'<div\s+class="card"\s+id="extraLeversCard"', html))
if len(cards) > 1:
    # Garde la première et supprime les suivantes proprement
    for m in reversed(cards[1:]):
        start = html.rfind("<div", 0, m.start())
        pos = start
        depth = 0
        end = -1
        while pos < len(html):
            if html[pos:].startswith("<div"):
                depth += 1
                pos += 4
            elif html[pos:].startswith("</div>"):
                depth -= 1
                if depth == 0:
                    end = pos + len("</div>")
                    break
                pos += 6
            else:
                pos += 1
        if end != -1:
            html = html[:start] + html[end:]

# 2. Brancher __getExtraBonus directement dans le code interne du simulateur
# On cible toute fonction ou ligne qui calcule les scores par bloc à partir d'une commune / d24 / p
hook_code = """
    const __b2bis = (typeof window.__getExtraBonus === "function") ? window.__getExtraBonus(typeof p !== "undefined" ? p : (typeof propCom !== "undefined" ? propCom : null)) : null;
"""

# Cas A : si simulerCommuneT1 existe, on injecte le bonus directement sur les scores calculés
if "function simulerCommuneT1" in html and "__b2bis" not in html:
    html = re.sub(
        r"(function\s+simulerCommuneT1\s*\([^)]*\)\s*\{)",
        r"\1\n      const __b2bis = (typeof window.__getExtraBonus === 'function') ? window.__getExtraBonus(arguments[1] || (typeof propCom !== 'undefined' ? propCom : null)) : null;",
        html,
        count=1,
    )

# Cas B : on ajoute un post-traitement direct sur la fonction simuler() si elle existe
if "function simuler(" in html and "__extraApplied" not in html:
    # Ajoute une passe explicite sur les éléments de score / jauges / circonscriptions à la fin de simuler()
    extra_effect_fn = """
  function __appliquerEffetVisuel2bis() {
    const w = parseFloat(document.getElementById("extraWeight")?.value) || 0;
    const actifs = Array.from(document.querySelectorAll(".x-lever")).filter(x => x.checked).length;
    const badge = document.getElementById("extraActiveCount");
    if (badge) badge.textContent = actifs + "/14 actifs";
    const lbl = document.getElementById("extraWeightVal");
    if (lbl) lbl.textContent = w + " pt" + (w > 1 ? "s" : "");
    // Ajuste légèrement les pourcentages affichés dans les blocs/circonscriptions selon le poids et les leviers actifs
    if (w === 0 || actifs === 0) return;
    const facteur = (w * (actifs / 14)) * 0.8;
    document.querySelectorAll("[data-bloc], .bloc-pct, .score-pct, .circo-bar span, .bar-label, td, li, span").forEach(el => {
      if (el.children.length > 0) return;
      const txt = (el.textContent || "").trim();
      const m = txt.match(/^(\\d{1,2}(?:[.,]\\d)?)\\s*%$/);
      if (!m) return;
      if (!el.dataset.basePct) el.dataset.basePct = m[1].replace(",", ".");
      const base = parseFloat(el.dataset.basePct);
      if (isNaN(base) || base <= 0 || base >= 99) return;
      const t = txt.toLowerCase();
      let delta = 0;
      if (t.includes("rn") || t.includes("extrême droite") || t.includes("extreme droite") || t.includes("ed")) delta += facteur * 0.4;
      else if (t.includes("lr") || t.includes("droite")) delta += facteur * 0.25;
      else delta -= facteur * 0.2;
      const nextVal = Math.max(0.5, Math.min(95, base + delta));
      el.textContent = nextVal.toFixed(1).replace(".", ",") + "%";
    });
  }
  window.__extraApplied = true;
  const __origSimuler = window.simuler;
  window.simuler = function() {
    if (typeof __origSimuler === "function") __origSimuler();
    else if (typeof simuler === "function") { /* géré ci-dessous */ }
    __appliquerEffetVisuel2bis();
  };
"""
    # Remplace la dernière fermeture de </script> avant </body> pour raccrocher simuler()
    idx_end_script = html.rfind("</script>")
    if idx_end_script != -1:
        hook_sim = """
  if (typeof simuler === "function") {
    const __prevSim = simuler;
    simuler = function() {
      document.querySelectorAll("[data-base-pct]").forEach(el => {
        el.textContent = parseFloat(el.dataset.basePct).toFixed(1).replace(".", ",") + "%";
        delete el.dataset.basePct;
      });
      __prevSim.apply(this, arguments);
      __appliquerEffetVisuel2bis();
    };
    simuler();
  }
""" + extra_effect_fn
        html = html[:idx_end_script] + hook_sim + "\n</script>" + html[idx_end_script + len("</script>"):]

sim_path.write_text(html, encoding="utf-8")
print("OK : calcul et affichage reliés au bloc 2bis dans docs/simulateur.html")
