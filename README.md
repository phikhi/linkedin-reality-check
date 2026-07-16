# LinkedIn Reality Check

**Ce que le dashboard LinkedIn te cache.**

Le dashboard te met les **impressions** sous le nez. Gros chiffre, dopamine. Sauf que
« vu » ne veut rien dire : quelqu'un qui scrolle sans s'arrêter est compté quand même.

Ce petit outil calcule le **vrai** signal de tes posts, à partir de tes propres
exports LinkedIn :

- le **taux d'engagement réel** (interactions ÷ impressions),
- le nombre de **clics sur ton profil pour 1000 vues** (est-ce que le post amène des
  gens vers toi, ou juste du reach creux ?),
- le tout **regroupé par thème**, pour voir quel type de contenu marche vraiment.

Spoiler fréquent : ton post le plus **vu** n'est presque jamais ton plus **engageant**.

---

## Prérequis

- Python 3.8+
- `openpyxl` : `pip install -r requirements.txt`

Aucune connexion réseau. Tes données restent 100 % en local.

## 1. Exporter tes stats depuis LinkedIn

Pour chaque post que tu veux analyser :

1. Ouvre le post → **Statistiques du post** → bouton **Exporter** (en haut à droite).
2. LinkedIn génère un fichier `SinglePostAnalytics_<Ton Nom>_<id>.xlsx`.
3. Dépose tous ces fichiers dans le dossier **`exports/`**.

> Astuce : fais-le pour tes 10-20 derniers posts. Plus tu en as, plus l'analyse par
> thème est parlante.

## 2. (Optionnel mais recommandé) Classer tes posts par thème

Copie le modèle et édite-le :

```bash
cp themes.csv.example themes.csv
```

`themes.csv` a deux colonnes : `match,theme`. Pour chaque post, si un bout de son URL
contient `match`, il est rangé dans `theme`. Exemple :

```csv
match,theme
discovery,Product
un-bon-pm,Product
tuer-les-agents,Tech & IA
ma-fille,Perso
```

(Le `match` est un simple bout de texte cherché dans l'URL du post — souvent un mot du
titre. Sensible ni à la casse ni aux accents non encodés.)

## 3. Lancer

```bash
python3 reality_check.py --themes themes.csv
# ou sans thèmes :
python3 reality_check.py
# ou avec un autre dossier :
python3 reality_check.py --dir mes_exports --themes themes.csv
```

## Ce que tu obtiens

```
=== PAR POST (trié par impressions) ===
date       thème        impr    reach  engag%  clics/1k  abo  post
2026-07-03 Tech & IA   29314    20940    0.12      1.40    6   le-meilleur-moyen-de-tue
2026-05-29 Product      3689     2484    1.46      4.61    5   quand-jarrive-sur-un-nou
2026-06-09 Product       183      113    6.01      5.46    0   demander-a-une-ia-si-ton

=== PAR THÈME (le vrai signal) ===
thème         n  impr.moy   engag%   clics/1k
Product       5   1087.00    2.90       4.32
Tech & IA     7   8092.00    0.85       3.78
```

Lis-le comme ça : le thème « Tech & IA » fait **8092** impressions de moyenne mais
**0,85 %** d'engagement. « Product » fait **7× moins** de reach... et **3,4× plus**
d'engagement. Le reach est un piège : c'est la métrique que LinkedIn met en avant
parce qu'elle te fait revenir poster, pas parce qu'elle compte.

Une base **SQLite** (`reality.db`) est aussi écrite : si tu veux creuser, requête-la
toi-même.

## Les métriques, vite fait

| Colonne | Ce que c'est | Pourquoi ça compte |
|---|---|---|
| `impr` | Impressions (le chiffre que LinkedIn célèbre) | Vanité si tu t'arrêtes là |
| `reach` | Membres réellement touchés (uniques) | Reach « propre », sans les vues répétées |
| `engag%` | Interactions ÷ impressions | Est-ce que les gens **réagissent** ? |
| `clics/1k` | Clics sur ton profil pour 1000 vues | Est-ce que le post t'amène des **gens**, pas juste des yeux |
| `abo` | Abonnés gagnés grâce au post | Le signal de conversion le plus dur |

## Confidentialité

Tes exports (`*.xlsx`) et la base (`reality.db`) sont **exclus du repo** par
`.gitignore`. Rien de tes données ne part sur GitHub. C'est ton analyse, sur ta
machine.

## Licence

MIT — fais-en ce que tu veux.
