import { useId, type ComponentPropsWithRef } from 'react';
import styles from './primitives.module.css';

export type FieldProps = { label: string; error?: string };

export function useField({ label, error, id, className = '', ...props }:
  FieldProps & Pick<ComponentPropsWithRef<'input'>, 'id' | 'className' | 'aria-describedby' | 'aria-invalid'>) {
  const generated = useId();
  const controlId = id ?? generated;
  const errorId = generated + '-error';
  const describedBy = [props['aria-describedby'], error && errorId].filter(Boolean).join(' ');
  return {
    label: <label className={styles.base + ' ' + styles.label} htmlFor={controlId}>{label}</label>,
    control: {
      id: controlId,
      className: [styles.base, styles.control, styles.field, className].join(' '),
      'aria-describedby': describedBy || undefined,
      'aria-invalid': error ? true : props['aria-invalid'],
    },
    message: error && <span className={styles.base + ' ' + styles.message} id={errorId} role="alert">{error}</span>,
  };
}

export function Input({ label, error, ...props }: FieldProps & ComponentPropsWithRef<'input'>) {
  const field = useField({ label, error, ...props });
  return <div hidden={props.hidden}>{field.label}<input {...props} {...field.control} />{field.message}</div>;
}
