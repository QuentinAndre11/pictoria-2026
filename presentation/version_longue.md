# Émigrés de la Révolution & fichier central de la Sûreté : version longue

Hackathon PictorIA, Archives nationales, décembre 2026. Équipe : Nadia Lahna, Séléné Caballero, Lihui Zhu, Quentin André, Jonathan Gusching, Maud Perez.

Ce document est la version longue de l'exposé de 10 minutes (`PictorIA_2026_Emigres_Surete.odp`). Il suit le
même plan et donne tous les chiffres, les méthodes et les réserves que l'exposé n'a pas le temps de détailler. La
section 3 (chronologie de la Sûreté tirée des métadonnées) ne fait pas l'objet d'une diapo : c'est un complément. Les
chiffres viennent des notebooks du dépôt (`notebooks/`), des CSV de métadonnées et des sorties de modèles
(`outputs/`), état au 18/12/2026.

WARNING: dans ce document, tout n'a pas été relu (notamment certaines données provenant des notebooks et certaines interprétations non solicitées de la part de claude code). Pour une réutilisation, attention (nous avons été pris par le temps) !

---

## En bref

- **La question.** Que peut-on extraire de ces deux fonds pour l'analyse des archives, que les outils d'aujourd'hui
  permettent d'obtenir de façon fiable ? Pour juger la fiabilité, les métadonnées des archivistes servent de vérité
  terrain.
- **Les métadonnées de la Sûreté donnent déjà une chronologie du fichage.** Sur près de 10 000 dossiers, environ 200
  sont ouverts chaque année jusqu'en 1934, puis 1 360 en 1939. Le fichier s'arrête net en 1940, quand il est saisi.
- **Panoptic donne une typologie fiable des pages, sans rien lire.** Un quart des pages d'émigrés porte des tampons
  ou des en-têtes. Pour la Sûreté, 21 % des pages (vierges, couvertures, pages rouges) peuvent être écartées avant la
  lecture automatique.
- **YOLO a échoué, pour des raisons identifiées.** Le jeu d'entraînement contenait les zones annotées elles-mêmes,
  sans boîte : le modèle a appris qu'un tampon est du fond. Le problème vient des données : tâche difficile, peu
  d'annotations, classes déséquilibrées.
- **La chaîne HTR + LLM retrouve l'émigré du dossier sur 77 % des pages** (Mistral Small), mais sous sa forme exacte
  sur la moitié seulement. Les erreurs de lecture sont systématiques (R lu N, s long lu ff), donc corrigeables par
  rapprochement avec les métadonnées.
- **L'HTR remplace les mots rares par des mots courants.** « 30 frimaire an 3 » devient « 30 février au 3 », le
  Vaucluse devient le « département de Saucisse ». Ce sont justement les dates et les lieux qui intéressent
  l'historien.
- **Seize dossiers d'émigrés disent déjà quelque chose.** On n'y trouve aucune mention de noblesse : des
  cultivateurs, des négociants, des officiers de santé, un notaire, un capitaine marin, des religieux. Les lieux
  dessinent la basse Provence, ce qui est attendu pour des dossiers des Bouches-du-Rhône, et l'étranger est presque
  absent.

---

## 1. La question

> **Que peut-on extraire de ces deux fonds pour l'analyse des archives, que les outils d'aujourd'hui permettent
> d'obtenir de façon fiable ?**

Deux critères :

- **Intérêt pour l'analyse des archives.** Qui est visé par le dossier ? Où et quand ? Quelle décision est prise (radiation de la
  liste des émigrés, main-levée de séquestre, expulsion, refoulement) ? Et comment l'administration travaille-t-elle :
  tampons, en-têtes, empreintes digitales et photographies sont les traces matérielles du contrôle.
- **Faisabilité, mesurée.** On ne se contente pas d'impressions. Les métadonnées des archivistes (noms, dates,
  pages de chaque dossier) servent de vérité terrain : on mesure ce que les modèles retrouvent, et ce qu'ils
  ratent.

Trois étapes, appliquées aux deux corpus pour les mettre en regard :

1. **Explorer** : métadonnées, puis typologie des pages avec Panoptic.
2. **Détecter** : annotation des iconographies et des marques dans Arkindex, puis entraînement d'un détecteur YOLO.
3. **Lire** : reconnaissance d'écriture (HTR), puis extraction d'entités par un LLM à sortie structurée.

La section 7 répond à la question, case par case.

---

## 2. Les deux fonds

### 2.1 Émigrés de la Révolution (F/7/4954/3 et F/7/5618)

Dossiers de demandes de radiation de la liste des émigrés et de main-levée de séquestre, de la Révolution au Premier
Empire. Pages manuscrites numérisées en niveaux de gris, 200 dpi.

| | Bouches-du-Rhône (F/7/4954/3) | Seine (F/7/5618) |
|---|---|---|
| Pages dans Arkindex | 1 321 | 1 233 |
| Page de garde d'un dossier | chemise manuscrite « N° 217xx B. du Rhône » | fiche dactylographiée « F7 5618 / NOM / N° / Pièces x à y » |

**Métadonnées** : une ligne par dossier, soit **89 dossiers** et **105 personnes**. Elles donnent un nom (parfois
plusieurs : dossiers familiaux, mentions « épouse », « veuve », « née ») et la première image du dossier, mais
**aucune date**. Un dossier compte 15 pages en médiane (de 2 à 344).

