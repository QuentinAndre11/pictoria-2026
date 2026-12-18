import type { AnalysisRecord } from "../lib/analyses-types";

/** Une analyse telle qu'elle est stockée (l'analyse normalisée est recalculée au chargement). */
export type StoredAnalysis = Omit<AnalysisRecord, "analysis">;

/** Analyses d'exemple chargées au premier lancement (copie de exemples/*.json). */
export const sampleAnalyses: StoredAnalysis[] = [
  {
    "id": "exemple-1",
    "importedAt": "2026-12-18T00:00:00.000Z",
    "fileName": "exemples_lot.json",
    "source": {
      "subject": "Délivrance d'un certificat de résidence à la citoyenne Marguerite Audibert",
      "type": "Certificat de résidence",
      "score": 4,
      "personnes": [
        {
          "nom": "Audibert",
          "prenom": "Marguerite",
          "sexe": "F",
          "age": 34,
          "date_naissance": null,
          "profession": null,
          "lieux": [
            {
              "nom": "Aix",
              "type": "Commune"
            }
          ]
        },
        {
          "nom": "Giraud",
          "prenom": "Jean-Baptiste",
          "sexe": "H",
          "age": 51,
          "date_naissance": null,
          "profession": "Cordonnier",
          "lieux": [
            {
              "nom": "Aix",
              "type": "Commune"
            }
          ]
        },
        {
          "nom": "Maurel",
          "prenom": "Pierre",
          "sexe": "H",
          "age": null,
          "date_naissance": null,
          "profession": "Officier municipal",
          "lieux": [
            {
              "nom": "Aix",
              "type": "Commune"
            },
            {
              "nom": "Section de la Liberté",
              "type": "Section"
            }
          ]
        }
      ],
      "lieux": [
        {
          "nom": "Département des Bouches du Rhône",
          "type": "Département"
        },
        {
          "nom": "Aix",
          "type": "Commune"
        },
        {
          "nom": "Section de la Liberté",
          "type": "Section"
        }
      ]
    }
  },
  {
    "id": "exemple-2",
    "importedAt": "2026-12-18T00:00:00.000Z",
    "fileName": "exemples_lot.json",
    "source": {
      "subject": "Inscription du citoyen Honoré Chabrier sur la liste des émigrés",
      "type": "Arrêté administratif",
      "score": 3.5,
      "personnes": [
        {
          "nom": "Chabrier",
          "prenom": "Honoré",
          "sexe": "H",
          "age": null,
          "date_naissance": null,
          "profession": "Négociant",
          "lieux": [
            {
              "nom": "Marseille",
              "type": "Commune/District"
            },
            {
              "nom": "Gênes",
              "type": "Ville étrangère"
            }
          ]
        },
        {
          "nom": "Reynaud",
          "prenom": "Louis",
          "sexe": "H",
          "age": null,
          "date_naissance": null,
          "profession": "Administrateur du district",
          "lieux": [
            {
              "nom": "Marseille",
              "type": "Commune/District"
            }
          ]
        }
      ],
      "lieux": [
        {
          "nom": "District de Marseille",
          "type": "District"
        },
        {
          "nom": "Marseille",
          "type": "Commune/District"
        },
        {
          "nom": "Gênes",
          "type": "Ville étrangère"
        }
      ]
    }
  },
  {
    "id": "exemple-3",
    "importedAt": "2026-12-18T00:00:00.000Z",
    "fileName": "exemples_lot.json",
    "source": {
      "subject": "Acte de naissance de Thérèse Isnard",
      "type": "Acte d'état civil",
      "score": 5,
      "personnes": [
        {
          "nom": "Isnard",
          "prenom": "Thérèse",
          "sexe": "F",
          "age": null,
          "date_naissance": "1793-04-17",
          "profession": null,
          "lieux": [
            {
              "nom": "La Ciotat",
              "type": "Commune"
            }
          ]
        },
        {
          "nom": "Isnard",
          "prenom": "Antoine",
          "sexe": "H",
          "age": 31,
          "date_naissance": null,
          "profession": "Pêcheur",
          "lieux": [
            {
              "nom": "La Ciotat",
              "type": "Commune"
            },
            {
              "nom": "Quartier du Port",
              "type": "Quartier"
            }
          ]
        },
        {
          "nom": "Sauvaire",
          "prenom": "Madeleine",
          "sexe": "F",
          "age": 27,
          "date_naissance": null,
          "profession": null,
          "lieux": [
            {
              "nom": "La Ciotat",
              "type": "Commune"
            },
            {
              "nom": "Quartier du Port",
              "type": "Quartier"
            }
          ]
        },
        {
          "nom": "Tourniaire",
          "prenom": "Joseph",
          "sexe": "H",
          "age": null,
          "date_naissance": null,
          "profession": "Officier public",
          "lieux": [
            {
              "nom": "La Ciotat",
              "type": "Commune"
            }
          ]
        }
      ],
      "lieux": [
        {
          "nom": "La Ciotat",
          "type": "Commune"
        },
        {
          "nom": "Quartier du Port",
          "type": "Quartier"
        }
      ]
    }
  },
  {
    "id": "exemple-4",
    "importedAt": "2026-12-18T00:00:00.000Z",
    "fileName": "exemple_roux.json",
    "source": {
      "subject": "Réintégration des biens et radiation de la liste des émigrés suite au décès du citoyen Roux",
      "type": "Arrêté administratif",
      "score": 4.5,
      "personnes": [
        {
          "nom": "Seytre",
          "prenom": null,
          "sexe": "H",
          "age": null,
          "date_naissance": null,
          "profession": "Procureur",
          "lieux": [
            {
              "nom": "Saint Paul du Var",
              "type": "Commune"
            }
          ]
        },
        {
          "nom": "Roux",
          "prenom": null,
          "sexe": "H",
          "age": null,
          "date_naissance": null,
          "profession": "Membre d'une administration provisoire",
          "lieux": [
            {
              "nom": "Saint Paul du Var",
              "type": "Commune"
            },
            {
              "nom": "Marseille",
              "type": "Commune/District"
            },
            {
              "nom": "Rove",
              "type": "Quartier"
            }
          ]
        }
      ],
      "lieux": [
        {
          "nom": "Département des Bouches du Rhône",
          "type": "Département"
        },
        {
          "nom": "Saint Paul du Var",
          "type": "Commune"
        },
        {
          "nom": "Marseille",
          "type": "Commune/District"
        },
        {
          "nom": "Rove",
          "type": "Quartier"
        }
      ]
    }
  },
  {
    "id": "exemple-5",
    "importedAt": "2026-12-18T00:00:00.000Z",
    "fileName": "exemple_sans_nom.json",
    "source": {
      "subject": "Procès-verbal de saisie de grains chez un fermier du terroir d'Aubagne",
      "type": "Procès-verbal",
      "score": 3,
      "personnes": [
        {
          "nom": "Gueidon",
          "prenom": "Joseph",
          "sexe": "H",
          "age": 42,
          "date_naissance": null,
          "profession": "Fermier",
          "lieux": [
            {
              "nom": "Aubagne",
              "type": "Commune"
            },
            {
              "nom": null,
              "type": "Bastide"
            }
          ]
        },
        {
          "nom": null,
          "prenom": null,
          "sexe": "F",
          "age": null,
          "date_naissance": null,
          "profession": "Domestique",
          "lieux": [
            {
              "nom": null,
              "type": "Bastide"
            }
          ]
        },
        {
          "nom": null,
          "prenom": null,
          "sexe": "H",
          "age": null,
          "date_naissance": null,
          "profession": "Commissaire",
          "lieux": []
        }
      ],
      "lieux": [
        {
          "nom": "Département des Bouches du Rhône",
          "type": "Département"
        },
        {
          "nom": "Aubagne",
          "type": "Commune"
        },
        {
          "nom": null,
          "type": "Bastide"
        },
        {
          "nom": null,
          "type": "Grenier"
        }
      ]
    }
  }
];
