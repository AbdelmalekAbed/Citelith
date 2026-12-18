import type { ComponentPropsWithRef } from 'react';

export function BrandMark(props: ComponentPropsWithRef<'svg'>) {
  return <svg role="img" aria-label="Evidoc" viewBox="0 0 32 32" width="32" height="32" {...props}>
    <rect width="32" height="32" rx="9" fill="var(--ev-primary)" />
    <path fill="var(--ev-surface)" d="M8 8h17l-4 4H8zm0 6h13l-4 4H8zm0 6h17l-4 4H8z" />
  </svg>;
}
