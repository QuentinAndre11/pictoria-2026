import { useCallback, useEffect, useState } from "react";
import { sampleAnalyses, type StoredAnalysis } from "../data/sample-analyses";
import { fingerprint, normalizeAnalysis, parseImportText } from "./analyses-parse";
import type { AnalysisRecord, ImportReport } from "./analyses-types";

const STORAGE_KEY = "analyses-transcriptions:records";

function toRecords(stored: StoredAnalysis[]): AnalysisRecord[] {
  const out: AnalysisRecord[] = [];
  for (const item of stored) {
    const result = normalizeAnalysis(item.source);
    if (result.ok) out.push({ ...item, analysis: result.value });
  }
  return out;
}

function load(): AnalysisRecord[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw === null) return toRecords(sampleAnalyses);
    const parsed = JSON.parse(raw) as { version?: number; records?: StoredAnalysis[] };
    return toRecords(Array.isArray(parsed.records) ? parsed.records : []);
  } catch {
    return toRecords(sampleAnalyses);
  }
}

function save(records: AnalysisRecord[]): boolean {
  try {
    const stored: StoredAnalysis[] = records.map(({ id, importedAt, fileName, source }) => ({
      id, importedAt, fileName, source,
    }));
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ version: 1, records: stored }));
    return true;
  } catch {
    return false;
  }
}

function newId(): string {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export function useAnalyses() {
  const [records, setRecords] = useState<AnalysisRecord[]>(load);
  const [saveOk, setSaveOk] = useState(true);

  useEffect(() => {
    setSaveOk(save(records));
  }, [records]);

  useEffect(() => {
    const onStorage = (e: StorageEvent) => {
      if (e.key === STORAGE_KEY) setRecords(load());
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  const importTexts = useCallback(
    (inputs: { text: string; fileName: string | null }[]): ImportReport => {
      const report: ImportReport = { added: 0, duplicates: 0, errors: [], saved: true, firstAddedId: null };
      const additions: AnalysisRecord[] = [];
      const known = new Set(records.map((r) => fingerprint(r.analysis)));
      for (const input of inputs) {
        const { items, errors } = parseImportText(input.text, input.fileName ?? "Texte collé");
        report.errors.push(...errors);
        for (const item of items) {
          const fp = fingerprint(item.analysis);
          if (known.has(fp)) {
            report.duplicates++;
            continue;
          }
          known.add(fp);
          const record: AnalysisRecord = {
            id: newId(),
            importedAt: new Date().toISOString(),
            fileName: input.fileName,
            analysis: item.analysis,
            source: item.source,
          };
          additions.push(record);
          report.firstAddedId ??= record.id;
        }
      }
      report.added = additions.length;
      if (additions.length > 0) setRecords((prev) => [...additions, ...prev]);
      return report;
    },
    [records],
  );

  const remove = useCallback((id: string) => {
    setRecords((prev) => prev.filter((r) => r.id !== id));
  }, []);

  const clearAll = useCallback(() => setRecords([]), []);
  const restoreSamples = useCallback(() => setRecords(toRecords(sampleAnalyses)), []);

  return { records, saveOk, importTexts, remove, clearAll, restoreSamples };
}

export function downloadJson(fileName: string, data: unknown) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = fileName;
  a.click();
  URL.revokeObjectURL(url);
}
