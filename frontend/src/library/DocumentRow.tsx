import type { Original } from '../api/documents';
import { Badge, Button, FileTypeIcon } from '../ui';
import s from './Library.module.css';

const formats = {
  'text/plain': 'TXT', 'text/markdown': 'MD', 'application/pdf': 'PDF',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'DOCX',
} as const;
export const format = (item: Original) => formats[item.content_type];
export type Preparation = 'Searchable' | 'Needs extraction' | 'Extracting' | 'Extraction failed' | 'Not indexed' | 'Needs re-indexing' | 'Indexing' | 'Index failed' | 'Unknown';
export type Checks = Partial<Record<string, Preparation>>;
export function status(item: Original, checks: Checks) {
  return item.status === 'missing' ? 'Unavailable' : checks[item.version_id] ?? 'Checking';
}
export function size(bytes: number) {
  if (bytes < 1024) return bytes + ' B';
  return bytes < 1048576 ? (bytes / 1024).toFixed(1) + ' KiB' : (bytes / 1048576).toFixed(1) + ' MiB';
}
export type Actions = {
  busy: boolean;
  inspect: (item: Original) => void;
  download: (item: Original) => void;
  remove?: (item: Original) => void;
  pending: boolean;
};

export function DocumentRow({ item, checks, actions }: { item: Original; checks: Checks; actions?: Actions }) {
  const name = item.original_filename;
  const state = status(item, checks);
  const disabled = actions?.busy || item.status !== 'stored';
  return <tr>
    <th scope="row"><div className={s.file}><FileTypeIcon format={format(item)} /><bdi>{name}</bdi></div></th>
    <td>{size(item.byte_size)}</td>
    <td><time dateTime={item.created_at}>{new Date(item.created_at).toLocaleDateString(undefined, {dateStyle:'medium'})}</time></td>
    <td><Badge tone={state === 'Searchable' ? 'success' : state === 'Needs re-indexing' ? 'warning' : state === 'Unavailable' || state.endsWith('failed') ? 'error' : 'neutral'}>{state}</Badge></td>
    {actions && <td><div className={s.actions}>
      <Button id={'inspect-' + item.id} variant="ghost" disabled={disabled} aria-label={'Inspect text ' + name} onClick={() => actions.inspect(item)}>Inspect text</Button>
      <details onBlur={event => {
        if (!event.currentTarget.contains(event.relatedTarget)) event.currentTarget.open = false;
      }} onKeyDown={event => {
        if (event.key === 'Escape') {
          event.currentTarget.open = false;
          event.currentTarget.querySelector('summary')?.focus();
        }
      }}>
        <summary id={'actions-' + item.id} aria-label={'Actions for ' + name}>•••</summary>
        <div className={s.options}>
          <Button variant="ghost" disabled={disabled} onClick={() => actions.download(item)} aria-label={'Download original ' + name}>Download original</Button>
          {actions.remove && <Button variant="ghost" className={s.danger} disabled={actions.busy || actions.pending}
          onClick={() => actions.remove?.(item)} aria-label={'Delete ' + name}>Delete</Button>}
        </div>
      </details>
    </div></td>}
  </tr>;
}
