import { useLayoutEffect, useRef, type FormEvent, type RefObject } from 'react';
import { cycleDialogFocus } from '../shell/Shell';
import { Button } from '../ui';
import s from './Library.module.css';

type Props = {
  input: RefObject<HTMLInputElement | null>; busy: boolean; file: File | null;
  choose: (file: File | null) => void; submit: (event: FormEvent<HTMLFormElement>) => void;
  retry: boolean; close: () => void; notice: string;
};
export function UploadDialog({input, busy, file, choose, submit, retry, close, notice}: Props) {
  const empty = file?.size === 0;
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const dialog = ref.current!;
    if (dialog.showModal) dialog.showModal();
    else dialog.open = true;
    return () => dialog.close?.();
  }, []);
  useLayoutEffect(() => {
    if (busy) ref.current?.querySelector<HTMLButtonElement>('button:enabled')?.focus();
  }, [busy]);
  return <dialog onKeyDown={cycleDialogFocus} ref={ref} className={s.dialog} aria-labelledby="upload-title"
    onCancel={event => { event.preventDefault(); close(); }}>
    <h2 id="upload-title">Upload document</h2>
    <p id="limits">Choose one TXT, Markdown, PDF or DOCX file up to 2 MiB. Extraction and indexing are separate steps.</p>
    <form aria-label="Upload original" onSubmit={submit}>
      <label htmlFor="document-file">Choose a document</label>
      <input ref={input} id="document-file" type="file" aria-invalid={empty}
        aria-describedby={empty ? "limits empty-file upload-notice" : "limits upload-notice"}
        accept=".txt,.md,.pdf,.docx,text/plain,text/markdown,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        required disabled={busy} onChange={event => choose(event.target.files?.[0] ?? null)} />
      {file && <p>Selected file: {file.name}</p>}
      {empty && <p id="empty-file" role="alert">This file is empty. Choose a non-empty document.</p>}
      <p id="upload-notice" role="status">{notice}</p>
      <div className={s.tools}>
        <Button variant="secondary" onClick={close}>{busy ? 'Close' : 'Cancel'}</Button>
        <Button type="submit" disabled={!file || empty || busy}>{retry ? 'Retry original upload' : 'Upload original'}</Button>
      </div>
    </form>
  </dialog>;
}
