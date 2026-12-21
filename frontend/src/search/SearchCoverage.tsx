import type { Coverage, Mode, SearchProps } from '../Search';
import s from './Search.module.css';

export function SearchCoverage({ coverage, loaded, mode }:
  {coverage: Coverage | null; loaded: SearchProps['loaded']; mode: Mode}) {
  if (!coverage) return <div className={s.coverage}>
    {loaded && <span>{loaded.indexed} of {loaded.total} loaded documents confirmed indexed for keywords. </span>}
    {mode !== 'lexical' && 'Semantic coverage is checked on submission.'}
  </div>;
  const { lexical_documents: indexed, semantic_documents: ready } = coverage;
  return <div className={s.coverage}>
    <strong>Workspace coverage</strong>
    <span>Semantic indexing covers {ready} of {indexed} indexed documents.</span>
    {!indexed ? <span>No indexed documents. Extract and index text in Documents.</span> :
      ready < indexed && mode !== 'lexical' && <span className={s.warning}>
        {!ready ? 'Generate embeddings in Documents to enable semantic retrieval.' :
          mode === 'hybrid' ? 'Partial coverage. Keyword ranking still includes all indexed documents.' :
          'Partial coverage. Only documents with completed embeddings can appear.'}
      </span>}
  </div>;
}
