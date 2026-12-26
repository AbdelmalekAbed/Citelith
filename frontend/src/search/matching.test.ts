import { expect, it } from 'vitest';
import { excerpt, findInPassage, findLiteral, findWords } from './matching';
import { stem } from './stem';

const words = (query: string, text: string, keyword = false) =>
  findWords(query, text, keyword).found.map(({start, end}) => text.slice(start, end));

it.each([
  ['CNN-LSTM', 'A CNN beside a CNN–LSTM and a CNN\u2011LSTM.', ['CNN–LSTM', 'CNN\u2011LSTM']],
  ['CNN-LSTM', 'One CNN, then one LSTM.', ['CNN', 'LSTM']],
  ['CNN–LSTM', 'cnn-\nlstm', ['cnn-\nlstm']],
  ['modele', 'Le modèle, un MODE\u0300LE et des modèles.', ['modèle', 'MODE\u0300LE', 'modèles']],
  ['modèle', 'modele modeste', ['modele']],
  ['payments', 'Payment is due. Paying late costs more.', ['Payment']],
  ['coeur', 'Un cœur', ['cœur']],
  ['How does the model forecast water?', 'The model does show how the water moves.', ['model', 'water']],
  ['Comment le modèle prévoit-il l’eau ?', "Le modèle dit comment il suit l'eau.", ['modèle', 'eau']],
  ['Quelle est la durée du projet ?', 'La durée est de trois mois.', ['durée']],
  ['car insurance', 'Car insurance', ['Car', 'insurance']],
  ['thé', 'The tea is le thé.', ['thé']],
  ['version 3.5', 'Version 3.5, not 3 or 5', ['Version', '3.5']],
  ['AP-2025-014', 'AP-2025-0140, then AP-2025-014', ['AP-2025-014']],
  ['a-b b-c', 'xx a-b-c', ['a-b-c']],
  ['voiture', 'Rien', []],
  ['?!', 'Rien ?!', []],
])('matches %s in %s', (query, text, expected) => {
  expect(words(query, text)).toEqual(expected);
});

it('reports filler words only when nothing else explains a keyword result', () => {
  const text = 'La règle est simple.';
  expect(findWords('la voiture', text)).toEqual({found:[], common:false});
  expect(findWords('la voiture', text, true)).toEqual({found:[{start:0, end:2, term:0}], common:true});
  expect(words('la règle', text, true)).toEqual(['règle']);
  // PostgreSQL never matches its own stop words, so they cannot explain the result.
  expect(findWords('the car', 'The rule', true)).toEqual({found:[], common:false});
  expect(words('the and/or', 'The and/or rule', true)).toEqual(['and/or']);
  expect(words('la', text)).toEqual(['La']);
});

it('returns code points after emoji and decomposed accents', () => {
  const text = '👩‍🔬📄 e\u0301tude du mode\u0300le CNN–LSTM';
  const points = [...text];
  const {found} = findInPassage('etude modele cnn-lstm', text, true);
  expect(found.map(({start, end}) => points.slice(start, end).join(''))).toEqual(['e\u0301tude', 'mode\u0300le', 'CNN–LSTM']);
});

it.each([
  ['cnn-l', '📄 CNN–LSTM', ['CNN–L']],
  ['ele', 'mode\u0300le modèle', ['e\u0300le', 'èle']],
  ['e', 'œ é', ['œ', 'é']],
  ['the', 'The other', ['The', 'the']],
  ['.*', 'a.*b', ['.*']],
  ['\u0301', 'é', []],
  ['', 'text', []],
])('finds literal %s in %s', (query, text, expected) => {
  expect(findLiteral(query, text).map(({start, end}) => text.slice(start, end))).toEqual(expected);
});

it('shows the area with the most distinct words, cut between words', () => {
  const text = 'alpha ' + 'filler '.repeat(100) + 'alpha beta ' + 'filler '.repeat(100);
  const points = [...text];
  const {start, end} = excerpt(points, findInPassage('alpha beta', text, false).found);
  const shown = points.slice(start, end).join('');
  expect(shown).toContain('alpha beta');
  expect(shown).toMatch(/^filler .* filler$/);
  expect(excerpt([...'short text'], [])).toEqual({start:0, end:10});
  // The answer comes first here and the only matching word last.
  const short = 'Merci à Mme Roux, qui a encadré ce travail. ' + 'Suite du texte. '.repeat(30) + '#Master';
  expect(excerpt([...short], findInPassage('master', short, false).found)).toEqual({start:0, end:[...short].length});
});

// Expected values come from ts_lexize('pg_catalog.english_stem') in PostgreSQL 18.7.
it.each(Object.entries({
  payments:'payment', policies:'polici', policy:'polici', running:'run', hoping:'hope', hopping:'hop',
  agreed:'agre', ties:'tie', gas:'gas', national:'nation', organization:'organ', relational:'relat',
  happily:'happili', generously:'generous', skies:'sky', dying:'die', paste:'past', aided:'aid', adding:'add',
  controller:'control', effective:'effect', sayings:'say', modele:'model', mp3s:'mp3s', 'modèles':'modèl',
}))('stems %s like PostgreSQL', (word, expected) => {
  expect(stem(word)).toBe(expected);
});
