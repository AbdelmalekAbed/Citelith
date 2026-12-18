import type { ComponentPropsWithRef } from 'react';
import styles from './primitives.module.css';

export function Card({ raised, className = '', ...props }:
  ComponentPropsWithRef<'div'> & { raised?: boolean }) {
  return <div {...props} className={[styles.base, styles.card, raised ? styles.raised : '', className].join(' ')} />;
}
