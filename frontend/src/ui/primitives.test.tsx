import { createRef, useState } from 'react';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import '../styles.css';
import './tokens.css';
import {
  Alert, Badge, BrandMark, Button, Card, EmptyState, FileTypeIcon, IconButton,
  Input, Select, Spinner,
} from './index';

afterEach(cleanup);

describe('Citelith primitives', () => {
  it('forwards native props and refs and does not submit implicitly', () => {
    const submit = vi.fn();
    const ref = createRef<HTMLButtonElement>();
    render(<form onSubmit={submit}>
      <Button ref={ref} name="action" value="open" variant="secondary">Open</Button>
      <IconButton aria-label="Close"><svg aria-hidden="true" /></IconButton>
    </form>);
    const button = screen.getByRole('button', { name: 'Open' });
    expect(ref.current).toBe(button);
    expect(button).toHaveAttribute('value', 'open');
    fireEvent.click(button);
    fireEvent.click(screen.getByRole('button', { name: 'Close' }));
    expect(submit).not.toHaveBeenCalled();
  });

  it('prevents a second submission and announces the pending operation', () => {
    const submit = vi.fn();
    function Form() {
      const [busy, setBusy] = useState(false);
      return <form onSubmit={event => { event.preventDefault(); setBusy(true); submit(); }}>
        <Button type="submit" loading={busy} loadingLabel="Saving changes">Save</Button>
      </form>;
    }
    render(<Form />);
    const save = screen.getByRole('button', { name: 'Save' });
    fireEvent.click(save);
    fireEvent.click(save);
    expect(submit).toHaveBeenCalledOnce();
    expect(save).toBeDisabled();
    expect(save).toHaveAttribute('aria-busy', 'true');
    expect(screen.getByRole('status')).toHaveTextContent('Saving changes');
  });

  it('keeps an icon action named and restores its native disabled state', () => {
    const click = vi.fn();
    const { rerender } = render(<IconButton aria-label="Refresh" loading onClick={click} />);
    const refresh = screen.getByRole('button', { name: 'Refresh' });
    fireEvent.click(refresh);
    expect(click).not.toHaveBeenCalled();
    rerender(<IconButton aria-label="Refresh" loading={false} disabled onClick={click} />);
    expect(refresh).toBeDisabled();
    expect(screen.getByRole('status')).toBeEmptyDOMElement();
  });

  it('preserves field ids, hints, refs and native validation while linking errors', () => {
    const ref = createRef<HTMLInputElement>();
    const field = (error?: string) => <>
      <span id="hint">Work address</span>
      <Input label="Email" ref={ref} id="mail" type="email" required
        aria-describedby="hint" error={error} />
    </>;
    const { rerender } = render(field('Invalid email'));
    const input = screen.getByRole('textbox', { name: 'Email' });
    expect(input).toBe(ref.current);
    expect(input).toHaveAttribute('id', 'mail');
    expect(input).toBeRequired();
    expect(input).toHaveAccessibleDescription('Work address Invalid email');
    expect(input).toHaveAttribute('aria-invalid', 'true');
    rerender(field());
    expect(input).toHaveAccessibleDescription('Work address');
    expect(input).not.toHaveAttribute('aria-invalid');
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('gives repeated controls separate labels, errors and select events', () => {
    const ref = createRef<HTMLSelectElement>();
    const change = vi.fn();
    render(<><Input label="File" error="Choose a file" />
      <Select label="Format" ref={ref} error="Choose a format" onChange={change}>
        <option value="">All</option><option>PDF</option>
      </Select></>);
    const select = screen.getByRole('combobox', { name: 'Format' });
    expect(select).toBe(ref.current);
    expect(select).toHaveAccessibleDescription('Choose a format');
    expect(screen.getByLabelText('File')).toHaveAccessibleDescription('Choose a file');
    fireEvent.change(select, { target: { value: 'PDF' } });
    expect(change).toHaveBeenCalledOnce();
    expect(select).toHaveValue('PDF');
  });

  it('separates informational notices, errors and decorative progress', () => {
    render(<><Alert tone="warning">Review required</Alert><Alert tone="error">Failed</Alert>
      <Spinner aria-hidden="true" /><Spinner aria-label="Checking" /></>);
    expect(screen.getByRole('alert')).toHaveTextContent('Failed');
    expect(screen.getByRole('status', { name: 'Checking' })).toBeVisible();
    expect(screen.getByRole('status', { name: '' })).toHaveTextContent('Review required');
  });

  it('renders readable format, state, identity and empty-state actions', () => {
    render(<Card raised><BrandMark /><FileTypeIcon format="DOCX" /><Badge tone="success">Ready</Badge>
      <EmptyState heading="No files" description="Add a file to begin.">
        <Button>Add file</Button>
      </EmptyState></Card>);
    expect(screen.getByRole('img', { name: 'Citelith' })).toBeVisible();
    for (const text of ['DOCX', 'Ready', 'No files', 'Add a file to begin.']) {
      expect(screen.getByText(text)).toBeVisible();
    }
    expect(screen.getByRole('button', { name: 'Add file' })).toBeEnabled();
  });
});