Pour rattacher chaque page à son dossier, on trie les images par nom : un dossier va de sa première image jusqu'à la
page qui précède le dossier suivant. Chaque page a ensuite reçu dans Arkindex ses métadonnées (`page_dossier`,
`personne`, `nom`, `prenom`…).

### 2.2 Fragment du fichier central de la Sûreté (19940448)

Dossiers individuels de surveillance de la Sûreté nationale, surtout d'étrangers. Pages en couleur, 300 dpi :
manuscrits, documents dactylographiés, formulaires imprimés, fiches d'empreintes, photographies.

Le fichier central est l'un des « **fonds de Moscou** » : saisi par les Allemands en 1940, emporté ensuite par
l'Armée rouge, il a été rendu à la France entre 1994 et 2001. Il compte environ **600 000 dossiers individuels**
classés par ordre alphabétique (voir les sources en fin de document).

| | Volume |
|---|---|
| Dossiers décrits dans nos métadonnées | **9 985** dossiers, **10 078** personnes |
| Vues décrites | **154 951** (11 par dossier en médiane, de 1 à 453) |
| Tranche alphabétique | noms en **GA-** (9 946 dossiers sur 9 985), soit environ 1,7 % du fichier |
| Années couvertes | 1879 – 1942 (seuls 3 dossiers commencent après 1940) |
| Pages explorées dans Panoptic | 10 537 |
| Pages versées dans Arkindex | 260 (dossiers 1 à 20) |

Les métadonnées sont riches : nom, prénoms, variantes de nom et de prénom, surnoms (« dit »), particules, années de
début et de fin. C'est une vraie vérité terrain.

### 2.3 Nettoyage et anomalies signalées aux archivistes

Les deux CSV ont été normalisés en JSON (une personne = nom, prénom, variantes, surnom, mention, dates), puis versés
dans Arkindex comme métadonnées de page. Au passage, des anomalies ont été relevées :

| Fonds | Anomalie | Traitement |
|---|---|---|
| Émigrés | SABRAN (dossier 21741) : nom d'image abîmé (« FRAN_0451_069546_L \| http:.jpg ») | corrigé automatiquement |
| Émigrés | CHAMPCENETZ (Seine, dossier 21) : la première image appartient à une autre série et est absente | dossier sans pages, aucune mauvaise attribution |
| Émigrés | CHALIGNY (Seine, dossier 18) : numéro hors séquence | rattachement vérifié à l'œil, correct |
| Émigrés | ROUSSIN : ni numéro de dossier ni page de garde (la première page est une lettre) | rattachement plausible, à vérifier |
| Émigrés | SABATIER Jean et SADE Charles : même numéro 21744 | erreur de cote seulement |
| Émigrés | 18 trous dans la numérotation des images (Bouches-du-Rhône), dont deux de 8 et 10 numéros juste avant un début de dossier | pages non numérisées ? Le rang dans le dossier est calculé comme un rang, pas comme un écart |
| Émigrés | CHABAUD (Seine, dossier 13) : 64 pages attendues, 63 dans Arkindex (FRAN_F_7_5618_0213 manque) | signalé |
| Sûreté | 16 dossiers sans date « ( - ) », 13 dossiers sans image | journalisés |
| Sûreté | 2 notices concaténées, 3 lignes qui regroupent deux dossiers (« Dossier 2648\|Dossier 2649 ») | dédoublonnés, signalés |
| Sûreté | 79 dossiers à plusieurs personnes (« X et Y ») | découpés en plusieurs personnes |
| Sûreté | 145 découpages nom / prénom à relire (prénom en capitales absorbé dans le nom, noms composés « DE », « Y ») | liste à relire |

Aucune plage d'images de la Sûreté ne chevauche la suivante, et le nombre de vues est cohérent avec chaque plage.

---

## 3. Sûreté : ce que disent les métadonnées seules

Cette section ne fait pas l'objet d'une diapo ; elle justifie la case « Chronologie du fichage » de la section 7.
Avant de lire une seule page, l'année d'ouverture des dossiers donne une chronologie du fichage.

| Année d'ouverture | Dossiers | Vues par dossier (médiane) |
|---|---|---|
| 1930 | 234 | 16 |
| 1931 | 205 | 15 |
| 1932 | 220 | 16 |
| 1933 | 225 | 15 |
| 1934 | 225 | 15 |
| 1935 | 359 | 11 |
| 1936 | 530 | 10 |
| 1937 | 827 | 8 |
| 1938 | 925 | 8 |
| 1939 | **1 360** | 7 |
| 1940 | 745 | 6 |

**Ce qu'on observe**

- Le rythme est d'environ 200 dossiers ouverts par an de 1925 à 1934, puis il est multiplié par 6 en cinq ans
  (225 en 1934, 1 360 en 1939). Près de la moitié des dossiers datés (4 746 sur 9 969) sont ouverts entre 1935 et
  1940.
- Les dossiers deviennent plus minces : 15 à 16 vues en médiane pour ceux ouverts en 1930-1934, 7 pour ceux ouverts
  en 1939.
