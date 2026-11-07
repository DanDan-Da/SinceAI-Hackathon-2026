/* Plimsoll overlay: generic rule evaluator + drawing overlay. No ship values, rule formulas or clause logic live here:
   everything comes from the embedded payload (the rule's own YAML expressions and the ship file's facts). */
'use strict';
const EPS = 1e-9;

/* ---- tiny safe expression parser (same grammar as src/engine/expr.py) ---- */
function tokenize(s) {
  const out = []; const re = /\s*(?:(\d+\.?\d*(?:e[+-]?\d+)?|\.\d+)|([A-Za-z_]\w*)|(\*\*|<=|>=|==|!=|[-+*\/()<>,]))/gy;
  let m, last = 0;
  while (last < s.trim().length + (s.length - s.trimStart().length) && (m = re.exec(s))) {
    last = re.lastIndex;
    out.push(m[1] !== undefined ? {t: 'num', v: parseFloat(m[1])} : m[2] !== undefined ? {t: 'id', v: m[2]} : {t: 'op', v: m[3]});
  }
  if (s.slice(re.lastIndex).trim() !== '') throw new Error('Bad expression: ' + s);
  return out;
}
function parse(src) {
  const toks = tokenize(src); let i = 0;
  const peek = () => toks[i], next = () => toks[i++];
  const isOp = (v) => peek() && peek().t === 'op' && peek().v === v;
  const isId = (v) => peek() && peek().t === 'id' && peek().v === v;
  function orExpr() { let n = andExpr(); while (isId('or')) { next(); n = {k: 'or', a: n, b: andExpr()}; } return n; }
  function andExpr() { let n = notExpr(); while (isId('and')) { next(); n = {k: 'and', a: n, b: notExpr()}; } return n; }
  function notExpr() { if (isId('not')) { next(); return {k: 'not', a: notExpr()}; } return cmp(); }
  function cmp() {
    const first = add(); const ops = [], rest = [];
    while (peek() && peek().t === 'op' && ['<', '<=', '>', '>=', '==', '!='].includes(peek().v)) { ops.push(next().v); rest.push(add()); }
    return ops.length ? {k: 'cmp', first, ops, rest} : first;
  }
  function add() { let n = mul(); while (isOp('+') || isOp('-')) { const o = next().v; n = {k: 'bin', o, a: n, b: mul()}; } return n; }
  function mul() { let n = unary(); while (isOp('*') || isOp('/')) { const o = next().v; n = {k: 'bin', o, a: n, b: unary()}; } return n; }
  function unary() { if (isOp('-')) { next(); return {k: 'neg', a: unary()}; } if (isOp('+')) { next(); return unary(); } return pow(); }
  function pow() {
    const base = atom();
    if (isOp('**')) { next(); const e = next(); if (!e || e.t !== 'num' || !Number.isInteger(e.v) || e.v < 0) throw new Error('Exponent must be a non-negative integer'); return {k: 'pow', a: base, e: e.v}; }
    return base;
  }
  function atom() {
    const t = next(); if (!t) throw new Error('Unexpected end');
    if (t.t === 'num') return {k: 'num', v: t.v};
    if (t.t === 'id') {
      if (isOp('(')) {
        if (!['min', 'max', 'abs'].includes(t.v)) throw new Error('Function not allowed: ' + t.v);
        next(); const args = []; if (!isOp(')')) { do { args.push(add()); } while (isOp(',') && next()); }
        if (!isOp(')')) throw new Error('Missing )'); next(); return {k: 'call', f: t.v, args};
      }
      return {k: 'name', v: t.v};
    }
    if (t.v === '(') { const n = orExpr(); if (!isOp(')')) throw new Error('Missing )'); next(); return n; }
    throw new Error('Unexpected ' + t.v);
  }
  const tree = orExpr(); if (i !== toks.length) throw new Error('Trailing input: ' + src); return tree;
}
function evaluate(n, env) {
  switch (n.k) {
    case 'num': return n.v;
    case 'name': if (!(n.v in env)) throw new Error('Unknown name ' + n.v); return env[n.v];
    case 'neg': return -evaluate(n.a, env);
    case 'pow': return Math.pow(evaluate(n.a, env), n.e);
    case 'not': return !evaluate(n.a, env);
    case 'and': return !!evaluate(n.a, env) && !!evaluate(n.b, env);
    case 'or': return !!evaluate(n.a, env) || !!evaluate(n.b, env);
    case 'bin': { const a = evaluate(n.a, env), b = evaluate(n.b, env); return n.o === '+' ? a + b : n.o === '-' ? a - b : n.o === '*' ? a * b : a / b; }
    case 'call': { const v = n.args.map((a) => evaluate(a, env)); return n.f === 'min' ? Math.min(...v) : n.f === 'max' ? Math.max(...v) : Math.abs(v[0]); }
    case 'cmp': {
      let left = evaluate(n.first, env);
      for (let j = 0; j < n.ops.length; j++) {
        const right = evaluate(n.rest[j], env), o = n.ops[j];
        const ok = o === '<=' ? left <= right + EPS : o === '<' ? left < right - EPS : o === '>=' ? left >= right - EPS
                 : o === '>' ? left > right + EPS : o === '==' ? Math.abs(left - right) <= EPS : Math.abs(left - right) > EPS;
        if (!ok) return false; left = right;
      }
      return true;
    }
  }
  throw new Error('Unsupported node ' + n.k);
}
const cache = new Map();
const compiled = (s) => { if (!cache.has(s)) cache.set(s, parse(s)); return cache.get(s); };

