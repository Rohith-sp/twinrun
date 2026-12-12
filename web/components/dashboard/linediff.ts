export type DiffLine = { kind: "same" | "add" | "del"; a?: number; b?: number; text: string };

/** Line diff by longest common subsequence. Inputs here are a few hundred lines. */
export function lineDiff(left: string, right: string): DiffLine[] {
  const a = left.split("\n");
  const b = right.split("\n");
  const n = a.length, m = b.length;
  const lcs: Uint32Array[] = Array.from({ length: n + 1 }, () => new Uint32Array(m + 1));
  for (let i = n - 1; i >= 0; i--)
    for (let j = m - 1; j >= 0; j--)
      lcs[i][j] = a[i] === b[j] ? lcs[i + 1][j + 1] + 1 : Math.max(lcs[i + 1][j], lcs[i][j + 1]);
  const out: DiffLine[] = [];
  let i = 0, j = 0;
  while (i < n && j < m) {
    if (a[i] === b[j]) { out.push({ kind: "same", a: i + 1, b: j + 1, text: a[i] }); i++; j++; }
    else if (lcs[i + 1][j] >= lcs[i][j + 1]) { out.push({ kind: "del", a: i + 1, text: a[i] }); i++; }
    else { out.push({ kind: "add", b: j + 1, text: b[j] }); j++; }
  }
  while (i < n) { out.push({ kind: "del", a: i + 1, text: a[i] }); i++; }
  while (j < m) { out.push({ kind: "add", b: j + 1, text: b[j] }); j++; }
  return out;
}

/** Collapse long unchanged runs, keeping `context` lines around each change. */
export function hunks(lines: DiffLine[], context = 3): (DiffLine | { kind: "skip"; count: number })[] {
  const keep = new Array(lines.length).fill(false);
  lines.forEach((l, i) => {
    if (l.kind !== "same") for (let k = Math.max(0, i - context); k <= Math.min(lines.length - 1, i + context); k++) keep[k] = true;
  });
  const out: (DiffLine | { kind: "skip"; count: number })[] = [];
  let skipped = 0;
  lines.forEach((l, i) => {
    if (keep[i]) { if (skipped) out.push({ kind: "skip", count: skipped }); skipped = 0; out.push(l); }
    else skipped++;
  });
  if (skipped) out.push({ kind: "skip", count: skipped });
  return out;
}