- Le fichier s'arrête net en 1940 : 1 480 dossiers se terminent cette année-là, 4 seulement après. C'est cohérent
  avec la saisie des archives en 1940.
- Une première marche est visible vers 1909, où le rythme passe de quelques dizaines à environ 150 dossiers par an.

**Hypothèse à confronter aux historiens**

- Le durcissement de la police des étrangers à la fin des années 1930 expliquerait la hausse générale et un fichage
  plus « de masse », avec des dossiers plus minces.

**Réserves**

- Un dossier ouvert en 1939 a eu peu de temps pour s'épaissir avant 1940 : la baisse du nombre de vues est en partie
  mécanique.
- La tranche GA- n'est pas forcément représentative du fichier entier (certains patronymes y sont surreprésentés).
- L'année de début d'un dossier n'est pas la date d'arrivée en France.

---

## 4. Panoptic : une typologie des pages sans rien lire

**Méthode.** Embeddings visuels DINOv3 de chaque page, projection en 2D (t-SNE pour les émigrés, PaCMAP pour la
Sûreté), regroupement dans Panoptic, puis interprétation des groupes à la main.

**Émigrés (Bouches-du-Rhône, 1 321 pages)**

| Famille | Pages | Part |
|---|---|---|
| Gros documents | 421 | 32 % |
| Documents à tampons, en-têtes | 335 | 25 % |
| Petits documents | 203 | 15 % |
| Quasi blanches | 200 | 15 % |
| Impressions | 162 | 12 % |

Les pages se rangent surtout selon la densité d'écriture. Les tampons et en-têtes forment leur propre groupe : c'est
là qu'on cherche les éphémères (en-têtes et vignettes révolutionnaires, cachets, sceaux). Les gros cachets noirs
ressortent aussi parmi les gros documents.

**Sûreté (10 537 pages)**

| Type | Pages | Part |
|---|---|---|
| Lettres, tampons, gribouillis | 1 919 | 18 % |
| Entièrement manuscrit | 1 874 | 18 % |
| Imprimé | 1 164 | 11 % |
| Registres, procès-verbaux | 1 047 | 10 % |
| Documents remplis (formulaires) | 1 022 | 10 % |
| Pages vierges | 889 | 8 % |
| Couverture (nom) | 880 | 8 % |
| Lettres imprimées | 707 | 7 % |
| Ministre de l'Intérieur | 594 | 6 % |
| Pages rouges | 441 | 4 % |

Les groupes sont nets et séparent les supports. Les fiches d'empreintes digitales se regroupent d'elles-mêmes, de même
que les notices, les photographies d'objets et les mires. Les pages vierges, les couvertures et les pages rouges
(**2 210 pages, 21 %**) n'ont pas de texte utile : on peut les écarter avant la lecture automatique, qui est l'étape
la plus coûteuse.

---

## 5. Détecter les iconographies et les marques

### 5.1 Annotation dans Arkindex

Une zone annotée correspond à un type d'élément Arkindex, qui devient une classe YOLO. Effectifs au 18/12/2026 :

| Émigrés (Seine : 80 pages, 89 zones) | Zones | Sûreté (dossiers 1 à 20 : 111 pages, 241 zones) | Zones |
|---|---|---|---|
| En-tête | 43 | Tampon dates | 144 |
| Timbres fiscaux | 26 | Empreintes | 45 |
| Tampon Police générale | 13 | Tampon (Fichier central, Fichier central rond, Expulsé, Expulsion rectangle) | 29 |
| Tampon département de Paris | 4 | Tampon Directeur général | 17 |
| Sceau espagnol | 2 | Timbre fiscal | 5 |
| Minute | 1 | Photo d'identité | 1 |

Les Bouches-du-Rhône n'ont pas été annotées. Les classes reflètent les objets propres à chaque administration : la
Police générale de l'an VIII et les timbres de la République d'un côté, les tampons datés du Fichier central et les
empreintes des années 1930 de l'autre. D'où deux détecteurs séparés.

Avec 1 à 15 exemples par classe, YOLO n'apprend pas. On regroupe donc les variantes proches en une seule classe (les
4 tampons de la Sûreté deviennent « Tampon »). Amélioration envisagée : YOLO localiserait l'objet, puis un
clustering de similarité sur les découpes (embeddings visuels, comme dans Panoptic) retrouverait la variante.

### 5.2 Le seul run entraîné : Sûreté, 18/12 au matin

Worker Arkindex « YOLO Training » 1.4.3, modèle YOLO26x (58,8 millions de paramètres), sur une GPU L40S. Il a été
lancé sur l'état des annotations au matin du 18/12 : **36 pages, 40 boîtes, 8 classes**.

| Jeu | Images | dont sans boîte | Part sans boîte |
|---|---|---|---|
| Entraînement | 196 | 160 | **82 %** |
| Validation | 24 | 19 | 79 % |
| Test | 23 | 21 | 91 % |

| Classe | Boîtes en entraînement | en validation | en test |
|---|---|---|---|
| tampon_fichier_central | 15 | 0 | 2 |
| tampon_fichier_central_rond | 7 | 2 | 0 |
| empreintes | 6 | 1 | 0 |
| dates | 5 | 4 | 0 |
| timbre | 5 | 0 | 0 |
| photos | 1 | 0 | 0 |
| tampon_expulse | 1 | 1 | 0 |
| tampon_expulsion_rectangle | 0 | 1 | 0 |
| **Total** | **40** | **9** | **2** |

