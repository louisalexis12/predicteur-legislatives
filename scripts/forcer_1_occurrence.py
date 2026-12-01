import re
from pathlib import Path

sim_path = Path("docs/simulateur.html")
html = sim_path.read_text(encoding="utf-8", errors="replace")

# 1. Supprimer toute carte extraLeversCard complète (en comptant les <div> imbriquées)
while "extraLeversCard" in html:
    idx_id = html.find("extraLeversCard")
    start = html.rfind("<div", 0, idx_id)
    if start == -1:
        break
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
    if end == -1:
        break
    html = html[:start] + html[end:]

# 2. Supprimer toute ligne résiduelle contenant un identifiant du bloc 2bis
tokens_2bis = [
    "extraLeversCard", "extraWeight", "extraWeightVal", "extraActiveCount",
    "checkAllExtra", "uncheckAllExtra", "2bis. Leviers additionnels",
    "x_diplome", "x_csp", "x_precarite", "x_voiture", "x_equip",
    "x_habitat", "x_vacance", "x_famille", "x_immo", "x_delinq",
    "x_fisc", "x_momentum", "x_euro", "x_maire"
]
cleaned_lines = []
for line in html.splitlines(keepends=True):
    if any(tok in line for tok in tokens_2bis):
        continue
    cleaned_lines.append(line)
html = "".join(cleaned_lines)

# Nettoyer les marqueurs START_2BIS_PATCH / END_2BIS_PATCH orphelins
html = re.sub(r"<!--\s*(?:START|END)_2BIS_PATCH\s*-->\s*\n?", "", html)

# 3. Carte 2bis unique
carte_2bis = """      <div class="card" id="extraLeversCard">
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

# 4. Insérer une seule fois entre le bloc 2 et le bloc 3
inserted = False
for anchor in [
    "<!-- 3. OPTIONS DE REPORTS 2ND TOUR -->",
    "3. Options du 2nd tour",
    "3. Reports de voix",
]:
    if anchor in html:
        if anchor.startswith("<!--"):
            html = html.replace(f"      {anchor}", carte_2bis + "\n      " + anchor, 1)
            inserted = True
            break
        idx_t = html.find(anchor)
        idx_c = html.rfind('<div class="card"', 0, idx_t)
        if idx_c != -1:
            html = html[:idx_c] + carte_2bis + "\n" + html[idx_c:]
            inserted = True
            break

if not inserted and "</aside>" in html:
    html = html.replace("    </aside>", carte_2bis + "\n    </aside>", 1)

sim_path.write_text(html, encoding="utf-8")
print("Occurrences de x_diplome restantes :", html.count("x_diplome"))
print("Occurrences de extraLeversCard :", html.count("extraLeversCard"))