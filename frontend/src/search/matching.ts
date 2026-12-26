import { stem } from './stem';

// Display matching only. Retrieval decides which passages are returned and in what order.
// Case, accents and the kind of dash are ignored, and English word endings follow stem.ts.
export type Range = { start: number; end: number };
export type Match = Range & { term: number };
export type Matches = { found: Match[]; common: boolean };

const list = (words: string) => new Set(words.split(' '));
// The PostgreSQL English stop words, which keyword search never matches.
const english = list('i me my myself we our ours ourselves you your yours yourself yourselves he him his himself she her hers herself it its itself they them their theirs themselves what which who whom this that these those am is are was were be been being have has had having do does did doing a an the and but if or because as until while of at by for with about against between into through during before after above below to from up down in out on off over under again further then once here there when where why how all any both each few more most other some such no nor not only own same so than too very s t can will just don should now');
const french = list('le la les un une des du de et ou où à au aux ce cet cette ces ça cela ceci qui que quoi quel quelle quels quelles quand comment pourquoi combien est sont était étaient être etre seront ont avait avoir je tu il elle nous vous ils elles se sa ses ma mes ta tes mon notre votre nos vos leur leurs en dans sur sous avec sans chez vers entre selon ne pas ni si donc mais très tres aussi y lui eux moi toi même afin lors peut peuvent doit doivent faut');
// Also ordinary English words, so they are fillers only beside another French filler.
const ambiguous = list('par pour son ton car plus fait font tout dont comment sera été meme');
const others = list('could would shall please ll re ve doesn didn isn aren wasn weren');
const elided = /^(?:[cdjlmnst]|qu|jusqu|lorsqu|puisqu)$/;

const word = /\p{Nd}+(?:\.\p{Nd}+)+|[\p{L}\p{M}\p{N}]+/gu;
const lower = (text: string) => text.toLowerCase().normalize('NFC');
function fold(text: string) {
  return text.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .replace(/[\p{Pd}\u2212]/gu, '-').replace(/œ/g, 'oe').replace(/æ/g, 'ae');
}
const filler = (text: string) => english.has(text) || french.has(text) || others.has(text);

type Word = Range & { raw: string; key: string };
function split(text: string): Word[] {
  return Array.from(text.matchAll(word), match => ({
    start: match.index, end: match.index + match[0].length,
    raw: lower(match[0]), key: stem(fold(match[0])),
  }));
}
const between = (text: string, left: Range, right: Range) =>
  fold(text.slice(left.end, right.start)).replace(/\s/g, '');