**Résultats**

- mAP50 de 0,40 en validation, mesuré sur 9 boîtes : une boîte vaut 11 points de rappel.
- Le rappel reste bloqué à 0,2 pendant presque tout l'entraînement. Ultralytics fait la moyenne sur les 5 classes
  présentes en validation : une seule classe est trouvée (`tampon_fichier_central_rond`).
- Le « meilleur » epoch (79 sur 179, arrêt précoce) est un pic isolé, qui retombe dès l'epoch suivant.
- Le mAP50 de 0,995 en test repose sur 2 boîtes d'une seule classe : il ne prouve rien.
- En entraînement, la précision est faible sur `empreintes` (0,18), `timbre` (0,27) et `photos` (0,26) : le modèle
  détecte des objets là où rien n'est annoté, ce qui trahit une annotation incomplète.

### 5.3 Diagnostic : le problème vient des données

La tâche est difficile (petits objets, nombreuses variantes), les annotations sont trop peu nombreuses et les classes
déséquilibrées. Dans le détail :

1. **L'export.** Les jeux de données Arkindex contenaient les zones annotées elles-mêmes (découpes « 13 MAI 1937 »,
   « 19 DECEMBRE 1928 », tampon « EXPULSÉ par arrêté Ministériel », main d'empreintes) comme images d'entraînement,
   **sans boîte**. Le modèle a appris explicitement que l'intérieur d'un tampon est du fond. Les zones doivent rester
   des enfants des pages, sans être ajoutées elles-mêmes aux jeux.
2. **Trop peu d'exemples** : 40 boîtes pour 8 classes, dont une absente de l'entraînement.
3. **Une annotation incomplète.** Exemple : une chemise de validation porte 4 tampons date bien visibles, qui ne
   sont pas annotés. Le modèle ne les détecte pas, et l'évaluation ne le pénalise même pas.

Le worker a par ailleurs chargé la configuration « Revolution » pour un run sur la Sûreté : à vérifier.

### 5.4 Comment relancer

Par ordre de priorité :

1. **Ne mettre que des pages dans les jeux**, annotées de façon exhaustive : une page à moitié annotée fait plus de
   mal qu'une page absente. Doser les pages sans objet à 10 à 20 % du jeu, en choisissant des pages « pièges »
   (texte dactylographié, en-têtes imprimés, signatures).
2. **Simplifier la tâche** : environ cinq classes (`tampon`, `dates`, `empreintes`, `photos`, `timbre`), ou même un
   détecteur à une seule classe « marque », suivi d'un classement des découpes.
3. **Viser 50 à 100 boîtes par classe** en entraînement, avec un découpage par dossier (pas de pages d'un même
   dossier dans deux jeux) et au moins 10 boîtes par classe en validation.
4. **Régler les hyperparamètres**, une fois les données réparées :

| Paramètre | Run actuel | Proposition | Raison |
|---|---|---|---|
| `model` | yolo26x (59 M) | yolo26s ou yolo26m | quelques centaines de boîtes ne justifient pas le plus gros modèle |
| `batch` | 1 | 16 (ou auto) | gradient stable ; la L40S n'utilisait que 3,5 Go sur 45 |
| `imgsz` | 640 | 1024 à 1280 | à 640 px, un tampon date ne fait plus qu'une trentaine de pixels |
| `amp` | False | True | deux fois plus rapide, sans perte |
| `epochs` / `patience` | 500 / 100 | 150 / 40 | le run plafonnait avant 80 epochs |
| `fliplr` | 0,5 | 0 | un tampon ou une date retournés n'existent pas dans les vraies pages |

Garder `mosaic` (utile avec peu d'images) et les augmentations de teinte (les encres de tampon vont du violet au
rouge). Détail complet : `notebooks/analyse_run_yolo_surete.ipynb`.

---

## 6. Lire : HTR puis LLM à sortie structurée

### 6.1 La chaîne

```
Pages (sans les pages vierges) ──► HTR ──► texte brut ──► LLM (schéma JSON imposé) ──► entités
```

Le LLM renvoie, pour chaque page : le type de pièce, un sujet, et la liste des personnes (nom, prénom, mention,
sexe, profession, lieux, indicateur `est_emigre`). Gemma renvoie en plus une liste de lieux typés et une
évaluation de la qualité du HTR, notée sur 5. Une interface React permet de parcourir les résultats page par page, avec les liens
personne ↔ lieu.

**Le parcours de l'HTR**

| Essai | Résultat |
|---|---|
| Kraken, modèle généraliste HTR-United, sur Arkindex | rapide, mais qualitativement mauvais (lecture très bruitée) |
| LightOn sur Arkindex | 3 lancements le 17/12, tous en erreur ou arrêtés : abandonné, trop lourd pour la plateforme |
| LightOn_2_1b sur un GPU personnel | tourne, mais invente du texte (section 6.2) |
| LightOn_3_4b sur un GPU personnel | nettement meilleur : retenu. Environ 2 500 pages en 2 heures |

