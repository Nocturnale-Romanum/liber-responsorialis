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
   (`lrt-measure.lrpages`) ;
3. recommence la mesure tant que les numéros de page des renvois changent : une
   rubrique « pag. 99 » peut tenir sur une ligne et « pag. 353 » en prendre deux.
   En mode mesure, les renvois lisent `lrt-measure-refs.aux`, écrit par
   `refs.py` avec les pages prévues. Les rubriques dont les lignes ont changé
   d'un tour à l'autre sont listées dans `lrt-measure.refchanges` ;
4. reporte les pages prévues dans le `.aux` du volume, compile trois fois et
   affiche le rapport (`report.py … -v` pour le détail des tournes).

À refaire après toute modification des partitions ou du texte.
