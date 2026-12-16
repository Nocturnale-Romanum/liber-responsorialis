# Mise en page

La mise en page n'est plus réglée à la main dans les chapitres : un planificateur
choisit les sauts de page, et un filtre Lua aère les pages incomplètes.

## Principe

- `\gscore`, `\feast` et `\nocturn` posent des marqueurs dans la liste verticale
  (`S:<code>`, `E:<code>`, `F:<fête>:<rang>`, `N:<fête>:<nocturne>`).
- `layout/<jobname>.breaks` liste les marqueurs devant lesquels un `\newpage`
  est inséré. Il est écrit par `plan.py`.
- Une page incomplète voit son blanc réparti entre ses lignes, à raison de 8 mm
  au plus par intervalle (`lrlayout.cap`) ; le reste va en bas de page.
- Une fête de rang 1 ou 2 dont le titre ouvre une page perd l'en-tête de cette
  page (effet à la compilation suivante, via `<jobname>.lrtop`).
- Chaque page est consignée dans `<jobname>.lrdump`, que lisent `plan.py` et
  `report.py`.

## Coût minimisé par `plan.py`

- tourne à l'intérieur d'une pièce : minime si le signe de reprise (†) est sur
  la page suivante (on ne tourne qu'une fois), plus lourde juste avant un ℣,
  maximale ailleurs ; une dernière ligne seule en haut de page après une tourne
  est lourdement pénalisée, une première ligne seule en bas de page légèrement ;
- chaque page (`--page-cost`, à régler pour tenir sous 550 pages, si possible 520) ;
- le blanc laissé en bas de page une fois l'aération plafonnée épuisée.

Un titre ne reste jamais seul en bas de page. Les blocs mis en page à la main
(prolégomènes, `lr20`, index) sont décrits dans `layout/<jobname>.json` avec
leur nombre de pages et, si besoin, la parité de leur première page.

## Procédure

```sh
# 1. mesure : chaque chapitre coulé d'un seul tenant, sans sauts planifiés
lualatex -jobname=lrt-measure '\def\lrmeasure{}\input{liber-responsorialis_temporale}'
# 2. planification
python3 layout/plan.py lrt-measure.lrdump --job liber-responsorialis_temporale \
    --config layout/liber-responsorialis_temporale.json
# 3. compilation normale, deux fois (renvois de pages, en-têtes)
lualatex liber-responsorialis_temporale && lualatex liber-responsorialis_temporale
# 4. contrôle
python3 layout/report.py liber-responsorialis_temporale.lrdump -v
```

Les hauteurs de lignes de gregorio dépendent du `.gaux` de la passe précédente :
avant la mesure, copier `liber-responsorialis_temporale.gaux` en
`lrt-measure.gaux` (ou compiler deux fois en mode mesure).

À refaire après toute modification des partitions ou du texte.
