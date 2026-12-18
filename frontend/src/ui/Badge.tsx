import type { ComponentPropsWithRef } from 'react';
import styles from './primitives.module.css';

export type Tone = 'neutral' | 'success' | 'warning' | 'error';

export function Badge({ tone = 'neutral', className = '', ...props }:
  ComponentPropsWithRef<'span'> & { tone?: Tone }) {
  return <span {...props} className={[styles.base, styles.badge, styles[tone], className].join(' ')} />;
}
