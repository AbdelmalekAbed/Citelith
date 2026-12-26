import type { Hit, Mode } from '../Search';
import { findInPassage, type Match, type Matches } from './matching';

// Only keyword search returned this result, so it must contain a word from the query.
const keywordOnly = (hit: Hit, mode: Mode) => mode !== 'semantic' && !hit.representation;

export function passageMatches(query: string, hit: Hit, mode: Mode): Matches {
  return findInPassage(query, hit.text, keywordOnly(hit, mode));
}

// Mark matches inside points[start, end). Match positions use the same code-point origin.
export function Marked({ points, found, start = 0, end = points.length }: {
  points: string[]; found: Match[]; start?: number; end?: number;
}) {
  const nodes = [];
  let at = start;
  for (const match of found) {
    const from = Math.max(at, match.start), to = Math.min(end, match.end);
    if (to <= from) continue;
    if (from > at) nodes.push(points.slice(at, from).join(''));
    nodes.push(<mark key={from}>{points.slice(from, to).join('')}</mark>);
    at = to;
  }
  if (at < end) nodes.push(points.slice(at, end).join(''));
  return <>{nodes}</>;
}

export function missingWords({ found, common }: Matches, hit: Hit, mode: Mode): string | null {
  if (common) return 'Only common words from your query appear here.';
  if (found.length) return null;
  return keywordOnly(hit, mode) ? 'Keyword match. The matching word could not be located for highlighting.' :
    'No matching keywords were highlighted. Check the passage for relevance.';
}

export function MatchNote({ matches, hit, mode }: { matches: Matches; hit: Hit; mode: Mode }) {
  const note = missingWords(matches, hit, mode);
  return note && <p data-match-note>{note}</p>;
}
