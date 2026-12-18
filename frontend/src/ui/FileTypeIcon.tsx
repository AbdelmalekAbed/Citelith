import type { ComponentPropsWithRef } from 'react';
import styles from './primitives.module.css';

type FileTypeProps = ComponentPropsWithRef<'span'> & { format: 'PDF' | 'DOCX' | 'TXT' | 'MD' };

export function FileTypeIcon({ format, className = '', ...props }: FileTypeProps) {
  return <span {...props} className={[styles.base, styles.file, styles[format], className].join(' ')}>
    <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="1.75" strokeLinejoin="round" strokeLinecap="round">
      <path d="M5 2h9l5 5v15H5zM14 2v6h5M9 12h6M9 16h5" />
    </svg>
    {format}
  </span>;
}
