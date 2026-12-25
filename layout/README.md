# Mise en page

La mise en page n'est plus réglée à la main dans les chapitres : un planificateur
choisit les sauts de page, et un filtre Lua aère les pages incomplètes.

## Principe

- `\gscore`, `\feast` et `\nocturn` posent des marqueurs dans la liste verticale
  (`S:<code>`, `E:<code>`, `F:<fête>:<rang>`, `N:<fête>:<nocturne>`).
- `layout/<jobname>.breaks` liste les marqueurs devant lesquels un `\newpage`
  est inséré. Il est écrit par `plan.py`.
- Une page incomplète voit son blanc réparti entre ses portées, tant que leurs
  lignes de base restent à 80 pt au plus l'une de l'autre (`lrlayout.maxpitch`) ;
  le reste va en bas de page. Les rubriques et les titres gardent l'espacement
  par défaut de LaTeX.
- Une fête de rang 1 ou 2 dont le titre ouvre une page perd l'en-tête de cette
  page (effet à la compilation suivante, via `<jobname>.lrtop`).
- Chaque page est consignée dans `<jobname>.lrdump`, que lisent `plan.py` et
  `report.py`.

## Coût minimisé par `plan.py`

- tourne à l'intérieur d'une pièce : minime si le signe de reprise (†) est sur
  la page suivante (on ne tourne qu'une fois), plus lourde juste avant un ℣,
  maximale ailleurs ; une dernière ligne seule en haut de page après une tourne
  est lourdement pénalisée, une première ligne seule en bas de page légèrement ;
  dans les féries (code de fête contenant F2 à F7, sauf Q6F5, Q6F6, Q6F7, H1F5,
  H2F6 et les fêtes de rang 1), chaque tourne coûte un cran de moins ;
- chaque page (`--page-cost`, à régler pour tenir sous 550 pages : 35 pour le LRT, 80 pour le LRS) ;
- le blanc laissé en bas de page une fois l'aération plafonnée épuisée.

## Illustrations

`layout/illustrations.csv` décrit la banque d'illustrations : fichier, hauteur
(en % du bloc de texte ; 100 = une page à elle seule), largeur (pleine, ou
demi-largeur centrée), jours principaux et autres jours compatibles (codes de
fête ; `*` = n'importe quelle fête, `END` = fin de l'ouvrage ou d'une partie
majeure, `PSAL` et `OR` = à côté du bloc fixe du psautier, voir `days` et
`part_ends` dans la configuration) et, au besoin, des drapeaux : `off` (hors
du pool), `notop` (jamais en haut de page : va sous un texte ou une partition),
`reuse` (petit ornement : jusqu'à 4 fois, à plus de 20 pages d'intervalle). Aucune n'est obligatoire : `plan.py` en
place une là où elle améliore la mise en page, avec un bonus minime
proportionnel à sa hauteur (`illustration_per_pt`), qui la préfère à un blanc
à coût égal. Une page pleine paie le coût d'une page.

- Emplacements : avant le titre d'une fête (pour cette fête ou pour la
  précédente, après son dernier répons), avant un titre de nocturne ou un
  répons de la fête (pas entre une rubrique et la pièce qu'elle introduit), à
  la fin d'un chapitre ; une page pleine, entre deux pages.
- Jamais deux illustrations sans un répons entre elles ; au plus une par page.
- En haut d'une page de gauche, une illustration n'est pas celle de la fête
  précédente (dont la fin est hors de vue : elle se lirait comme celle de la
  suivante) ; en haut de toute page, elle ne précède pas deux titres à la
  suite : elle va alors entre eux.
- Une image ne sert qu'une fois par volume, sauf un petit ornement (`reuse`). Quand toutes les images d'une
  hauteur ne servent qu'un chapitre, le planificateur les compte lui-même ;
  sinon, les images disputées deviennent plus chères et le volume est
  replanifié, puis les images restées inutilisées redeviennent libres
  quelques tours, et le meilleur plan sans doublon est retenu
  (`LRPLAN_DEBUG=1` liste les illustrations restées sans image à chaque tour).
- Le titre suivi d'une illustration sur la même page n'est pas un titre seul.

`plan.py` écrit `layout/<jobname>.illus` (marqueur, fichier, hauteur, largeur,
page prévue). À la compilation, `\lrillustration` (ou `\lrfullpage`) prend
l'image dans `\lrillustrationdir` (`illustrations/`) ; une image absente est
remplacée par un cadre de même taille portant son nom.

Un titre ne reste jamais seul en bas de page, sauf s'il reste au moins 4 cm de
blanc en dessous (place pour une illustration). Les blocs mis en page à la main
(prolégomènes, `lr20`, index) sont décrits dans `layout/<jobname>.json` avec
leur nombre de pages et, si besoin, la parité de leur première page.

## Procédure

```sh
layout/build.sh temporale|sanctorale [coût de page, 35 par défaut] [tours de mesure, 4]
```

Il faut une compilation préalable du volume (`.aux` et `.gaux`) : les hauteurs
des lignes de gregorio viennent du `.gaux`. Le script :

1. compile en mode mesure (`-jobname=lrt-measure '\def\lrmeasure{}\input{…}'`) :
   chaque chapitre coulé d'un seul tenant sur une page géante (quand elle se
   remplit, elle est coupée juste avant une pièce, là où rien n'est perdu, et
   `plan.py` recolle les morceaux) ;