/* ---- payload helpers ---- */
const round9 = (v) => Math.round(v * 1e9) / 1e9;
function unknownKeys(P) { return Object.keys(P.facts).filter((k) => P.facts[k].kind === 'range'); }
function factValue(P, name, ctx, depth = 0) {
  const f = P.facts[name];
  if (!f) throw new Error('Missing fact ' + name);
  if (f.kind === 'fixed') return f.value;
  if (f.kind === 'range') return ctx.unknown[name];
  if (f.kind === 'computed') {
    const env = {}; for (const d of f.deps) env[d] = factValue(P, d, ctx, depth + 1);
    return evaluate(compiled(f.expr), env);
  }
  throw new Error('Unresolved fact ' + name);
}
/* distance aft of the FP (m) for a frame number, from the ship's own datum (frame_zero, spacing, FP offset / AP-FP length) */
function positionAft(P, frame, ctx) {
  const sp = factValue(P, 'frame_spacing', ctx);
  return round9(ctx.zero === 'FP' ? frame * sp + factValue(P, 'fp_offset', ctx) : factValue(P, 'ap_to_fp', ctx) - frame * sp);
}
function frameAt(P, posAft, ctx) {
  const sp = factValue(P, 'frame_spacing', ctx);
  return ctx.zero === 'FP' ? (posAft - factValue(P, 'fp_offset', ctx)) / sp : (factValue(P, 'ap_to_fp', ctx) - posAft) / sp;
}
function ruleEnv(P, ctx, frame) {
  const env = {};
  for (const inp of P.rule.inputs) {
    env[inp.name] = inp.fact ? factValue(P, inp.fact, ctx)
      : positionAft(P, inp.from_frame === P.rule.scan_input ? frame : factValue(P, inp.from_frame, ctx), ctx);
  }
  for (const [k, v] of Object.entries(P.rule.derived)) env[k] = evaluate(compiled(v), env);
  return env;
}
function outcomeAt(P, ctx, frame) {
  const env = ruleEnv(P, ctx, frame);
  const ok = evaluate(compiled(P.rule.check), env);
  const margin = P.rule.margin ? evaluate(compiled(P.rule.margin), env) : null;
  return {ok, margin, env};
}
/* every combination of corners and midpoints of the unknown ranges (3^k) plus a dense grid for classification */
function samples(P, n) {
  const keys = unknownKeys(P); let combos = [{}];
  for (const k of keys) {
    const [lo, hi] = [P.facts[k].lo, P.facts[k].hi];
    const pts = Array.from({length: n + 1}, (_, i) => lo + (hi - lo) * i / n);
    combos = combos.flatMap((c) => pts.map((p) => ({...c, [k]: p})));
  }
  return combos;
}
function robust(P, zero, frame, n = 10) {
  let pass = 0, fail = 0, worst = null;
  const all = samples(P, n);
  for (const unknown of all) {
    const r = outcomeAt(P, {unknown, zero}, frame);
    if (r.ok) pass++; else fail++;
  }
  const verdict = fail === 0 ? 'PASS' : pass === 0 ? 'FAIL' : 'DEPENDS_ON';
  for (const unknown of samples(P, 2)) {
    const m = outcomeAt(P, {unknown, zero}, frame).margin;
    if (m !== null) worst = worst === null ? m : (verdict === 'FAIL' ? Math.max(worst, m) : Math.min(worst, m));
  }
  return {verdict, margin: worst};
}
/* possible / certain window in frame coordinates (per datum), over all corners of the unknowns */
function windowFrames(P, zero) {
  const o = P.rule.overlay; if (!o) return null;
  let possible = [Infinity, -Infinity], certain = [-Infinity, Infinity];
  for (const unknown of samples(P, 1)) {
    const ctx = {unknown, zero}; const env = ruleEnv(P, ctx, 0);
    const a = frameAt(P, env[o.low], ctx), b = frameAt(P, env[o.high], ctx);
    const lo = Math.min(a, b), hi = Math.max(a, b);
    possible = [Math.min(possible[0], lo), Math.max(possible[1], hi)];
    certain = [Math.max(certain[0], lo), Math.min(certain[1], hi)];
  }
  return {possible, certain: certain[0] <= certain[1] ? certain : null};
}
/* A result is only final when every input is VERIFIED; with any ASSUMED fact it is provisional, never shown as PASS/FAIL. */
const anyAssumed = (P) => Object.values(P.facts).some((f) => f.basis === 'ASSUMED');
function label(verdict, assumed) {
  if (verdict === 'PASS' || verdict === 'FAIL') return assumed ? 'PROVISIONAL ' + verdict : verdict;
  return verdict.replace(/_/g, ' ');
}
if (typeof module !== 'undefined') module.exports = {anyAssumed, label, parse, evaluate, outcomeAt, robust, windowFrames, positionAft, frameAt, samples, unknownKeys, ruleEnv};