Côté LLM, Mistral Small (`mistral-small-latest`) a traité 224 pages consécutives des Bouches-du-Rhône (16 dossiers,
pages 068594 à 068817), en 2,0 secondes par page en moyenne (1,4 s en médiane). Gemma 4 a traité 86 pages réparties
dans 25 dossiers. 32 pages ont été traitées par les deux.

### 6.2 Un HTR peut être sûr de lui… et inventer

Sortie de LightOn_2_1b sur une pièce du dossier de ROUSSET Guillaume Baudille (Bouches-du-Rhône, n° 21713) :

> L'A. Orsé, Du Devant District de Caracas, en date du 30 février au 3, qui ordonne provisoirement la Radiation du
> 9 Com. de Guillaume Bandile, Conseil officier de Santé, Domicilié à Lamotte, Dépt. de Saucisse, est confirmé dans
> Court de Disposition.

Le texte est fluide, plausible, et faux. Mais les erreurs se décodent :

| Ce que l'HTR a écrit | Lecture vraisemblable |
|---|---|
| « 30 février au 3 » | 30 frimaire an 3 (calendrier républicain), à vérifier sur l'image |
| « District de Caracas » | district de Carpentras, à vérifier sur l'image |
| « Dépt. de Saucisse » | Vaucluse (LightOn_3_4b lit bien « Lamotte (Vaucluse) » dans le même dossier) |
| « Guillaume Bandile » | Guillaume Baudille (métadonnées du dossier) |

**Le modèle remplace les mots rares par des mots courants.** Le calendrier républicain et la géographie de 1794
disparaissent en premier, alors que ce sont précisément les informations qui intéressent l'historien.

Avec LightOn_3_4b, Mistral lit sur l'arrêté de confirmation du même dossier (page 068698) : « Guillaume Baudite
Couffet, officier de santé, Lamotte, Vaucluse ». Le lieu est juste ; le nom reste déformé (le s long « ſſ » de
ROUSSET est lu « ff »).

**La confiance d'un modèle ne dit rien de la justesse.** Kraken, sur une lettre de la préfecture de l'Isère
(Sûreté, dossier 10, GAAKIAN Kriscor, 1937) :

| Transcription Kraken | Confiance Kraken | Lecture attendue |
|---|---|---|
| « BRETECTURE / DE LISCRE » | 0,96 à 1,00 | PRÉFECTURE DE L'ISÈRE |
| « 20 rétugie arnenson Chanan Arikor, né à T0iboun » | 0,86 | le réfugié arménien … |
| « renoble, de 6 DEconbro 1937 » | 0,89 | Grenoble, le 6 décembre 1937 |

Seul le contexte permet de vérifier : nom attendu (GAAKIAN Kriscor), période (1937), nature du document.

### 6.3 Face à la vérité terrain

Il n'existe pas d'annotation entité par entité. La vérité terrain est le **nom de l'émigré de chaque dossier**,
donné par les archivistes, et la plage de pages du dossier. On mesure si le LLM retrouve ce nom sur les pages du
dossier.

**Règle d'appariement** (similarité `difflib`, de 0 à 1, entre le nom de vérité et les mots extraits) :

| Niveau | Règle |
|---|---|
| exact | même nom, aux accents et à la casse près |
| variante | similarité du nom ≥ 0,7, ou ≥ 0,55 si le prénom confirme (≥ 0,85) |
| absent | sinon |

Les seuils ont été choisis en relisant toutes les paires entre 0,55 et 0,85.

**Résultats**

| Modèle | Pages | Nom exact | Exact ou variante |
|---|---|---|---|
| Mistral Small | 211 | 50 % | **77 %** |
| Gemma 4 | 86 | 38 % | 55 % |
| Mistral Small, 32 pages communes | 32 | 41 % | **81 %** |
| Gemma 4, 32 pages communes | 32 | 22 % | 53 % |

