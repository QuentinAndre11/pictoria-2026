# Analyses de transcriptions

Visualiseur local (React + Vite + TypeScript) pour les analyses JSON de transcriptions
(`subject`, `type`, `score`, `personnes[]`, `lieux[]`).

## Démarrer

Prérequis : Node.js 20 ou plus.

```bash
npm install
npm run dev        # ouvre http://localhost:5173
```

Build de production : `npm run build` puis `npm run preview` (fichiers statiques dans `dist/`).

## Utilisation

- **Importer des fichiers** (bouton ou glisser-déposer n'importe où sur la page) : `.json` contenant
  un objet, un tableau d'objets, ou `.jsonl` (un objet par ligne).
- **Coller du JSON** : même formats, directement dans une boîte de dialogue.
- Les doublons exacts sont ignorés ; les éléments invalides sont listés avec la raison.
- Recherche (sujet, personnes, professions, lieux, nom de fichier), filtre par type, score minimum, tri.
- Détail : diagramme personnes ↔ lieux (survol pour isoler les liens), tableaux Personnes et Lieux, JSON source.
- Export de tout le corpus ou d'une analyse en JSON.

Les données sont conservées dans le `localStorage` du navigateur (rien n'est envoyé ailleurs).
Au premier lancement, 5 analyses d'exemple sont chargées ; « Tout supprimer » vide le corpus.
Le dossier `exemples/` contient trois fichiers pour tester l'import (les mêmes analyses que les exemples).

## Structure

```
src/
  App.tsx                      écran principal (liste, filtres, détail)
  components/RelationDiagram.tsx  diagramme SVG personnes ↔ lieux
  components/PasteDialog.tsx   import par copier-coller
  lib/analyses-parse.ts        validation / normalisation du JSON
  lib/analyses-types.ts        types
  lib/store.ts                 état + persistance localStorage
  data/sample-analyses.ts      données d'exemple
  styles.css                   styles (clair / sombre automatique)
```

## Personnes et lieux sans nom

- `nom` (et `prenom`) peuvent être `null` ou vides : la personne est affichée « Personne sans nom n°X »
  (X = sa position dans l'analyse), en italique.
- Un lieu sans `nom` est affiché par son type (« Bastide sans nom ») ou « Lieu sans nom ».
  Les lieux sans nom ne sont jamais fusionnés entre eux : chacun reste distinct dans le schéma.
  Un lieu sans nom de la liste générale n'est pas dupliqué s'il correspond (même type) à un lieu
  sans nom déjà rattaché à une personne.
- Un lieu sans nom ni type, ou une entrée `null`, est ignoré.

Pour adapter le format, modifier `normalizeAnalysis` dans `src/lib/analyses-parse.ts`.
