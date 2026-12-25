import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';

/** User: "דוגמא" with א everywhere. The search synonyms hold the statute's spelling too. */
const files = (dir: string): string[] => readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
  e.isDirectory() ? files(join(dir, e.name)) : /\.tsx?$/.test(e.name) ? [join(dir, e.name)] : []);

describe('spelling', () => {
  it('"דוגמא" is written with א', () => {
    const bad = files(__dirname).filter((f) => !/(synonyms|spelling\.test)\.ts$/.test(f))
      .filter((f) => readFileSync(f, 'utf-8').includes('דוגמה'));
    expect(bad).toEqual([]);
  });
});
