import { useEffect, useRef, useState } from "react";

export function PasteDialog({ open, onClose, onSubmit }: {
  open: boolean;
  onClose: () => void;
  onSubmit: (text: string) => string[];
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [text, setText] = useState("");
  const [errors, setErrors] = useState<string[]>([]);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) { setText(""); setErrors([]); d.showModal(); }
    if (!open && d.open) d.close();
  }, [open]);

  return (
    <dialog ref={ref} onClose={onClose} aria-labelledby="paste-title">
      <form
        method="dialog"
        onSubmit={(e) => {
          e.preventDefault();
          const errs = onSubmit(text);
          if (errs.length === 0) onClose();
          else setErrors(errs);
        }}
      >
        <h2 id="paste-title">Coller une ou plusieurs analyses</h2>
        <label htmlFor="paste-text" className="muted">Un objet JSON, un tableau d'objets, ou un objet par ligne (JSONL).</label>
        <textarea id="paste-text" rows={14} value={text} onChange={(e) => setText(e.target.value)} spellCheck={false} autoFocus />
        {errors.length > 0 && (
          <ul className="errors" role="alert">{errors.map((er, i) => <li key={i}>{er}</li>)}</ul>
        )}
        <div className="row end">
          <button type="button" className="btn ghost" onClick={onClose}>Annuler</button>
          <button type="submit" className="btn primary" disabled={!text.trim()}>Importer</button>
        </div>
      </form>
    </dialog>
  );
}
