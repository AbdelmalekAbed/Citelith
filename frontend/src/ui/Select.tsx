import type { ComponentPropsWithRef } from 'react';
import { useField, type FieldProps } from './Input';

export function Select({ label, error, ...props }: FieldProps & ComponentPropsWithRef<'select'>) {
  const field = useField({ label, error, ...props });
  return <div hidden={props.hidden}>{field.label}<select {...props} {...field.control} />{field.message}</div>;
}