type Part = Word & { common: boolean };
// One term per word. Parts joined by a dash or similar, as in CNN-LSTM, stay one term.
function parse(query: string): { parts: Part[]; joins: string[] }[] {
  const words = split(query);
  const isFrench = words.some(({ raw }) => french.has(raw) && !english.has(raw)) || /[’']\p{L}{3}/u.test(query);
  const terms: { parts: Part[]; joins: string[] }[] = [];
  words.forEach((item, i) => {
    const part = { ...item, common: filler(item.raw) || (isFrench && ambiguous.has(item.raw)) ||
      (elided.test(item.raw) && /^['’]/.test(query.slice(item.end))) };
    const gap = i ? query.slice(words[i-1].end, item.start) : ' ';
    if (/^[-./@_]$/.test(fold(gap))) {
      const term = terms.at(-1)!;
      term.parts.push(part);
      term.joins.push(fold(gap));
    } else terms.push({ parts: [part], joins: [] });
  });
  return terms;
}

// A filler in the text matches only itself, so "thé" does not find "the".
const same = (found: Word, wanted: Word) => found.key === wanted.key &&
  (found.raw === wanted.raw || !filler(found.raw));

// UTF-16 ranges in order, without overlaps. With `keyword`, a passage that shares only filler
// words with the query reports those, because keyword search does match French fillers.
export function findWords(query: string, text: string, keyword = false): Matches {
  const terms = parse(query), words = split(text);
  function search(accept: (part: Part) => boolean, joined = false) {
    const found: Match[] = [];
    terms.forEach(({ parts, joins }, term) => {
      if (!parts.some(accept) && !(joined && joins.length)) return;
      const whole = words.flatMap((first, i) => {
        const run = words.slice(i, i + parts.length);
        return run.length === parts.length && run.every((item, n) => same(item, parts[n]) &&
          (!n || between(text, run[n-1], item) === joins[n-1]))
          ? [{ start: first.start, end: run.at(-1)!.end, term }] : [];
      });
      found.push(...whole);
      // Without the whole term, show the parts that keyword search can match on their own.
      if (!whole.length && joins.length) for (const item of words) {
        if (parts.some(part => accept(part) && same(item, part))) found.push({ start: item.start, end: item.end, term });
      }
    });
    const merged: Match[] = [];
    for (const match of found.sort((a, b) => a.start - b.start || b.end - a.end)) {
      const last = merged.at(-1);
      if (last && match.start < last.end) last.end = Math.max(last.end, match.end);
      else merged.push(match);
    }
    return merged;
  }
  const content = search(part => !part.common);
  if (content.length || (!keyword && terms.some(({ parts }) => parts.some(part => !part.common))))
    return { found: content, common: false };
  // Keyword search indexes joined words such as and/or, even when each part is a stop word.
  let found = search(part => !english.has(part.raw), true);
  if (!found.length && !keyword) found = search(() => true);
  return { found, common: found.length > 0 };
}

// The API counts Unicode code points.
export function findInPassage(query: string, text: string, keyword: boolean): Matches {
  const { found, common } = findWords(query, text, keyword);
  let index = 0, points = 0;
  const point = (target: number) => {
    points += [...text.slice(index, target)].length;
    index = target;
    return points;
  };
  return { common, found: found.map(({ start, end, term }) => ({ start: point(start), end: point(end), term })) };
}

// Literal text for Find in passage, as UTF-16 ranges in the original text.
export function findLiteral(query: string, text: string): Range[] {
  const wanted = fold(query);
  if (!wanted) return [];
  let folded = '', index = 0;
  const origin: number[] = [];
  for (const point of text) {
    const part = fold(point);
    folded += part;
    for (let i = 0; i < part.length; i++) origin.push(index);
    index += point.length;
  }
  origin.push(index);
  const ranges: Range[] = [];
  for (let at = folded.indexOf(wanted); at >= 0; at = folded.indexOf(wanted, at + wanted.length)) {
    let end = at + wanted.length;
    // Keep a folded character such as œ whole.
    while (origin[end] === origin[end-1]) end++;
    ranges.push({ start: origin[at], end: origin[end] });
  }
  return ranges;
}

// The part of a passage to show first, in code points: around the most distinct query words.
// Most passages are short enough to show whole. Cutting one could hide the answer behind a
// part that only repeats the words of the question.
const WHOLE = 600;
export function excerpt(points: string[], found: Match[], size = 240): Range {
  if (points.length <= WHOLE) return { start: 0, end: points.length };
  let first: Match | undefined = found[0], last = first, best = 0;
  for (const match of found) {
    const near = found.filter(other => other.start >= match.start && other.end <= match.start + size);
    const terms = new Set(near.map(({ term }) => term)).size;
    if (terms > best) { best = terms; first = match; last = near.at(-1)!; }
  }
  const space = (index: number) => /\s/u.test(points[index]);
  let start = first ? Math.max(0, Math.min(points.length - size,
    first.start - Math.floor((size - (last!.end - first.start)) / 2))) : 0;
  // Cut only between words, and only when it hides a useful amount.
  while (start > 0 && !space(start-1)) start--;
  if (start < 60) start = 0;
  let end = Math.min(points.length, Math.max(start + size, last?.end ?? 0));
  while (end < points.length && !space(end)) end++;
  if (points.length - end < 60) end = points.length;
  return { start, end };
}
