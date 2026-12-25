import { expect, test } from 'vitest';
import { missingExhibits, readFiles } from './printClaim';

const exhibits = [
  { letter: "א'", title: 'תלושי שכר', from_appendix: false },
  { letter: "ב'", title: 'שעות נוספות', from_appendix: true },
  { letter: "ג'", title: 'מכתב', from_appendix: false },
];

test('only a document without a file is left out of the print', () => {
  expect(missingExhibits(exhibits, {})).toEqual(["א'", "ג'"]);
  expect(missingExhibits(exhibits, { "א'": [new File(['x'], 'a.pdf')], "ג'": [] })).toEqual(["ג'"]);
});

test('attached files keep their order and content', async () => {
  const got = await readFiles({ "א'": [new File(['one'], '1.pdf'), new File(['two'], '2.pdf')], "ג'": [] });
  expect(got).toEqual({ "א'": [{ name: '1.pdf', data: btoa('one') }, { name: '2.pdf', data: btoa('two') }] });
});
