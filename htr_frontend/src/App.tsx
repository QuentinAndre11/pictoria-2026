import { useMemo, useRef, useState } from "react";
import { RelationDiagram } from "./components/RelationDiagram";
import { PasteDialog } from "./components/PasteDialog";
import { collectPlaces, foldText, formatScore, hasName, personLabel, placeLabel, sexLabel } from "./lib/analyses-parse";
import type { AnalysisRecord, ImportReport } from "./lib/analyses-types";
import { downloadJson, useAnalyses } from "./lib/store";

type Sort = "score-desc" | "score-asc" | "recent" | "subject";

const dateFmt = new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium", timeStyle: "short" });
const dash = <span aria-label="non renseigné">—</span>;

function summarize(r: ImportReport): string {
  const parts: string[] = [];
  parts.push(r.added === 0 ? "Aucune analyse ajoutée" : `${r.added} analyse${r.added > 1 ? "s" : ""} ajoutée${r.added > 1 ? "s" : ""}`);
  if (r.duplicates) parts.push(`${r.duplicates} doublon${r.duplicates > 1 ? "s" : ""} ignoré${r.duplicates > 1 ? "s" : ""}`);
  if (r.errors.length) parts.push(`${r.errors.length} erreur${r.errors.length > 1 ? "s" : ""}`);
  return parts.join(" · ");
}

