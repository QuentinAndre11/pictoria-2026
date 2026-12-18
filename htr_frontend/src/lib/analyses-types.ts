export interface Place {
  /** null when the transcription gives no name. */
  nom: string | null;
  type: string | null;
}

export interface Person {
  nom: string | null;
  prenom: string | null;
  sexe: string | null;
  age: number | string | null;
  date_naissance: string | null;
  profession: string | null;
  lieux: Place[];
}

export interface Analysis {
  subject: string;
  type: string | null;
  score: number | null;
  personnes: Person[];
  lieux: Place[];
}

/** One imported transcription analysis, as kept by the app. */
export interface AnalysisRecord {
  id: string;
  importedAt: string;
  fileName: string | null;
  analysis: Analysis;
  /** The JSON object exactly as imported. */
  source: unknown;
}

export interface ImportReport {
  added: number;
  duplicates: number;
  errors: string[];
  saved: boolean;
  firstAddedId: string | null;
}