Au niveau du dossier, Mistral retrouve la personne visée dans les 16 dossiers traités (sous sa forme exacte dans 15) ; Gemma
dans 23 sur 25 (forme exacte dans 16). Les deux échantillons sont différents : la comparaison équitable porte sur les
32 pages communes. Sur ces pages, les deux modèles extraient largement les mêmes noms (83 % des noms de Gemma sont
retrouvés par Mistral, 78 % dans l'autre sens) : ils partent de la même transcription, et l'écart vient du LLM.

**Selon le type de pièce (Mistral)**

| Type de pièce | Pages | Exact | Exact ou variante |
|---|---|---|---|
| Pétition | 20 | 55 % | 90 % |
| Délibération | 27 | 56 % | 89 % |
| Arrêté | 21 | 43 % | 86 % |
| Correspondance | 26 | 35 % | 85 % |
| Certificat | 31 | 61 % | 84 % |
| Couverture | 36 | 67 % | 81 % |
| Autre | 48 | 35 % | 50 % |

Le rappel est de 81 à 90 % sur tous les types identifiés, et tombe à 50 % sur les pages « autres » (pièces annexes,
pages peu lisibles).

**Le rôle est bien compris.** Mistral marque chaque personne d'un indicateur `est_emigre` :

| | Est l'émigré du dossier | N'est pas l'émigré |
|---|---|---|
| Marqué émigré | 159 | 7 |
| Non marqué | 42 | 524 |

Précision **96 %**, rappel 79 %. Les 7 « faux positifs » sont pour la plupart l'émigré lui-même, sous une graphie trop
déformée pour la règle (« Bouthe Guillaume Daudille » pour ROUSSET Guillaume Baudille) : la précision réelle est
encore plus haute.

**L'évaluation de la qualité du HTR par Gemma ne sert à rien.** 77 % des pages reçoivent de Gemma un score ≥ 4,5
sur 5, et le taux de réussite ne monte pas avec le score :

| Score Gemma | Pages | Émigré retrouvé |
|---|---|---|
| 4,0 | 6 | 17 % |
| 4,2 | 6 | 50 % |
| 4,5 | 32 | 56 % |
| 4,8 | 21 | 57 % |
| 5,0 | 13 | 54 % |

Exemple : la page 068721 (dossier ROUSSET) reçoit 4,5 alors que Gemma n'y trouve aucun nom et y place un « Rouergue
de l'Ariège » et un « Roussac du Rhône ».

**Robustesse de la sortie structurée**

| | Gemma 4 | Mistral Small |
|---|---|---|
| Pages sans sortie exploitable | 0 | 13 sur 224 (12 erreurs, 1 sortie qui boucle) |
| Pages sans personne | 7 % | 10 % |
| Personnes sans nom | 6 % | 0 % |
| Pages sans type de pièce | 80 % | 0 % |

### 6.4 Erreurs de lecture de l'HTR : ce que disent les variantes de noms

Les variantes ne sont pas aléatoires.

| Nom (métadonnées) | Formes extraites |
|---|---|
| ROUSTY | Nousty ×7, Nosty ×2, Boursy ×2, Monsty, Mousty, Ronty… |
| ROUSSET | Roussel ×10, Rouffet ×8, Bousset ×4, Bouchet, Bausset… |
| ROURE | Loure ×2, Noure, Troufhem, Voutre, Toure, More… |
| ROULAN | Noulau, Roulard, Roulon, Rolland, Roubaix |
| ROUSTAND | Souzan ×4, Roustaud ×2, Roustau ×2 |
| ROUVIER | Rougier ×2, Nouvier, Proustier, Rousier |
| Baudille (prénom) | Baudille ×16, Baudile ×6, Baudite ×2, Daudille, Baudela, Bodille, Bampille, Baudet, David |

- **Le R majuscule** de l'écriture de la fin du XVIIIᵉ siècle est souvent mal lu. Parmi les 96 noms en R lus avec
  une variante, l'initiale est lue R dans 51 % des cas, N dans 21 %, B dans 11 %, puis S, C, M, T, L…
- **Le s long** (« ſ ») est lu « ff » dans 12 noms en « ss » sur 42 : ROUSSET devient Rouffet.
- Le LLM recopie fidèlement ces erreurs : elles viennent de l'HTR.
- Dans le même JSON, l'émigré peut être bien nommé dans le sujet et mal lu dans la liste des personnes (page 068595 :
  « Roulan » dans le sujet, « Noulau » dans la liste).

Conséquence : il faut **rapprocher** les noms extraits des métadonnées du dossier (similarité), pas les comparer à
l'identique. Les mêmes erreurs touchent les lieux : Tarascon apparaît sous 5 graphies (Tarascon, Tarascoun,
Tarasccon, Tarascon-sur-Mer…), d'où l'intérêt d'un référentiel de communes.

### 6.5 Ce que disent déjà 16 dossiers d'émigrés

L'extraction est imparfaite, mais elle dit déjà quelque chose. Les chiffres portent sur les 211 pages traitées par
Mistral : 16 dossiers consécutifs des Bouches-du-Rhône, tous de noms en ROU-. Ils n'ont pas été relus.

**Qui ? Des émigrés ordinaires.** Profession de la personne marquée « émigré », par dossier :

| Dossier | Émigré (métadonnées) | Profession extraite |
|---|---|---|
| 21705 | ROULAN Henry | ancien charretier, cultivateur |
| 21706 | ROULET Honoré | ouvrier |
| 21707 | ROURE Antoine | agriculteur |
| 21708 | ROURE Vincent | brigadier dans les équipages des vivres de l'armée des Alpes |
| 21709 | ROUSSEAU Henry | capitaine marin |
| 21710 | ROUSSEAUX Charles | secrétaire commis au comité de liquidation |
| 21711 | ROUSSET Louis | cultivateur |
| 21712 | ROUSSEL Lazare, ROUSSELIER Susanne Christin | ci-devant religieux |
| 21713 | ROUSSET Guillaume Baudille | officier de santé (chirurgien barbier) |
| 21714 | ROUSTAND Gaspard, ROUSTAND Magdelaine | illisible |
| 21715 | ROUSTY Claude | agriculteur |
| 21716 | ROUSTY Louis | notaire |
| 21717 | ROUSTY Guillaume Joseph | négociant |
| 21718 | ROUVIER Guillaume | négociant |
| 21719 | ROUX Joseph | officier de santé, médecin |
| sans n° | ROUSSIN Laurent Antoine | courtier de commerce |

