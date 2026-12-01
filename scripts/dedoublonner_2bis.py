import re
from pathlib import Path

sim_path = Path("docs/simulateur.html")
html = sim_path.read_text(encoding="utf-8")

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

# 1. Supprimer toutes les occurrences existantes de extraLeversCard (et leur commentaire éventuel)
html = re.sub(
    r"\s*(?:<!--[^\n]*2bis[^\n]*-->\s*)?<div\s+class=\"card\"\s+id=\"extraLeversCard\"[\s\S]*?</div>\s*",
    "\n",
    html,
)

# 2. Réinsérer une seule fois juste avant le bloc 3 (ou avant le bloc 4 / fin de aside)
placed = False
for anchor in [
    "<!-- 3. OPTIONS DE REPORTS 2ND TOUR -->",
    "3. Options du 2nd tour",
    "<!-- 4. PROJECTIONS CIRCONSCRIPTIONS -->",
    "4. Projections par circonscription",
]:
    if anchor in html:
        if anchor.startswith("<!--"):
            html = html.replace(f"      {anchor}", CARTE_2BIS + "\n\n      " + anchor, 1)
            placed = True
            break
        else:
            # Remonte au <div class="card"> qui contient ce titre
            idx_title = html.find(anchor)
            idx_card = html.rfind('<div class="card"', 0, idx_title)
            if idx_card != -1:
                html = html[:idx_card] + CARTE_2BIS + "\n\n" + html[idx_card:]
                placed = True
                break

if not placed and "</aside>" in html:
    html = html.replace("    </aside>", CARTE_2BIS + "\n    </aside>", 1)

sim_path.write_text(html, encoding="utf-8")
nb = len(re.findall(r'id="extraLeversCard"', html))
print(f"OK : nombre d'occurrences de extraLeversCard dans docs/simulateur.html = {nb}")