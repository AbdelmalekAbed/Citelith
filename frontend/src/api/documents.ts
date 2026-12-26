import { HttpFailure } from './session';
const contentTypes = {
  txt: 'text/plain',
  md: 'text/markdown',
  pdf: 'application/pdf',
  docx: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
} as const;
type ContentType = typeof contentTypes[keyof typeof contentTypes];

export function uploadContentType(file: File): ContentType | undefined {
  const extension = file.name.match(/\.(txt|md|pdf|docx)$/i)?.[1].toLowerCase();
  if (!extension) return;
  return contentTypes[extension as keyof typeof contentTypes];
}

export type Original = Readonly<{
  id: string; workspace_id: string; version_id: string; ordinal: number;
  original_filename: string; content_type: ContentType;
  byte_size: number; sha256: string; uploaded_by: string;
  status: 'stored' | 'missing'; created_at: string;
}>;
export const validID = (id: unknown): id is string => typeof id === 'string' && /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(id);
export async function successful(response: Response): Promise<unknown> {
  if (!response.ok) throw new HttpFailure(response.status);
  return response.json();
}
export function original(value: unknown, workspace: string): Original {
  if (!value || typeof value !== 'object') throw new Error('Invalid original');
  const row = value as Record<string,unknown>;
  if (!validID(row.id) || row.workspace_id !== workspace || !validID(row.version_id) || !validID(row.uploaded_by)
    || !Number.isInteger(row.ordinal) || (row.ordinal as number) < 1
    || typeof row.original_filename !== 'string' || !row.original_filename || row.original_filename.length > 320
    || typeof row.content_type !== 'string' || !Object.values<string>(contentTypes).includes(row.content_type)
    || !Number.isInteger(row.byte_size) || (row.byte_size as number) < 1 || (row.byte_size as number) > 2097152
    || typeof row.sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(row.sha256)
    || typeof row.status !== 'string' || !['stored','missing'].includes(row.status)
    || typeof row.created_at !== 'string' || !Number.isFinite(Date.parse(row.created_at))) throw new Error('Invalid original');
  return row as unknown as Original;
}
export function page(value: unknown, workspace: string): { items: Original[]; next: string | null } {
  if (!value || typeof value !== 'object' || !('items' in value) || !Array.isArray(value.items)
    || !('next_cursor' in value) || (value.next_cursor !== null && !validID(value.next_cursor))) throw new Error('Invalid originals page');
  return { items: value.items.map(item => original(item, workspace)), next: value.next_cursor };
}
export type PendingDocument = { key: string; target: string | null };
export function pendingDocument(account: string, workspace: string): PendingDocument | null {
  const params = new URLSearchParams(location.hash.slice(1));
  const key = params.get('document_request'), target = params.get('delete_document');
  if (params.get('account') !== account || params.get('workspace') !== workspace || !validID(key)) return null;
  return { key, target: validID(target) ? target : null };
}
export function rememberDocument(account: string, workspace: string, pending: PendingDocument | null): void {
  const params = new URLSearchParams(location.hash.slice(1));
  params.set('account',account); params.set('workspace',workspace);
  params.delete('document_request'); params.delete('delete_document');
  if (pending) { params.set('document_request',pending.key); if (pending.target) params.set('delete_document',pending.target); }
  history.replaceState(null,'',location.pathname + location.search + '#' + params.toString());
}

// The largest number of passages the server stores for one document.
export const MAX_PASSAGES = 2100;