Aucune mention de noblesse : la terre (4 dossiers), le négoce (3), la santé (2), la mer et l'armée (2), le notariat
et les écritures (2), le clergé (1), un ouvrier. Les femmes sont presque absentes des émigrés marqués (3 mentions sur
166). Ces dossiers montrent une émigration provençale ordinaire, ce qui serait à confronter à l'historiographie de
l'émigration (en particulier aux travaux de Donald Greer sur son incidence sociale).

**Où ? En direction de la basse Provence, pas de l'exil.** Mentions de lieux dans les fiches des personnes (565 mentions, graphies
regroupées) :

| Lieu | Mentions |
|---|---|
| Tarascon | 120 (5 graphies) |
| Marseille | 69 |
| Nîmes | 45 |
| Saint-Chamas | 34 |
| Arles | 33 |
| Lambesc | 22 |
| Aubagne | 17 |
| La Fare | 17 |
| Salon | 15 |
| Aix-en-Provence | 15 |

Cette géographie est logique pour des dossiers des Bouches-du-Rhône : elle valide l'extraction plus qu'elle
n'apprend quelque chose. L'étranger est presque absent : 5 mentions sur 565 (Gênes ×2, Londres ×2, Toscane). Ces
pièces documentent la
procédure de radiation en France (certificats de résidence, délibérations des communes et des districts), pas le
lieu d'exil.

**Quoi ? Les pièces des dossiers.** Le LLM classe les pièces : certificats (31), délibérations (27),
correspondance (26), arrêtés (21), pétitions (20), couvertures (36), autres (48). C'est la diplomatique de la
procédure : pétition de l'émigré ou de sa famille, certificats, délibération, arrêté de radiation. Avec des dates,
on pourrait en reconstituer la chronologie dossier par dossier.

### 6.6 Limites de l'extraction

- **Pas de position.** Les entités ne sont pas localisées sur l'image. Une vérification rapide demanderait une
  analyse de mise en page pour relier chaque entité à sa ligne.
- **Pas de dates d'acte.** Le schéma ne demande pas la date des pièces, et l'HTR lit mal le calendrier républicain.
- **Une évaluation du HTR par le LLM inutile.** Il faut la remplacer par une confrontation explicite aux métadonnées (nom, dates,
  lieux attendus) et par une vérité terrain transcrite à la main.
- **Le coût à l'échelle.** 2 500 pages en 2 heures, c'est rapide ; mais le fichier central entier représente des
  millions de vues (section 8).
- **La Sûreté n'a pas encore été lue** par la chaîne HTR + LLM ; seul l'essai Kraken du dossier 10 existe.

---

## 7. Réponse à la question

| Ce qu'on veut extraire | Émigrés | Sûreté |
|---|---|---|
| **Composition des dossiers** (types de pages et de pièces) | **Fiable** : 5 familles visuelles (Panoptic), 7 types de pièces (LLM) | **Fiable** : 10 types nets ; 21 % de pages à écarter |
| **Chronologie du fichage** | **Pas encore** : aucune date dans les métadonnées ; le calendrier républicain est mal lu | **Fiable** : les métadonnées seules donnent le pic de 1937-1940 |
| **Qui est visé, et son rôle** | **Fiable**, avec rapprochement : 77 % des pages, 16 dossiers sur 16 ; rôle d'émigré à 96 % | **À portée** : non mesuré ; la dactylographie devrait être plus favorable |
| **Lieux** | **À portée** : géographie cohérente, graphies à normaliser | **À portée** : non testé |
| **Iconographies et marques** | **À portée** : groupe tampons / en-têtes (335 pages) ; 89 zones annotées | **À portée** : groupes nets (empreintes, notices) ; YOLO à réentraîner |
| **Parcours administratif du dossier** | **Pas encore** : pas de tampons datés | **Pas encore** : détecter puis lire les tampons datés |

En résumé : **ce qui ne demande pas de lire est déjà fiable** (typologie, chronologie tirée des métadonnées), de même
que ce qu'on peut confronter aux métadonnées (la personne visée). **Tout ce qui dépend d'une lecture exacte** (dates,
lieux, tampons) reste à construire, et la confrontation aux métadonnées des archivistes est le moyen de le
construire de façon mesurable. Même ce qui est « fiable » reste à chiffrer précisément, avec ses limites : les taux
donnés ici portent sur de petits échantillons.

---

## 8. Et après ?

### Dans la foulée (quelques jours)

