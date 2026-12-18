import type { Analysis, Person, Place } from "./analyses-types";

type Result<T> = { ok: true; value: T } | { ok: false; error: string };

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function textOrNull(value: unknown): string | null {
  if (typeof value === "string") {
    const trimmed = value.trim();
    return trimmed === "" ? null : trimmed;
  }
  if (typeof value === "number" && Number.isFinite(value)) return String(value);
  return null;
}

function normalizePlace(value: unknown, where: string): Result<Place | null> {
  if (value === null || value === undefined) return { ok: true, value: null };
  if (typeof value === "string") {
    const nom = value.trim();
    return { ok: true, value: nom === "" ? null : { nom, type: null } };
  }
  if (!isObject(value)) return { ok: false, error: `${where} : lieu invalide` };
  const nom = textOrNull(value.nom);
  const type = textOrNull(value.type);
  // A place with neither a name nor a type carries no information: skip it.
  if (!nom && !type) return { ok: true, value: null };
  return { ok: true, value: { nom, type } };
}

function normalizePlaces(value: unknown, where: string): Result<Place[]> {
  if (value === undefined || value === null) return { ok: true, value: [] };
  if (!Array.isArray(value)) {
    return { ok: false, error: `${where} : « lieux » doit être une liste` };
  }
  const places: Place[] = [];
  for (let i = 0; i < value.length; i++) {
    const place = normalizePlace(value[i], `${where}, lieu ${i + 1}`);
    if (!place.ok) return place;
    if (place.value) places.push(place.value);
  }
  return { ok: true, value: places };
}

function normalizePerson(value: unknown, where: string): Result<Person> {
  if (!isObject(value)) return { ok: false, error: `${where} : personne invalide` };
  const lieux = normalizePlaces(value.lieux, where);
  if (!lieux.ok) return lieux;
  const age =
    typeof value.age === "number" && Number.isFinite(value.age)
      ? value.age
      : textOrNull(value.age);
  return {
    ok: true,
    value: {
      nom: textOrNull(value.nom),
      prenom: textOrNull(value.prenom),
      sexe: textOrNull(value.sexe),
      age,
      date_naissance: textOrNull(value.date_naissance),
      profession: textOrNull(value.profession),
      lieux: lieux.value,
    },
  };
}

export function normalizeAnalysis(value: unknown): Result<Analysis> {
  if (!isObject(value)) return { ok: false, error: "ce n'est pas un objet JSON" };
  const subject = textOrNull(value.subject);
  if (!subject || typeof value.subject !== "string") {
    return { ok: false, error: "champ « subject » manquant" };
  }
  let score: number | null = null;
  if (typeof value.score === "number" && Number.isFinite(value.score)) {
    score = value.score;
  } else if (typeof value.score === "string" && value.score.trim() !== "") {
    const parsed = Number(value.score.replace(",", "."));
    score = Number.isFinite(parsed) ? parsed : null;
  }
  const rawPeople = value.personnes;
  if (rawPeople !== undefined && rawPeople !== null && !Array.isArray(rawPeople)) {
    return { ok: false, error: "« personnes » doit être une liste" };
  }
  const personnes: Person[] = [];
  for (let i = 0; i < (rawPeople?.length ?? 0); i++) {
    const person = normalizePerson((rawPeople as unknown[])[i], `personne ${i + 1}`);
    if (!person.ok) return person;
    personnes.push(person.value);
  }
  const lieux = normalizePlaces(value.lieux, "analyse");
  if (!lieux.ok) return lieux;
  return {
    ok: true,
    value: { subject, type: textOrNull(value.type), score, personnes, lieux: lieux.value },
  };
}

export interface ParsedItem {
  analysis: Analysis;
  source: unknown;
}

