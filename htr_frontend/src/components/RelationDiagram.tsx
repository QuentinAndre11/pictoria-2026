import { useId, useMemo, useState } from "react";
import { collectPlaces, hasName, personLabel, placeLabel, sexLabel } from "../lib/analyses-parse";
import type { Analysis } from "../lib/analyses-types";

const WIDTH = 760;
const PAD = 14;
const PERSON_W = 270;
const PERSON_H = 54;
const PERSON_GAP = 14;
const PLACE_W = 250;
const PLACE_H = 44;
const PLACE_GAP = 12;
const PLACE_X = WIDTH - PAD - PLACE_W;

type Hover = { kind: "person"; index: number } | { kind: "place"; key: string } | null;

const clip = (t: string, max: number) => (t.length > max ? `${t.slice(0, max - 1).trimEnd()}…` : t);

function columnTops(count: number, h: number, gap: number, total: number): number[] {
  const used = count * h + Math.max(0, count - 1) * gap;
  const start = (total - used) / 2;
  return Array.from({ length: count }, (_, i) => start + i * (h + gap));
}

export function RelationDiagram({ analysis }: { analysis: Analysis }) {
  const [hover, setHover] = useState<Hover>(null);
  const titleId = useId();
  const descId = useId();
  const places = useMemo(() => collectPlaces(analysis), [analysis]);
  const people = analysis.personnes;

  const peopleH = people.length * PERSON_H + Math.max(0, people.length - 1) * PERSON_GAP;
  const placesH = places.length * PLACE_H + Math.max(0, places.length - 1) * PLACE_GAP;
  const inner = Math.max(peopleH, placesH, PERSON_H);
  const height = inner + PAD * 2;
  const personTops = columnTops(people.length, PERSON_H, PERSON_GAP, inner).map((y) => y + PAD);
  const placeTops = columnTops(places.length, PLACE_H, PLACE_GAP, inner).map((y) => y + PAD);
  const placeIndex = new Map(places.map((p, i) => [p.key, i]));
  const links = places.flatMap((pl) => pl.personIndexes.map((pi) => ({ pi, key: pl.key })));

  const linkActive = (pi: number, key: string) =>
    hover === null ||
    (hover.kind === "person" && hover.index === pi) ||
    (hover.kind === "place" && hover.key === key);
  const personOn = (i: number) =>
    hover !== null &&
    ((hover.kind === "person" && hover.index === i) ||
      (hover.kind === "place" && !!places[placeIndex.get(hover.key) ?? -1]?.personIndexes.includes(i)));
  const placeOn = (key: string) =>
    hover !== null &&
    ((hover.kind === "place" && hover.key === key) ||
      (hover.kind === "person" && !!places[placeIndex.get(key) ?? -1]?.personIndexes.includes(hover.index)));

  const description = [
    ...people.map((p, i) => {
      const linked = places.filter((pl) => pl.personIndexes.includes(i)).map((pl) => placeLabel(pl));
      return `${personLabel(p, i)} : ${linked.length ? linked.join(", ") : "aucun lieu"}.`;
    }),
  ].join(" ");

  if (people.length === 0 && places.length === 0) {
    return <p className="muted">Aucune personne ni aucun lieu dans cette analyse.</p>;
  }

  return (
    <div className="diagram">
      <svg role="img" aria-labelledby={`${titleId} ${descId}`} viewBox={`0 0 ${WIDTH} ${height}`}>
        <title id={titleId}>Liens entre les personnes et les lieux de l'analyse</title>
        <desc id={descId}>{description}</desc>
        <g aria-hidden="true">
          {links.map(({ pi, key }) => {
            const y1 = personTops[pi] + PERSON_H / 2;
            const y2 = placeTops[placeIndex.get(key) ?? 0] + PLACE_H / 2;
            const x1 = PAD + PERSON_W;
            const x2 = PLACE_X;
            const mid = (x1 + x2) / 2;
            const active = linkActive(pi, key);
            return (
              <g key={`${pi}-${key}`} className="link" opacity={active ? 1 : 0.12}>
                <path d={`M ${x1} ${y1} C ${mid} ${y1}, ${mid} ${y2}, ${x2} ${y2}`} strokeWidth={hover && active ? 2.25 : 1.5} />
                <circle cx={x1} cy={y1} r={3} />
                <circle cx={x2} cy={y2} r={3} />
              </g>
            );
          })}
          {people.map((p, i) => {
            const y = personTops[i];
            const sub = [p.profession, sexLabel(p.sexe)].filter(Boolean).join(" · ");
            const on = personOn(i);
            return (
              <g key={i} onMouseEnter={() => setHover({ kind: "person", index: i })} onMouseLeave={() => setHover(null)}>
                <title>{[personLabel(p, i), sub].filter(Boolean).join(" — ")}</title>
                <rect x={PAD} y={y} width={PERSON_W} height={PERSON_H} rx={8} className={on ? "node node-on" : "node"} />
                <text x={PAD + 14} y={y + 23} className={hasName(p) ? "node-title" : "node-title unnamed"}>👤 {clip(personLabel(p, i), 26)}</text>
                <text x={PAD + 14} y={y + 41} className="node-sub">{sub ? clip(sub, 38) : "Profession non renseignée"}</text>
              </g>
            );
          })}
          {places.map((pl, i) => {
            const y = placeTops[i];
            const on = placeOn(pl.key);
            return (
              <g key={pl.key} onMouseEnter={() => setHover({ kind: "place", key: pl.key })} onMouseLeave={() => setHover(null)}>
                <title>{pl.nom && pl.type ? `${pl.nom} — ${pl.type}` : placeLabel(pl)}</title>
                <rect
                  x={PLACE_X} y={y} width={PLACE_W} height={PLACE_H} rx={8}
                  className={on ? "node place node-on" : "node place"}
                  strokeDasharray={pl.personIndexes.length === 0 ? "4 3" : undefined}
                />
                <text x={PLACE_X + 12} y={y + 19} className={pl.nom ? "node-title small" : "node-title small unnamed"}>📍 {clip(pl.nom ?? "Lieu sans nom", 28)}</text>
                <text x={PLACE_X + 12} y={y + 35} className="node-sub small">{pl.type ? clip(pl.type, 36) : "Type non renseigné"}</text>
              </g>
            );
          })}
        </g>
      </svg>
      {places.some((p) => p.personIndexes.length === 0) && (
        <p className="legend">
          <svg width="22" height="10" aria-hidden="true"><rect x="1" y="1" width="20" height="8" rx="2" className="legend-box" strokeDasharray="4 3" /></svg>
          Lieu cité sans personne associée
        </p>
      )}
    </div>
  );
}