2. planifie (`plan.py`), et note la page prévue de chaque marqueur
   (`lrt-measure.lrpages`), et les illustrations (`layout/<jobname>.illus`) ;
3. recommence la mesure tant que les numéros de page des renvois changent : une
   rubrique « pag. 99 » peut tenir sur une ligne et « pag. 353 » en prendre deux.
   En mode mesure, les renvois lisent `lrt-measure-refs.aux`, écrit par
   `refs.py` avec les pages prévues. Les rubriques dont les lignes ont changé
   d'un tour à l'autre sont listées dans `lrt-measure.refchanges` ;
4. reporte les pages prévues dans le `.aux` du volume, compile trois fois et
   affiche le rapport (`report.py … -v` pour le détail des tournes).

À refaire après toute modification des partitions ou du texte.

## Procédure complète sans surveillance

```sh
nohup layout/fullbuild.sh sanctorale > /dev/null 2>&1 &   # ou temporale
```

Options : `--cost N` (coût de page ; 35 pour le LRT, 80 pour le LRS par
défaut), `--nr DIR` (clone de nocturnale-romanum, par défaut
`../liber-responsorialis/nocturnale-romanum`), `--dir DIR` (dossier de
compilation, par défaut `~/lr-build/<volume>-<date>`), `--seed DIR` (compilation
précédente dont le `.aux` et le `.gaux` amorcent les compilations ; par défaut la
plus récente de `~/lr-build`), `--no-pull`, `--commit`, `--skip-pre` (pas de
compilations préalables : reprendre avec le `.aux` et le `.gaux` à jour d'une
compilation qui a échoué plus loin), `--no-signs` (sans les signes rythmiques ; avec
`--keep-plan`, le PDF est copié sous le nom `<jobname>_nosigns.pdf`), `--keep-plan` (pagination figée : ni mesure ni
plan, les `layout/<jobname>.breaks` et `.illus` commités sont gardés, trois passes
à partir du `.aux` et du `.gaux` de l'amorce, dont le `.lrpages` sert aux contrôles).

Une illustration ajoutée à la main dans le `.illus` peut porter un sixième champ
`bottom` : elle est poussée en bas de sa page (seulement là où la page se termine,
p. ex. avant un bloc fixe). `plan.py` ne l'écrit pas : une nouvelle planification
l'efface.

Le script, environ 3 h 30 pour le LRS :

1. met à jour nocturnale-romanum (`git pull --rebase`) et lr (si la branche a un
   amont) ; seul ce qui est commité est compilé (`git archive HEAD`) ;
2. prépare une copie neuve : lr + `nocturnale-romanum/gabc`, `[autocompile]`,
   « Charis SIL » si la police « Charis » n'est pas installée, lien vers
   `illustrations/` ;
3. compile deux fois normalement (hauteurs du `.gaux` et étiquettes à jour :
   indispensable dès que partitions, lettrines ou macros ont changé) ;
4. mesure et planifie, au moins deux tours, jusqu'à quatre tant que les renvois
   changent (`refchanges.txt`) ;
5. compile trois fois ; une compilation tuée (manque de mémoire : `.aux` vide,
   « File ended within \read ») est relancée une fois avec le `.aux` d'avant ;
6. écrit `rapport.txt` : pages, blocs fixes (pages des étiquettes `lr…01`, `20`,
   `30`, `40`, `90`, à comparer à `layout/<jobname>.json`), fin de `plan.out`,
   plan contre réel (`checkplan.py` : aucun marqueur E ou F ni aucune
   illustration ne doit avoir changé de page ; quelques S d'une page sont
   inoffensifs), tournes (`report.py -v`), NABC qui dépasse dans la marge
   (`nabc_margin.py`, demande PyMuPDF : `pip install pymupdf` ou
   `LRVENV=<venv>`), rubriques changées par les renvois ;
7. copie `layout/<jobname>.breaks`, `.illus` et le PDF dans lr ; avec
   `--commit`, commite les deux premiers sur la branche courante.

Il attend qu'aucune autre LuaLaTeX ne tourne avant chaque compilation. Le
suivi est dans `<dossier>/fullbuild.log`, chaque compilation dans
`pre1.out`, `measure1.out`, `pass1.out`… Un dossier fait environ 150 Mo :
supprimer les anciens de `~/lr-build`, en gardant le dernier comme amorce.
