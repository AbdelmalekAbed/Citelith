// The English Snowball stemmer that PostgreSQL uses for keyword search, so a highlighted
// word agrees with the word that matched. https://snowballstem.org/algorithms/english/stemmer.html
const fixed = new Map(Object.entries({
  skis:'ski', skies:'sky', idly:'idl', gently:'gentl', ugly:'ugli', early:'earli', only:'onli', singly:'singl',
  dying:'die', lying:'lie', tying:'tie',
}));
for (const word of ['sky', 'news', 'howe', 'atlas', 'cosmos', 'bias', 'andes']) fixed.set(word, word);
const step2: Record<string, string> = {
  tional:'tion', enci:'ence', anci:'ance', abli:'able', entli:'ent', izer:'ize', ization:'ize',
  ational:'ate', ation:'ate', ator:'ate', alism:'al', aliti:'al', alli:'al', fulness:'ful',
  ousli:'ous', ousness:'ous', iveness:'ive', iviti:'ive', biliti:'ble', bli:'ble',
  fulli:'ful', lessli:'less',
};
const step3: Record<string, string> = {
  tional:'tion', ational:'ate', alize:'al', icate:'ic', iciti:'ic', ical:'ic', ful:'', ness:'',
};
const ending = (suffixes: string) => new RegExp('(?:' + suffixes + ')$');
const suffix2 = ending(Object.keys(step2).join('|') + '|ogi|li');
const suffix3 = ending(Object.keys(step3).join('|') + '|ative');
const suffix4 = /(?:al|ance|ence|er|ic|able|ible|ant|ement|ment|ent|ism|ate|iti|ous|ive|ize|ion)$/;
const shortEnd = /[^aeiouy][aeiouy][^aeiouywxY]$|^[aeiouy][^aeiouy]$/;

export function stem(value: string): string {
  if (value.length < 3 || /\p{N}/u.test(value)) return value;
  const irregular = fixed.get(value);
  if (irregular) return irregular;
  // A capital Y is a consonant.
  let word = value.replace(/^y/, 'Y').replace(/([aeiouy])y/g, '$1Y');
  const after = (from: number) => {
    const match = /[aeiouy][^aeiouy]/.exec(word.slice(from));
    return match ? from + match.index + 2 : word.length;
  };
  const prefix = /^(?:gener|commun|arsen)/.exec(word);
  const r1 = prefix ? prefix[0].length : after(0), r2 = after(r1);
  const cut = (length: number, text = '') => { word = word.slice(0, word.length - length) + text; };

  if (word.endsWith('sses')) cut(2);
  else if (/ie[ds]$/.test(word)) cut(word.length > 4 ? 2 : 1);
  else if (/[aeiouy].*[^us]s$/.test(word)) cut(1);

  if (/^(?:inn|out|cann|herr|earr)ing$|^(?:proc|exc|succ)eed$/.test(word)) return word;

  const past = /(?:eed|eedly|ed|edly|ing|ingly)$/.exec(word);
  if (past?.[0].startsWith('eed')) {
    if (past.index >= r1) cut(past[0].length - 2);
  } else if (past && /[aeiouy]/.test(word.slice(0, past.index))) {
    cut(past[0].length);
    if (/(?:at|bl|iz)$/.test(word)) word += 'e';
    else if (/(bb|dd|ff|gg|mm|nn|pp|rr|tt)$/.test(word)) { if (!/^[aeo]..$/.test(word)) cut(1); }
    else if (word.length <= r1 && shortEnd.test(word)) word += 'e';
  }
  if (/.[^aeiouy][yY]$/.test(word)) cut(1, 'i');

  let match = suffix2.exec(word);
  if (match && match.index >= r1) {
    const [suffix] = match;
    if (suffix === 'ogi') { if (/logi$/.test(word)) cut(1); }
    else if (suffix === 'li') { if (/[cdeghkmnrt]li$/.test(word)) cut(2); }
    else cut(suffix.length, step2[suffix]);
  }
  match = suffix3.exec(word);
  if (match && match.index >= r1) {
    if (match[0] !== 'ative') cut(match[0].length, step3[match[0]]);
    else if (match.index >= r2) cut(5);
  }
  match = suffix4.exec(word);
  if (match && match.index >= r2 && (match[0] !== 'ion' || /[st]ion$/.test(word))) cut(match[0].length);

  if (/e$/.test(word)) {
    if (word.length > r2 || (word.length > r1 && !shortEnd.test(word.slice(0, -1)))) cut(1);
  } else if (/ll$/.test(word) && word.length > r2) cut(1);
  return word.replaceAll('Y', 'y');
}