- **Rapprocher les noms et les lieux.** Apparier les noms extraits aux métadonnées du dossier par similarité, et les
  lieux à un référentiel des communes (avec leurs noms et leur département de l'époque). On corrige ainsi « Nousty »
  en ROUSTY et « Saucisse » en Vaucluse, et on mesure le gain. C'est faisable en post-traitement, ou en donnant au
  LLM un meilleur prompt (avec les noms attendus du dossier).
- **Réentraîner YOLO sur plus de pages annotées à fond**, sans les découpes vides : pages seules, annotation
  exhaustive, classes regroupées ; d'abord une seule classe « tampon », puis un clustering des découpes pour
  retrouver les variantes. Annoter aussi quelques dossiers des Bouches-du-Rhône.
- **Lire la Sûreté** : passer la même chaîne sur les dossiers et la mesurer face aux métadonnées (noms,
  variantes, années). Les documents dactylographiés et les formulaires imprimés devraient mieux se prêter à
  l'extraction.
- **Ajouter les dates au schéma** du LLM, avec conversion automatique du calendrier républicain.

### Un projet de recherche (quelques mois)

- **Le parcours administratif de chaque dossier de la Sûreté.** Détecter les tampons datés (« Dossier rentré le … au
  Fichier central », « 6ᵉ Bureau », « VIIᵉ Bureau »), puis lire leurs dates : on obtient une frise par dossier
  (entrée au fichier, différents bureaux traversés, délais de traitement du dossier), et à l'échelle du fonds, les circuits et les
  rythmes de l'administration.
- **Une typologie des personnes fichées.** Lire la nationalité et le lieu de naissance dans les dossiers, pour
  savoir qui est fiché, et quand.
- **Une prosopographie des émigrés.** Relier les personnes (familles, témoins, officiers municipaux), les lieux et les
  pièces dans un graphe ; cartographier les communes ; dater les étapes de la radiation (pétition, certificats,
  délibération, arrêté) pour mesurer la durée de la procédure.
- **Les formulaires de la Sûreté** (notices, fiches d'empreintes) ont une structure fixe : une analyse de mise en page
  permettrait une extraction champ par champ, plus fiable qu'une lecture de page entière.

### Passer à l'échelle (le fichier entier)

- **Trier avant de lire.** Le fichier central compte environ 600 000 dossiers. Avec 15,5 vues par dossier en moyenne
  (154 951 vues pour 9 985 dossiers), cela fait de l'ordre de 9 millions de vues. Au rythme observé (environ
  1 250 pages par heure), c'est environ 7 400 heures d'HTR, soit plus de 300 jours sur un seul GPU. Écarter les
  21 % de pages vides repérées par Panoptic, et prioriser la lecture selon le rang des pages dans le dossier (d'abord
  les premières pages et les pages de garde), rend l'entreprise réaliste.
- **Une confiance mesurée, pas autoévaluée.** Transcrire à la main une centaine de pages pour calibrer les modèles ;
  réinjecter dans Arkindex les corrections des archivistes pour améliorer les modèles au fil de l'eau.
- **Chercher par l'image dans tout le fonds** : retrouver toutes les occurrences d'un tampon, d'un en-tête ou d'un
  type de formulaire à partir d'un exemple (Panoptic).
- **Rendre aux archives** : verser les anomalies de cotes, les variantes de noms et les dates dans les instruments de
  recherche.
- **Diffuser avec précaution** : ce sont des dossiers nominatifs, avec photographies et empreintes digitales ; leur
  réutilisation doit respecter les conditions de communicabilité.

---

## 9. Reproduire

| Élément | Emplacement |
|---|---|
| Normalisation des métadonnées | `scripts/normalize_metadata.py` |
| Envoi des métadonnées dans Arkindex | `scripts/arkindex_metadata.py` |
| Fusion et conversion des types Arkindex pour YOLO | `scripts/arkindex_merge_types.py`, `scripts/arkindex_classes_to_types.py` |
| Journal du nettoyage et des anomalies | `notebooks/nettoyage_metadonnees.ipynb` |
| Analyse du run YOLO | `notebooks/analyse_run_yolo_surete.ipynb`, sorties dans `outputs/yolo_sureté/` |
| Évaluation HTR + LLM | `notebooks/analyse_ner_llm_emigres.ipynb`, sorties dans `outputs/` |
| Présentation (10 min) | `presentation/PictorIA_2026_Emigres_Surete.odp` (version finale, retouchée à la main à partir de `presentation/build_deck_v2.py` → `PictorIA_2026_Emigres_Surete_v2.pptx`) |

Les chiffres de la section 3 sont recalculés par `build_deck_v2.py` à partir de
`Fichier_Central_Sureté_metadonnees.csv` ; ceux des sections 6.5 et 6.3, à partir des JSON de Mistral et de Gemma.

## Correspondance avec les diapos

| Diapo | Section |
|---|---|
| 2 · Notre question | 1 |
| 3 · Deux fonds | 2 |
| 4 · Panoptic (effectifs) · 5 · Panoptic (projections) | 4 |
| 6 · Annoter dans Arkindex · 7 · YOLO sur la Sûreté | 5 |
| 8 · HTR puis LLM · 9 · Limites du HTR | 6.1, 6.2 |
| 10 · Mistral vs Gemma · 11 · Erreurs de lecture de l'HTR | 6.3, 6.4 |
| 12 · 16 dossiers d'émigrés | 6.5 |
| 13 · Ce qu'on sait extraire | 7 |
| 14 · Et après ? | 8 |
| 15 à 17 · Annexes A1 à A3 | 2.3, 5.2 à 5.4, 6.6 |
| pas de diapo | 3 |

## Sources

- data.culture.gouv.fr, jeu de données « Dossiers nominatifs du fichier central de la Sûreté (1870-1940) » :
  <https://data.culture.gouv.fr/explore/dataset/dossiers-nominatifs-du-fichier-central-de-la-surete-1870-1940/>
- Geneawiki, « Fonds de Moscou » : <https://fr.geneawiki.com/wiki/Fonds_de_Moscou>
- Geneawiki, « Fichier central de la Sûreté nationale » :
  <https://fr.geneawiki.com/wiki/Fichier_central_de_la_S%C3%BBret%C3%A9_nationale>
