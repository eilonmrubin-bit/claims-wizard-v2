/**
 * The Excel export (backend/app/export) names the law or order of every right from the same map
 * as the results "?". It reads a JSON copy: backend/app/export/templates/legal_sources.json.
 * This test keeps the copy identical to sources.ts. After changing sources.ts run
 * `UPDATE_LEGAL_JSON=1 npx vitest run src/legal/sourcesExport.test.ts` to rewrite it.
 */
import { describe, expect, it } from 'vitest';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { LEGAL_TOPICS } from './sources';

const FILE = resolve(__dirname, '../../../backend/app/export/templates/legal_sources.json');

describe('legal sources JSON copy for the Excel export', () => {
  it('matches sources.ts', () => {
    const text = `${JSON.stringify(LEGAL_TOPICS, null, 1)}\n`;
    if (process.env.UPDATE_LEGAL_JSON) writeFileSync(FILE, text, 'utf8');
    expect(existsSync(FILE)).toBe(true);
    // Compared as data: a Windows checkout may turn the file's line ends into CRLF
    expect(JSON.parse(readFileSync(FILE, 'utf8'))).toEqual(JSON.parse(text));
  });
});