/** Accepts one JSON object, a JSON array of objects, or one object per line. */
export function parseImportText(
  text: string,
  label: string,
): { items: ParsedItem[]; errors: string[] } {
  const trimmed = text.trim();
  if (trimmed === "") return { items: [], errors: [`${label} : contenu vide`] };

  let values: unknown[];
  try {
    const parsed: unknown = JSON.parse(trimmed);
    values = Array.isArray(parsed) ? parsed : [parsed];
  } catch (error) {
    const lines = trimmed.split(/\r?\n/).filter((line) => line.trim() !== "");
    const fromLines: unknown[] = [];
    let linesOk = lines.length > 1;
    for (const line of lines) {
      if (!linesOk) break;
      try {
        fromLines.push(JSON.parse(line));
      } catch {
        linesOk = false;
      }
    }
    if (!linesOk) {
      const detail = error instanceof Error ? error.message : "";
      return { items: [], errors: [`${label} : JSON invalide${detail ? ` (${detail})` : ""}`] };
    }
    values = fromLines;
  }

  const items: ParsedItem[] = [];
  const errors: string[] = [];
  values.forEach((value, index) => {
    const result = normalizeAnalysis(value);
    const where = values.length > 1 ? `${label}, élément ${index + 1}` : label;
    if (result.ok) items.push({ analysis: result.value, source: value });
    else errors.push(`${where} : ${result.error}`);
  });
  return { items, errors };
}

export function fingerprint(analysis: Analysis): string {
  return JSON.stringify(analysis);
}

export function placeKey(nom: string): string {
  return nom
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[\s\-’']+/g, " ")
    .trim()
    .toLowerCase();
}

export function foldText(value: string): string {
  return value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

export function hasName(person: Person): boolean {
  return Boolean(person.nom || person.prenom);
}

/** Display name; unnamed people get "Personne sans nom n°X" (X = position in the analysis). */
export function personLabel(person: Person, index?: number): string {
  const parts = [person.prenom, person.nom].filter(Boolean);
  if (parts.length > 0) return parts.join(" ");
  return index === undefined ? "Personne sans nom" : `Personne sans nom n°${index + 1}`;
}

/** Display name; unnamed places are described by their type when known. */
export function placeLabel(place: { nom: string | null; type: string | null }): string {
  if (place.nom) return place.nom;
  return place.type ? `${place.type} sans nom` : "Lieu sans nom";
}

export function sexLabel(sexe: string | null): string | null {
  if (!sexe) return null;
  const upper = sexe.toUpperCase();
  if (upper === "H" || upper === "M") return "Homme";
  if (upper === "F") return "Femme";
  return sexe;
}

const scoreFormat = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 });

export function formatScore(score: number | null): string {
  return score === null ? "—" : scoreFormat.format(score);
}

export interface PlaceNode {
  key: string;
  nom: string | null;
  type: string | null;
  personIndexes: number[];
}

/**
 * Places of an analysis: its own list plus any place cited only on a person.
 * Named places are merged by name (accent/case-insensitive). Unnamed places
 * cannot be identified, so they are never merged with each other: each one
 * listed on a person becomes its own node, and each unnamed one in the
 * analysis list is kept unless an identical unnamed place (same type) was
 * already attached to a person.
 */
export function collectPlaces(analysis: Analysis): PlaceNode[] {
  const nodes: PlaceNode[] = [];
  const byKey = new Map<string, PlaceNode>();
  const addNamed = (place: Place & { nom: string }) => {
    const key = placeKey(place.nom);
    const existing = byKey.get(key);
    if (existing) {
      if (!existing.type && place.type) existing.type = place.type;
      return existing;
    }
    const node: PlaceNode = { key, nom: place.nom, type: place.type, personIndexes: [] };
    byKey.set(key, node);
    nodes.push(node);
    return node;
  };

  analysis.lieux.forEach((place) => {
    if (place.nom) addNamed({ ...place, nom: place.nom });
  });

  const unnamedOnPeople: PlaceNode[] = [];
  analysis.personnes.forEach((person, index) => {
    person.lieux.forEach((place, j) => {
      if (place.nom) {
        const node = addNamed({ ...place, nom: place.nom });
        if (!node.personIndexes.includes(index)) node.personIndexes.push(index);
      } else {
        const node: PlaceNode = { key: `sans-nom:p${index}:${j}`, nom: null, type: place.type, personIndexes: [index] };
        unnamedOnPeople.push(node);
        nodes.push(node);
      }
    });
  });

  // Unnamed places of the analysis list: skip those already represented on a person (same type).
  const available = [...unnamedOnPeople];
  analysis.lieux.forEach((place, i) => {
    if (place.nom) return;
    const match = available.findIndex((n) => (n.type ?? "") === (place.type ?? ""));
    if (match >= 0) {
      available.splice(match, 1);
      return;
    }
    nodes.push({ key: `sans-nom:a${i}`, nom: null, type: place.type, personIndexes: [] });
  });

  return nodes;
}
