import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

// iOS zooms the page in when a field under 16 px gets the focus (web 86). Every text field's phone size is therefore
// 16 px or more: a size below that may only come with a wider screen's prefix (desktop:text-sm).
const ROOT = fileURLToPath(new URL('..', import.meta.url)).replace(/\/$/, '');
const SMALL = /^(text-(xs|sm)|text-\[(\d+(\.\d+)?)px\])$/;
// Shown only on a wide screen (the Health page's day table sits in `hidden desktop:block`).
const WIDE_ONLY = new Set(['lib/components/health/DayTableRow.svelte']);
const NOT_TEXT =/type=["'](checkbox|radio|range|hidden|file|color|submit|button)["']/;

function svelteFiles(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const p = join(dir, e.name);
    if (e.isDirectory()) return svelteFiles(p);
    return e.name.endsWith('.svelte') ? [p] : [];
  });
}

/** A tag's attributes up to its closing `>`, skipping a `>` inside `{...}` (as in `oninput={() => ...}`). */
function tagRest(src: string, from: number): string {
  let depth = 0;
  for (let i = from; i < src.length; i++) {
    const c = src[i];
    if (c === '{') depth++;
    else if (c === '}') depth--;
    else if (c === '>' && depth === 0) return src.slice(from, i);
  }
  return src.slice(from);
}

/** The class strings of a file's text fields, with `{name}` filled in from the file's `const name = '...'`. */
function fieldClasses(src: string): string[] {
  const consts = new Map<string, string>();
  for (const m of src.matchAll(/const (\w+)\s*=\s*\n?\s*'([^']*)'/g)) consts.set(m[1]!, m[2]!);
  const out: string[] = [];
  for (const m of src.matchAll(/<(input|textarea|select)\b/g)) {
    const attrs = tagRest(src, m.index + m[0].length);
    if (NOT_TEXT.test(attrs)) continue;
    const cls = /class="([^"]*)"/.exec(attrs)?.[1];
    if (cls) out.push(cls.replace(/\{(\w+)\}/g, (_, n: string) => consts.get(n) ?? ''));
  }
  return out;
}

function tooSmall(cls: string): string[] {
  return cls.split(/\s+/).filter((t) => {
    const m = SMALL.exec(t);
    if (!m) return false;
    return m[3] === undefined || Number(m[3]) < 16;
  });
}

describe('text fields on the phone', () => {
  it('are 16 px or more, so iOS does not zoom in on focus', () => {
    const bad: string[] = [];
    const files = svelteFiles(ROOT);
    for (const f of files) {
      const name = f.slice(ROOT.length + 1);
      if (WIDE_ONLY.has(name)) continue;
      for (const cls of fieldClasses(readFileSync(f, 'utf8'))) {
        const small = tooSmall(cls);
        if (small.length) bad.push(`${name}: ${small.join(' ')}`);
      }
    }
    expect(bad).toEqual([]);
    expect(files.length).toBeGreaterThan(50); // the walk found the components
    for (const w of WIDE_ONLY) expect(files.some((f) => f.endsWith(w))).toBe(true);
  });

  it('finds a small field (the rule itself)', () => {
    expect(tooSmall('h-11 px-3 text-[15px] desktop:text-sm')).toEqual(['text-[15px]']);
    expect(tooSmall('h-11 text-sm')).toEqual(['text-sm']);
    expect(tooSmall('h-11 text-base desktop:text-sm')).toEqual([]);
    expect(fieldClasses("<script>const field = 'a text-xs';</script><input class=\"{field} b\" />")).toEqual(['a text-xs b']);
    expect(fieldClasses('<input type="checkbox" class="text-xs" />')).toEqual([]);
    expect(fieldClasses('<input oninput={() => (x = 1)} class="text-[15px]" />')).toEqual(['text-[15px]']);
  });
});