export function App() {
  const { records, saveOk, importTexts, remove, clearAll, restoreSamples } = useAnalyses();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [minScore, setMinScore] = useState("");
  const [sort, setSort] = useState<Sort>("score-desc");
  const [pasteOpen, setPasteOpen] = useState(false);
  const [report, setReport] = useState<ImportReport | null>(null);
  const [dragging, setDragging] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  const types = useMemo(
    () => [...new Set(records.map((r) => r.analysis.type).filter((t): t is string => !!t))].sort((a, b) => a.localeCompare(b, "fr")),
    [records],
  );

  const visible = useMemo(() => {
    const q = foldText(query.trim());
    const min = minScore.trim() === "" ? null : Number(minScore.replace(",", "."));
    const list = records.filter((r) => {
      const a = r.analysis;
      if (typeFilter && a.type !== typeFilter) return false;
      if (min !== null && Number.isFinite(min) && (a.score === null || a.score < min)) return false;
      if (!q) return true;
      const hay = [a.subject, a.type ?? "", r.fileName ?? "",
        ...a.personnes.flatMap((p, i) => [personLabel(p, i), p.profession ?? ""]),
        ...collectPlaces(a).map((pl) => placeLabel(pl))].join(" ");
      return foldText(hay).includes(q);
    });
    const byScore = (x: AnalysisRecord) => x.analysis.score ?? -Infinity;
    list.sort((x, y) => {
      switch (sort) {
        case "score-desc": return byScore(y) - byScore(x);
        case "score-asc": return byScore(x) - byScore(y);
        case "recent": return y.importedAt.localeCompare(x.importedAt);
        case "subject": return x.analysis.subject.localeCompare(y.analysis.subject, "fr");
      }
    });
    return list;
  }, [records, query, typeFilter, minScore, sort]);

  const selected = visible.find((r) => r.id === selectedId) ?? visible[0] ?? null;

  const runImport = (inputs: { text: string; fileName: string | null }[]) => {
    const r = importTexts(inputs);
    setReport(r);
    if (r.firstAddedId) { setSelectedId(r.firstAddedId); setQuery(""); setTypeFilter(""); setMinScore(""); }
    return r;
  };

  const importFiles = async (files: FileList | File[]) => {
    const list = [...files];
    if (list.length === 0) return;
    const inputs = await Promise.all(list.map(async (f) => ({ text: await f.text(), fileName: f.name })));
    runImport(inputs);
  };

  const onDelete = (r: AnalysisRecord) => {
    if (!window.confirm(`Supprimer l'analyse « ${r.analysis.subject} » ?`)) return;
    const idx = visible.findIndex((v) => v.id === r.id);
    const next = visible[idx + 1] ?? visible[idx - 1] ?? null;
    remove(r.id);
    setSelectedId(next?.id ?? null);
  };

  return (
    <div
      className={dragging ? "app dragging" : "app"}
      onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
      onDragLeave={(e) => { if (e.currentTarget === e.target) setDragging(false); }}
      onDrop={(e) => { e.preventDefault(); setDragging(false); void importFiles(e.dataTransfer.files); }}
    >
      <a href="#detail" className="skip">Aller au détail</a>
      <header className="topbar">
        <h1>Analyses de transcriptions</h1>
        <div className="row">
          <button className="btn ghost" onClick={() => setPasteOpen(true)}>Coller du JSON</button>
          <button className="btn primary" onClick={() => fileRef.current?.click()}>Importer des fichiers</button>
          <input
            ref={fileRef} type="file" hidden multiple accept=".json,.jsonl,application/json"
            onChange={(e) => { void importFiles(e.target.files ?? []); e.target.value = ""; }}
          />
        </div>
      </header>

      <div className="layout">
        <aside className="sidebar" aria-labelledby="corpus-title">
          <h2 id="corpus-title">Corpus <span className="count">{visible.length}/{records.length}</span></h2>
          <div className="filters">
            <input type="search" placeholder="Rechercher sujet, personne, lieu…" aria-label="Rechercher"
              value={query} onChange={(e) => setQuery(e.target.value)} />
            <div className="row">
              <select aria-label="Type" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
                <option value="">Tous les types</option>
                {types.map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
              <input className="score-input" type="number" step="0.1" placeholder="Score min." aria-label="Score minimum"
                value={minScore} onChange={(e) => setMinScore(e.target.value)} />
            </div>
            <select aria-label="Tri" value={sort} onChange={(e) => setSort(e.target.value as Sort)}>
              <option value="score-desc">Score décroissant</option>
              <option value="score-asc">Score croissant</option>
              <option value="recent">Import le plus récent</option>
              <option value="subject">Sujet (A → Z)</option>
            </select>
          </div>

          {!saveOk && <p className="alert" role="alert">Impossible d'enregistrer dans ce navigateur : les changements seront perdus au rechargement.</p>}
          {report && (
            <div className={report.errors.length ? "alert" : "notice"} role="status">
              <div className="row between"><strong>{summarize(report)}</strong>
                <button className="btn link" onClick={() => setReport(null)} aria-label="Fermer">✕</button></div>
              {report.errors.length > 0 && <ul className="errors">{report.errors.map((e, i) => <li key={i}>{e}</li>)}</ul>}
            </div>
          )}

          {visible.length === 0 ? (
            <p className="muted empty">
              {records.length === 0 ? "Aucune analyse. Importez des fichiers JSON ou glissez-les ici." : "Aucune analyse ne correspond aux filtres."}
            </p>
          ) : (
            <ul className="list">
              {visible.map((r) => (
                <li key={r.id}>
                  <button className="item" aria-current={selected?.id === r.id ? "true" : undefined} onClick={() => setSelectedId(r.id)}>
                    <span className="item-subject">{r.analysis.subject}</span>
                    <span className="item-meta">
                      {r.analysis.type && <span className="badge">{r.analysis.type}</span>}
                      <span>Score {formatScore(r.analysis.score)}</span>
                      <span>{r.analysis.personnes.length} pers.</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}

          <details className="storage">
            <summary>Stockage et données</summary>
            <p className="muted">Les analyses sont enregistrées dans le stockage local de ce navigateur : elles ne quittent pas votre poste et sont effacées si vous videz les données du navigateur.</p>
            <div className="col">
              <button className="btn ghost" onClick={() => downloadJson("analyses.json", records.map((r) => r.source))} disabled={!records.length}>Exporter tout (JSON)</button>
              <button className="btn ghost" onClick={() => { if (window.confirm("Remplacer le corpus par les exemples ?")) restoreSamples(); }}>Recharger les exemples</button>
              <button className="btn danger" onClick={() => { if (window.confirm("Supprimer toutes les analyses ?")) clearAll(); }} disabled={!records.length}>Tout supprimer</button>
            </div>
          </details>
        </aside>

        <main id="detail" tabIndex={-1} className="detail">
          {selected ? <Detail record={selected} onDelete={() => onDelete(selected)} /> : (
            <div className="placeholder"><p>Glissez-déposez des fichiers JSON n'importe où dans la page, ou utilisez « Importer des fichiers ».</p></div>
          )}
        </main>
      </div>

      <PasteDialog open={pasteOpen} onClose={() => setPasteOpen(false)}
        onSubmit={(text) => { const r = runImport([{ text, fileName: null }]); return r.added || r.duplicates ? [] : r.errors; }} />
    </div>
  );
}

function Unnamed({ children }: { children: string }) {
  return <span className="unnamed">{children}</span>;
}

function Detail({ record, onDelete }: { record: AnalysisRecord; onDelete: () => void }) {
  const a = record.analysis;
  const places = useMemo(() => collectPlaces(a), [a]);
  const unnamedPeople = a.personnes.filter((p) => !hasName(p)).length;
  const unnamedPlaces = places.filter((pl) => !pl.nom).length;
  return (
    <article>
      <div className="row between wrap">
        <div className="row wrap muted small">
          {a.type && <span className="badge strong">{a.type}</span>}
          <span>Importé le {dateFmt.format(new Date(record.importedAt))}</span>
          {record.fileName && <span>· {record.fileName}</span>}
        </div>
        <div className="row">
          <button className="btn ghost" onClick={() => downloadJson(record.fileName ?? "analyse.json", record.source)}>Télécharger</button>
          <button className="btn danger" onClick={onDelete}>Supprimer</button>
        </div>
      </div>
      <h2 className="subject">{a.subject}</h2>
      <dl className="stats">
        <div><dt>Score</dt><dd>{formatScore(a.score)}</dd></div>
        <div><dt>Personnes</dt><dd>{a.personnes.length}{unnamedPeople > 0 && <small> dont {unnamedPeople} sans nom</small>}</dd></div>
        <div><dt>Lieux</dt><dd>{places.length}{unnamedPlaces > 0 && <small> dont {unnamedPlaces} sans nom</small>}</dd></div>
      </dl>

      <section className="card">
        <h3>Personnes et lieux</h3>
        <p className="muted small">Survolez une personne ou un lieu pour mettre ses liens en évidence.</p>
        <RelationDiagram analysis={a} />
      </section>

      <section className="card">
        <h3>Personnes</h3>
        {a.personnes.length === 0 ? <p className="muted">Aucune personne.</p> : (
          <div className="table-wrap"><table>
            <thead><tr><th scope="col">Nom</th><th scope="col">Prénom</th><th scope="col">Sexe</th><th scope="col">Âge</th><th scope="col">Naissance</th><th scope="col">Profession</th><th scope="col">Lieux</th></tr></thead>
            <tbody>{a.personnes.map((p, i) => (
              <tr key={i}>
                <th scope="row">{hasName(p) ? (p.nom ?? dash) : <Unnamed>{personLabel(p, i)}</Unnamed>}</th><td>{p.prenom ?? dash}</td><td>{sexLabel(p.sexe) ?? dash}</td>
                <td>{p.age ?? dash}</td><td>{p.date_naissance ?? dash}</td><td>{p.profession ?? dash}</td>
                <td>{p.lieux.length ? p.lieux.map((l) => placeLabel(l)).join(", ") : dash}</td>
              </tr>))}</tbody>
          </table></div>
        )}
      </section>

      <section className="card">
        <h3>Lieux</h3>
        {places.length === 0 ? <p className="muted">Aucun lieu.</p> : (
          <div className="table-wrap"><table>
            <thead><tr><th scope="col">Lieu</th><th scope="col">Type</th><th scope="col">Personnes associées</th></tr></thead>
            <tbody>{places.map((pl) => (
              <tr key={pl.key}>
                <th scope="row">{pl.nom ?? <Unnamed>{placeLabel(pl)}</Unnamed>}</th><td>{pl.type ?? dash}</td>
                <td>{pl.personIndexes.length ? pl.personIndexes.map((i) => personLabel(a.personnes[i], i)).join(", ") : dash}</td>
              </tr>))}</tbody>
          </table></div>
        )}
      </section>

      <details className="card">
        <summary><h3 className="inline">JSON source</h3></summary>
        <pre>{JSON.stringify(record.source, null, 2)}</pre>
      </details>
    </article>
  );
}
