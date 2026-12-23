#!/usr/bin/env node
/**
 * 4-agent bug-fixing pipeline orchestrator (Homework 4).
 *
 * Stages: researcher -> research-verifier [gate] -> planner -> bug-fixer [gate]
 *         -> (security-verifier || unit-test-generator) [gates] -> final tests
 *
 * Everything about an agent (model, skills, tools, inputs, outputs, gates, guards)
 * is read from its agents/*.agent.md frontmatter; skills are loaded automatically
 * and appended to the agent's system prompt.
 *
 * Usage: node pipeline/run-pipeline.mjs [--bug 001] [--dry-run] [--from <agent>]
 */
import { spawn, spawnSync } from 'node:child_process';
import { readFileSync, writeFileSync, existsSync, mkdirSync, readdirSync, statSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { join, dirname, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const args = process.argv.slice(2);
const opt = (name, def) => { const i = args.indexOf(`--${name}`); return i >= 0 ? args[i + 1] : def; };
const BUG = opt('bug', '001');
const DRY = args.includes('--dry-run');
const FROM = opt('from', null);
const BUG_DIR = `context/bugs/${BUG}`;
const LOG_DIR = join(ROOT, BUG_DIR, 'logs');
const TIMEOUT_MS = Number(process.env.AGENT_TIMEOUT_MS) || 20 * 60 * 1000;
const PASSING_QUALITY = ['EXCELLENT', 'GOOD', 'ACCEPTABLE'];

const c = { dim: (s) => `\x1b[2m${s}\x1b[0m`, b: (s) => `\x1b[1m${s}\x1b[0m`, g: (s) => `\x1b[32m${s}\x1b[0m`, r: (s) => `\x1b[31m${s}\x1b[0m`, y: (s) => `\x1b[33m${s}\x1b[0m`, cy: (s) => `\x1b[36m${s}\x1b[0m` };
const runLog = { bug: BUG, startedAt: new Date().toISOString(), stages: [], gates: [], loops: [] };

// ---------- agent definitions ----------
function parseFrontmatter(text) {
  const m = text.match(/^---\n([\s\S]*?)\n---\n([\s\S]*)$/);
  if (!m) throw new Error('missing frontmatter');
  const meta = {};
  for (const line of m[1].split('\n')) {
    const kv = line.match(/^(\w+):\s*(.*)$/);
    if (!kv) continue;
    let v = kv[2].trim();
    if (v.startsWith('[')) {
      v = v.slice(1, -1).split(/,(?=(?:[^"]*"[^"]*")*[^"]*$)/).map((s) => s.trim().replace(/^"|"$/g, '')).filter(Boolean);
    }
    meta[kv[1]] = v;
  }
  return { meta, body: m[2] };
}
const sub = (s) => s.replaceAll('{BUG_DIR}', BUG_DIR);
function loadAgent(name) {
  const file = `agents/${name}.agent.md`;
  const { meta, body } = parseFrontmatter(readFileSync(join(ROOT, file), 'utf8'));
  const skills = (meta.skills || []).map((p) => ({ path: p, text: readFileSync(join(ROOT, p), 'utf8') }));
  return { ...meta, file, body: sub(body), skills, inputs: (meta.inputs || []).map(sub), outputs: (meta.outputs || []).map(sub), tools: meta.tools || [] };
}

// ---------- guards ----------
function hashTree(dir) {
  const h = createHash('sha256');
  const walk = (d) => { for (const f of readdirSync(d).sort()) { const p = join(d, f); if (statSync(p).isDirectory()) walk(p); else h.update(relative(ROOT, p)).update(readFileSync(p)); } };
  if (existsSync(join(ROOT, dir))) walk(join(ROOT, dir));
  return h.digest('hex');
}
function runTests() {
  const r = spawnSync('npm', ['test', '--silent'], { cwd: ROOT, encoding: 'utf8' });
  const out = r.stdout + r.stderr;
  const num = (k) => Number((out.match(new RegExp(`ℹ ${k} (\\d+)`)) || [])[1] || 0);
  return { ok: r.status === 0, pass: num('pass'), fail: num('fail'), total: num('tests') };
}

// ---------- run one agent through Claude Code headless ----------
function runAgent(name, extraPrompt = '') {
  const a = loadAgent(name);
  const label = c.b(a.name.padEnd(20));
  for (const inp of a.inputs) {
    if (!DRY && !existsSync(join(ROOT, inp))) throw new Error(`${a.name}: missing input ${inp}`);
  }
  const system = [
    a.body,
    ...a.skills.map((s) => `\n\n---\n# Loaded skill: ${s.path}\n\n${s.text}`),
    `\n\n---\nPipeline context: bug ${BUG}, bug folder ${BUG_DIR}, working directory is the project root. Write outputs exactly to: ${a.outputs.join(', ')}.`,
  ].join('');
  const prompt = `Execute your role for bug ${BUG}. Inputs: ${a.inputs.join(', ')}. ${extraPrompt}`.trim();
  const cli = ['-p', prompt, '--model', a.model, '--append-system-prompt', system,
    '--allowedTools', ...a.tools, '--permission-mode', 'acceptEdits',
    '--output-format', 'stream-json', '--verbose'];

  console.log(`\n${c.cy('▶')} ${label} model=${c.y(a.model)} skills=[${a.skills.map((s) => s.path).join(', ') || '-'}] tools=${a.tools.length}`);
  if (DRY) { console.log(c.dim(`  (dry-run) claude ${cli.slice(0, 4).join(' ')} ...`)); return Promise.resolve({ name: a.name, dry: true }); }

  mkdirSync(LOG_DIR, { recursive: true });
  const guards = Object.fromEntries((a.readOnly || []).map((d) => [d, hashTree(d)]));
  if (a.writableOnly) guards.src = hashTree('src');
  const logLines = [];
  const started = Date.now();
  let toolCalls = 0;

  return new Promise((resolve, reject) => {
    const child = spawn('claude', cli, { cwd: ROOT, stdio: ['ignore', 'pipe', 'pipe'] });
    const timer = setTimeout(() => { child.kill('SIGTERM'); }, TIMEOUT_MS);
    let buf = ''; let result = null; let stderr = '';
    child.stderr.on('data', (d) => { stderr += d; });
    child.stdout.on('data', (d) => {
      buf += d;
      let i;
      while ((i = buf.indexOf('\n')) >= 0) {
        const line = buf.slice(0, i); buf = buf.slice(i + 1);
        if (!line.trim()) continue;
        logLines.push(line);
        let ev; try { ev = JSON.parse(line); } catch { continue; }
        if (ev.type === 'assistant') {
          for (const part of ev.message?.content || []) {
            if (part.type === 'tool_use') {
              toolCalls++;
              const inp = part.input || {};
              const what = inp.file_path ? relative(ROOT, inp.file_path) : inp.command || inp.pattern || '';
              console.log(c.dim(`   ${a.name.padEnd(20)} ↳ ${part.name} ${String(what).slice(0, 90)}`));
            }
          }
        } else if (ev.type === 'result') result = ev;
      }
    });
    child.on('close', (code) => {
      clearTimeout(timer);
      writeFileSync(join(LOG_DIR, `${a.name}.jsonl`), logLines.join('\n'));
      const secs = ((Date.now() - started) / 1000).toFixed(1);
      const stage = { name: a.name, model: a.model, skills: a.skills.map((s) => s.path), seconds: Number(secs), toolCalls,
        costUsd: result?.total_cost_usd ?? null, turns: result?.num_turns ?? null, exitCode: code };
      runLog.stages.push(stage);
      if (code !== 0 || !result || result.is_error) return reject(new Error(`${a.name} failed (exit ${code}) ${stderr.slice(0, 300)}`));
      for (const out of a.outputs) if (!existsSync(join(ROOT, out))) return reject(new Error(`${a.name} did not produce ${out}`));
      for (const [d, h] of Object.entries(guards)) {
        if (hashTree(d) !== h) return reject(new Error(`${a.name} violated guard: modified ${d}/ (not allowed)`));
      }
      console.log(`${c.g('✔')} ${label} ${secs}s · ${toolCalls} tool calls · $${(stage.costUsd ?? 0).toFixed(3)}`);
      resolve(stage);
    });
  });
}

// ---------- gates ----------
const read = (p) => readFileSync(join(ROOT, p), 'utf8');
function gate(name, ok, detail) {
  runLog.gates.push({ name, ok, detail });
  console.log(`  ${ok ? c.g('◆ GATE PASS') : c.r('◆ GATE FAIL')} ${name}: ${detail}`);
  return ok;
}
function researchGate() {
  const m = read(`${BUG_DIR}/research/verified-research.md`).match(/Research Quality:\**\s*\**\s*([A-Z]+)/);
  const level = m ? m[1] : 'UNKNOWN';
  return gate('research-quality', PASSING_QUALITY.includes(level), `level=${level}`);
}
function testGate(stage) {
  const t = runTests();
  return gate(`tests after ${stage}`, t.ok, `${t.pass}/${t.total} pass, ${t.fail} fail`);
}
function securityGate() {
  const txt = read(`${BUG_DIR}/security-report.md`);
  const m = txt.match(/CRITICAL=(\d+)\s+HIGH=(\d+)\s+MEDIUM=(\d+)\s+LOW=(\d+)\s+INFO=(\d+)/);
  if (!m) return gate('security', false, 'Open Findings line missing');
  const [crit, high] = [Number(m[1]), Number(m[2])];
  return gate('security', crit + high === 0, `open CRITICAL=${crit} HIGH=${high} MEDIUM=${m[3]} LOW=${m[4]} INFO=${m[5]}`);
}

// ---------- pipeline ----------
const ORDER = ['bug-researcher', 'research-verifier', 'bug-planner', 'bug-fixer', 'verify-and-test'];
const shouldRun = (stage) => !FROM || ORDER.indexOf(stage) >= ORDER.indexOf(FROM);

async function main() {
  console.log(c.b(`\n═══ 4-Agent Bug Pipeline · bug ${BUG}${DRY ? ' · DRY RUN' : ''} ═══`));
  if (!existsSync(join(ROOT, BUG_DIR, 'bug-context.md'))) throw new Error(`No ${BUG_DIR}/bug-context.md`);
  const before = DRY ? null : runTests();
  if (before) console.log(c.dim(`Baseline: ${before.pass}/${before.total} tests pass`));

  if (shouldRun('bug-researcher')) await runAgent('bug-researcher');
  if (shouldRun('research-verifier')) {
    await runAgent('research-verifier');
    if (!DRY && !researchGate()) {
      runLog.loops.push('research retry');
      console.log(c.y('  ↺ feedback loop: re-running researcher with verifier discrepancies'));
      await runAgent('bug-researcher', `A verifier rejected the previous research. Read ${BUG_DIR}/research/verified-research.md and fix every discrepancy.`);
      await runAgent('research-verifier');
      if (!researchGate()) throw new Error('Research quality still below threshold — stopping.');
    }
  }
  if (shouldRun('bug-planner')) await runAgent('bug-planner');
  if (shouldRun('bug-fixer')) {
    await runAgent('bug-fixer');
    if (!DRY && !testGate('bug-fixer')) throw new Error('Tests fail after fix — stopping (see fix-summary.md).');
  }

  // Security Verifier and Unit Test Generator both depend only on the fix -> run in parallel.
  console.log(c.cy('\n⇉ running security-verifier and unit-test-generator in parallel'));
  await Promise.all([runAgent('security-verifier'), runAgent('unit-test-generator')]);
  if (!DRY && !securityGate()) {
    runLog.loops.push('security remediation');
    console.log(c.y('  ↺ feedback loop: security remediation round (bug-fixer → re-verify)'));
    await runAgent('bug-fixer', `SECURITY REMEDIATION ROUND: read ${BUG_DIR}/security-report.md and fix all OPEN CRITICAL/HIGH findings; update fix-summary.md.`);
    if (!testGate('remediation')) throw new Error('Tests fail after remediation.');
    await Promise.all([runAgent('security-verifier'), runAgent('unit-test-generator', 'Fix-summary was updated after a security remediation; add tests for the new changes and update test-report.md.')]);
    if (!securityGate()) throw new Error('Security findings remain OPEN after remediation.');
  }

  if (!DRY) {
    const after = runTests();
    gate('final test suite', after.ok, `${after.pass}/${after.total} pass (baseline had ${before.total})`);
    runLog.final = { before, after };
  }
}

function writeSummary(error) {
  runLog.finishedAt = new Date().toISOString();
  runLog.status = error ? `FAILED: ${error.message}` : 'SUCCESS';
  if (DRY) return;
  mkdirSync(LOG_DIR, { recursive: true });
  writeFileSync(join(LOG_DIR, 'run-log.json'), JSON.stringify(runLog, null, 2));
  const cost = runLog.stages.reduce((s, x) => s + (x.costUsd || 0), 0);
  const secs = runLog.stages.reduce((s, x) => s + x.seconds, 0);
  const md = [
    `# Pipeline Run Summary — Bug ${BUG}`, '',
    `- Status: **${runLog.status}**`, `- Started: ${runLog.startedAt} · Finished: ${runLog.finishedAt}`,
    `- Agent time (sum): ${secs.toFixed(1)}s · Total cost: $${cost.toFixed(3)}`,
    `- Feedback loops triggered: ${runLog.loops.length ? runLog.loops.join(', ') : 'none'}`,
    runLog.final ? `- Tests: baseline ${runLog.final.before.pass}/${runLog.final.before.total} → final ${runLog.final.after.pass}/${runLog.final.after.total}` : '', '',
    '## Stages', '', '| # | Agent | Model | Skills | Time (s) | Tool calls | Turns | Cost ($) |', '|---|---|---|---|---|---|---|---|',
    ...runLog.stages.map((s, i) => `| ${i + 1} | ${s.name} | ${s.model} | ${s.skills.join(', ') || '-'} | ${s.seconds} | ${s.toolCalls} | ${s.turns ?? '-'} | ${s.costUsd?.toFixed(3) ?? '-'} |`),
    '', '## Gates', '', '| Gate | Result | Detail |', '|---|---|---|',
    ...runLog.gates.map((g) => `| ${g.name} | ${g.ok ? '✅ PASS' : '❌ FAIL'} | ${g.detail} |`), '',
  ].join('\n');
  writeFileSync(join(ROOT, BUG_DIR, 'pipeline-summary.md'), md);
  console.log(c.dim(`\nSummary → ${BUG_DIR}/pipeline-summary.md · log → ${BUG_DIR}/logs/run-log.json`));
}

main()
  .then(() => { writeSummary(); console.log(c.g(c.b('\n✅ Pipeline completed successfully'))); })
  .catch((e) => { writeSummary(e); console.error(c.r(c.b(`\n❌ Pipeline failed: ${e.message}`))); process.exit(1); });
