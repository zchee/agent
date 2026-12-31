#!/usr/bin/env node
// Entry-level three-way merge of a JSON array at a conflicted index entry (a rebase or merge stop).
//
// Usage: node json-merge3.mjs <path> <array-field> <key-field>[,<key-field>...]
//
// <path> is relative to the repository root. The file is a JSON object holding an array of objects
// under <array-field>; entries are matched by the listed key fields. Index stage 1 is the replayed
// commit's parent, stage 2 is HEAD, stage 3 is the replayed commit. Starting from HEAD's entries,
// entries the commit removed relative to its parent are dropped and entries it added or rewrote are
// taken from the commit. Every other top-level field is merged the same way: the commit's value
// where the commit changed it, HEAD's otherwise, and an error when both changed it differently.
// A textual union is wrong for such files: it keeps an entry the commit deleted.
//
// A commit whose version is present but empty (an accidental wipe that upstream later restored) is
// treated as touching nothing, so HEAD is kept. A commit that deletes the file, or a HEAD that lacks
// it, is a modify/delete conflict and is left to a person.
//
// Repeated keys occur in real histories and are tolerated: every HEAD entry is kept (each one that
// the commit changed is replaced by the commit's entry), and on the parent and commit side the last
// entry with a key is the one compared. An entry without a key field is an error, since it usually
// means the wrong key was named.
//
// The result keeps the commit's field order and is written with two-space indentation and a
// trailing newline; `git add` it after review.
import { execFileSync } from 'node:child_process';
import { writeFileSync } from 'node:fs';

const fail = (msg) => {
  console.error(`json-merge3: ${msg}`);
  process.exit(1);
};

const args = process.argv.slice(2);
if (args.length !== 3) {
  console.error('usage: node json-merge3.mjs <path> <array-field> <key-field>[,<key-field>...]');
  process.exit(2);
}
const [path, arrayField, keySpec] = args;
const keyFields = keySpec.split(',').filter((f) => f !== '');
if (keyFields.length === 0) fail('no key field given');

const git = (...a) => execFileSync('git', a, { encoding: 'utf8', maxBuffer: 1 << 28, stdio: ['ignore', 'pipe', 'pipe'] });
process.chdir(git('rev-parse', '--show-toplevel').trim());

const stages = new Set(
  git('ls-files', '-u', '-z', '--', path)
    .split('\0')
    .filter((l) => l !== '')
    .map((l) => Number(l.split('\t')[0].split(' ')[2])),
);
if (stages.size === 0) fail(`${path} is not conflicted in the index`);
if (!stages.has(2)) fail(`HEAD deleted ${path} while the commit changed it; resolve this modify/delete conflict by hand`);
if (!stages.has(3)) fail(`the commit deletes ${path} while HEAD changed it; resolve this modify/delete conflict by hand`);

const stage = (n) => (stages.has(n) ? git('show', `:${n}:${path}`) : '');
const parse = (text, side) => {
  try {
    return JSON.parse(text);
  } catch (e) {
    return fail(`${side} version of ${path} is not valid JSON: ${e.message}`);
  }
};
const isObject = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const entries = (doc, side) => {
  const list = isObject(doc) ? doc[arrayField] : undefined;
  if (!Array.isArray(list)) fail(`${side} version of ${path} has no array at "${arrayField}"`);
  return list;
};
const key = (e, side) => {
  const parts = keyFields.map((f) => (isObject(e) ? e[f] : undefined));
  if (parts.some((v) => v === undefined || v === null)) {
    fail(`${side} entry lacks key field(s) ${keyFields.join(',')}: ${JSON.stringify(e).slice(0, 200)}`);
  }
  return JSON.stringify(parts);
};
const reportDuplicates = (list, side, rule) => {
  const seen = new Set();
  const dups = new Set();
  for (const e of list) {
    const k = key(e, side);
    if (seen.has(k)) dups.add(k);
    seen.add(k);
  }
  if (dups.size > 0) console.error(`json-merge3: ${side} repeats key(s) ${[...dups].join(' ')}; ${rule}`);
};
const write = (doc) => writeFileSync(path, `${JSON.stringify(doc, null, 2)}\n`);

const ours = parse(stage(2), 'HEAD');
const ourList = entries(ours, 'HEAD');
const theirsText = stage(3);
if (theirsText.trim() === '') {
  write(ours);
  console.log(`theirs empty: kept HEAD (${ourList.length} entries)`);
  process.exit(0);
}
const theirs = parse(theirsText, 'commit');
const baseText = stage(1);
const base = baseText.trim() === '' ? { [arrayField]: [] } : parse(baseText, 'parent');
const baseList = entries(base, 'parent');
const theirList = entries(theirs, 'commit');
reportDuplicates(ourList, 'HEAD', 'every copy is kept');
reportDuplicates(baseList, 'parent', 'the last one is compared');
reportDuplicates(theirList, 'commit', 'the last one is used');

const baseBy = new Map(baseList.map((e) => [key(e, 'parent'), JSON.stringify(e)]));
const theirsBy = new Map(theirList.map((e) => [key(e, 'commit'), e]));
const removed = [...baseBy.keys()].filter((k) => !theirsBy.has(k));
const changed = [...theirsBy].filter(([k, e]) => baseBy.get(k) !== JSON.stringify(e)).map(([k]) => k);
const removedSet = new Set(removed);
const changedSet = new Set(changed);
const out = [];
const seen = new Set();
for (const e of ourList) {
  const k = key(e, 'HEAD');
  if (removedSet.has(k)) continue;
  out.push(changedSet.has(k) ? theirsBy.get(k) : e);
  seen.add(k);
}
for (const k of changed) if (!seen.has(k)) out.push(theirsBy.get(k));

const ABSENT = Symbol('absent');
const field = (doc, f) => (Object.hasOwn(doc, f) ? doc[f] : ABSENT);
const same = (a, b) => (a === ABSENT || b === ABSENT ? a === b : JSON.stringify(a) === JSON.stringify(b));
const merged = {};
const order = [...Object.keys(theirs), ...Object.keys(ours).filter((f) => !Object.hasOwn(theirs, f))];
for (const f of order) {
  if (f === arrayField) {
    merged[f] = out;
    continue;
  }
  const [b, o, t] = [field(base, f), field(ours, f), field(theirs, f)];
  let v;
  if (same(t, b)) v = o;
  else if (same(o, b) || same(o, t)) v = t;
  else fail(`HEAD and the commit both changed the top-level field "${f}"; resolve it by hand`);
  if (v !== ABSENT) merged[f] = v;
}
write(merged);
console.log(
  `ours=${ourList.length} removed=${removed.join(' ') || 'none'} added/changed=${changed.join(' ') || 'none'} result=${out.length}`,
);
