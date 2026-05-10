import {
  chatCompletionNonStream,
  fetchVoiceCorrections,
  saveVoiceCorrections,
  type VoiceCorrectionPairDto,
} from "@/lib/api";

/** Legacy browser-only store (migrated once to disk via API). */
const LEGACY_STORAGE_KEY = "uniflo.voiceCorrectionPairs";
export const MAX_PAIRS = 180;

export type VoiceCorrectionPair = VoiceCorrectionPairDto;

let pairsCache: VoiceCorrectionPair[] | null = null;
let hydrateInflight: Promise<void> | null = null;

function normalizeHit(p: VoiceCorrectionPair): VoiceCorrectionPair {
  const hits = typeof p.hits === "number" && p.hits >= 1 ? p.hits : 1;
  return { ...p, hits };
}

function readLegacyLocalStorage(): VoiceCorrectionPair[] {
  try {
    const raw = localStorage.getItem(LEGACY_STORAGE_KEY);
    if (!raw) return [];
    const j = JSON.parse(raw) as unknown;
    if (!j || typeof j !== "object" || !Array.isArray((j as { pairs?: unknown }).pairs)) return [];
    const pairs = (j as { pairs: unknown[] }).pairs;
    const out: VoiceCorrectionPair[] = [];
    for (const x of pairs) {
      if (!isLegacyPair(x)) continue;
      out.push(normalizeHit(x));
    }
    return out;
  } catch {
    return [];
  }
}

function isLegacyPair(x: unknown): x is VoiceCorrectionPair {
  if (!x || typeof x !== "object") return false;
  const o = x as VoiceCorrectionPair;
  return (
    typeof o.raw === "string" &&
    typeof o.corrected === "string" &&
    typeof o.ts === "number" &&
    (o.hits === undefined || typeof o.hits === "number")
  );
}

function persistLegacyFallback(pairs: VoiceCorrectionPair[]) {
  try {
    localStorage.setItem(LEGACY_STORAGE_KEY, JSON.stringify({ pairs }));
  } catch {
    /* noop */
  }
}

async function migrateLegacyLocalStorageIfNeeded(): Promise<void> {
  if (pairsCache === null) return;
  const legacy = readLegacyLocalStorage();
  if (pairsCache.length > 0 || legacy.length === 0) return;
  pairsCache = legacy.slice(0, MAX_PAIRS).map(normalizeHit);
  try {
    await saveVoiceCorrections(pairsCache);
    localStorage.removeItem(LEGACY_STORAGE_KEY);
  } catch {
    /* keep legacy key until save succeeds */
  }
}

async function hydrateFromApi(): Promise<void> {
  try {
    const pairs = await fetchVoiceCorrections();
    const cached = pairs.map(normalizeHit);
    pairsCache = cached;
    if (cached.length > 0) {
      localStorage.removeItem(LEGACY_STORAGE_KEY);
    }
    await migrateLegacyLocalStorageIfNeeded();
  } catch {
    const legacy = readLegacyLocalStorage().map(normalizeHit);
    /** 请求失败时不要缓存「假空」，否则页面一直认为没有条目且不再重试（磁盘上实际可能有数据）。 */
    pairsCache = legacy.length > 0 ? legacy : null;
  }
}

/** 丢弃缓存并下次重新请求服务端（例如曾离线打开过记忆页）。 */
export function invalidateVoiceCorrectionsCache(): void {
  pairsCache = null;
  hydrateInflight = null;
}

/** Load pairs from disk API once (or legacy localStorage if offline). Idempotent. */
export async function ensureVoiceCorrectionsLoaded(): Promise<void> {
  if (pairsCache !== null) return;
  if (!hydrateInflight) {
    hydrateInflight = hydrateFromApi().finally(() => {
      hydrateInflight = null;
    });
  }
  await hydrateInflight;
}

/** Snapshot for UI / selection (empty until {@link ensureVoiceCorrectionsLoaded} resolves). */
export function listVoiceCorrectionPairs(): VoiceCorrectionPair[] {
  const src = pairsCache ?? [];
  return src.slice().sort((a, b) => b.ts - a.ts);
}

export async function clearVoiceCorrectionMemory(): Promise<void> {
  await saveVoiceCorrections([]);
  pairsCache = [];
  localStorage.removeItem(LEGACY_STORAGE_KEY);
}

function samePairSnapshot(a: VoiceCorrectionPair, b: VoiceCorrectionPair): boolean {
  return a.raw === b.raw && a.corrected === b.corrected && a.ts === b.ts;
}

/** 在记忆页手动改某条对照后写回磁盘；会更新 `ts`。若改后识别稿与发送稿相同或过短则删除该条。 */
export async function replaceVoiceCorrectionPair(
  old: VoiceCorrectionPair,
  nextRaw: string,
  nextCorrected: string,
): Promise<void> {
  await ensureVoiceCorrectionsLoaded();
  const store = pairsCache ?? [];
  const rmIdx = store.findIndex((p) => samePairSnapshot(p, old));
  if (rmIdx < 0) {
    throw new Error("找不到要修改的条目，请先从服务端同步后再试");
  }
  const rest = [...store.slice(0, rmIdx), ...store.slice(rmIdx + 1)];
  const r = nextRaw.trim();
  const c = nextCorrected.trim();
  if (r.length < 2 || c.length < 2 || r === c) {
    pairsCache = rest;
    try {
      await saveVoiceCorrections(pairsCache);
      localStorage.removeItem(LEGACY_STORAGE_KEY);
    } catch (e) {
      persistLegacyFallback(pairsCache);
      throw e;
    }
    return;
  }

  const mergeIdx = rest.findIndex((p) => p.raw === r);
  const keepHits = old.hits ?? 1;
  const next: VoiceCorrectionPair =
    mergeIdx >= 0
      ? {
          raw: r,
          corrected: c,
          ts: Date.now(),
          hits: Math.max(rest[mergeIdx].hits ?? 1, keepHits),
        }
      : { raw: r, corrected: c, ts: Date.now(), hits: keepHits };

  const withoutDupRaw =
    mergeIdx >= 0 ? [...rest.slice(0, mergeIdx), ...rest.slice(mergeIdx + 1)] : rest;

  pairsCache = [next, ...withoutDupRaw.filter((p) => !(p.raw === r && p.corrected === c))].slice(
    0,
    MAX_PAIRS,
  );

  try {
    await saveVoiceCorrections(pairsCache);
    localStorage.removeItem(LEGACY_STORAGE_KEY);
  } catch (e) {
    persistLegacyFallback(pairsCache);
    throw e;
  }
}

/** 删除单条对照（与列表展示一致：按 raw / corrected / ts 匹配）。 */
export async function removeVoiceCorrectionPair(old: VoiceCorrectionPair): Promise<void> {
  await ensureVoiceCorrectionsLoaded();
  const store = pairsCache ?? [];
  const next = store.filter((p) => !samePairSnapshot(p, old));
  if (next.length === store.length) {
    throw new Error("找不到要删除的条目，请先从服务端同步后再试");
  }
  pairsCache = next;
  try {
    await saveVoiceCorrections(pairsCache);
    localStorage.removeItem(LEGACY_STORAGE_KEY);
  } catch (e) {
    persistLegacyFallback(pairsCache);
    throw e;
  }
}

/** After a successful send: if user changed text vs pipeline final, remember raw → corrected. */
export async function recordVoiceCorrectionPair(raw: string, corrected: string): Promise<void> {
  const r = raw.trim();
  const c = corrected.trim();
  if (r.length < 2 || c.length < 2 || r === c) return;

  await ensureVoiceCorrectionsLoaded();
  const store = pairsCache ?? [];
  const idx = store.findIndex((p) => p.raw === r);
  const prevHits = idx >= 0 ? store[idx].hits ?? 1 : 0;
  const next: VoiceCorrectionPair =
    idx >= 0
      ? { raw: r, corrected: c, ts: Date.now(), hits: prevHits + 1 }
      : { raw: r, corrected: c, ts: Date.now(), hits: 1 };

  const rest =
    idx >= 0 ? [...store.slice(0, idx), ...store.slice(idx + 1)] : store;

  pairsCache = [next, ...rest.filter((p) => p.raw !== r)].slice(0, MAX_PAIRS);

  try {
    await saveVoiceCorrections(pairsCache);
    localStorage.removeItem(LEGACY_STORAGE_KEY);
  } catch (e) {
    persistLegacyFallback(pairsCache);
    throw e;
  }
}

/** User-visible toast line after a correction pair was persisted (disk or attempted). */
export function formatVoiceCorrectionRecordedToast(raw: string, corrected: string): string {
  const ellipsize = (s: string, max: number) =>
    s.length <= max ? s : `${s.slice(0, Math.max(0, max - 1))}…`;
  const a = ellipsize(raw.trim(), 34);
  const b = ellipsize(corrected.trim(), 34);
  return `已记下语音纠正对照并写入记忆文件：「${a}」→「${b}」`;
}

/** 字级 Dice 系数；用于同一句口语被识别成「略有不同的错稿」时仍能关联到记忆。 */
export function charDiceSimilarity(a: string, b: string): number {
  const x = a.replace(/\s+/g, "");
  const y = b.replace(/\s+/g, "");
  if (!x.length || !y.length) return 0;
  if (x === y) return 1;
  const cx = new Map<string, number>();
  for (const ch of x) cx.set(ch, (cx.get(ch) ?? 0) + 1);
  let inter = 0;
  const cy = new Map<string, number>();
  for (const ch of y) cy.set(ch, (cy.get(ch) ?? 0) + 1);
  for (const [ch, n] of cx) {
    inter += Math.min(n, cy.get(ch) ?? 0);
  }
  return (2 * inter) / (x.length + y.length);
}

/**
 * 为当前识别稿挑选习惯对照：整段包含 raw 优先；否则用与 raw 的字形相近度；
 * 再辅以 hits、条长，避免「同一句第二次识别措辞变了」就完全选不中记忆。
 */
export function scorePairForDraft(draft: string, p: VoiceCorrectionPair): number {
  const d = draft.trim();
  const r = p.raw.trim();
  if (r.length < 2) return -1;
  const hits = typeof p.hits === "number" && p.hits >= 1 ? p.hits : 1;
  if (d.includes(r)) {
    return 50_000 + hits * 200 + Math.min(r.length, 120) * 2;
  }
  const dice = charDiceSimilarity(d, r);
  const short = Math.min(d.length, r.length);
  /** 太短时 Dice 不稳，提高门槛 */
  const needDice = short < 8 ? 0.52 : short < 16 ? 0.44 : 0.38;
  if (short >= 4 && dice >= needDice) {
    return dice * 8000 + hits * 120 + Math.min(r.length, 120);
  }
  return -1;
}

/** Prefer phrases that appear in the draft or resemble it; pad with highest-hit habits */
export async function selectPairsForDraft(draft: string, limit = 36): Promise<VoiceCorrectionPair[]> {
  await ensureVoiceCorrectionsLoaded();
  const d = draft.trim();
  if (!d) return [];
  const all = listVoiceCorrectionPairs();
  const ranked = all
    .map((p) => ({ p, s: scorePairForDraft(d, p) }))
    .filter((x) => x.s > 0)
    .sort((a, b) => b.s - a.s);
  const seen = new Set<string>();
  const out: VoiceCorrectionPair[] = [];
  for (const { p } of ranked) {
    if (seen.has(p.raw)) continue;
    seen.add(p.raw);
    out.push(p);
    if (out.length >= limit) break;
  }
  if (out.length < limit) {
    const byHits = [...all].sort((a, b) => (b.hits ?? 1) - (a.hits ?? 1));
    for (const p of byHits) {
      if (out.length >= limit) break;
      if (seen.has(p.raw)) continue;
      seen.add(p.raw);
      out.push(p);
    }
  }
  return out;
}

/** 确定性替换：识别稿里仍能字面命中 raw 时直接改成 corrected（最长 raw 优先）。 */
export function applyStoredPhraseReplacements(draft: string, pairs: VoiceCorrectionPair[]): string {
  let out = draft;
  const sorted = [...pairs]
    .filter((p) => p.raw.trim().length >= 2 && p.raw !== p.corrected)
    .sort((a, b) => b.raw.trim().length - a.raw.trim().length);
  for (const p of sorted) {
    const r = p.raw;
    if (!out.includes(r)) continue;
    out = out.split(r).join(p.corrected);
  }
  return out;
}

export async function correctVoiceTranscriptWithModel(
  model: string,
  draft: string,
  pairs: VoiceCorrectionPair[],
): Promise<string> {
  const trimmed = draft.trim();
  if (!trimmed || pairs.length === 0) return draft;

  const lines = pairs.map((p) => {
    const n = typeof p.hits === "number" ? p.hits : 1;
    return `- 「${p.raw}」→「${p.corrected}」（习惯 ${n} 次）`;
  });
  const userPrompt = [
    "你是中文语音识别结果的校对助手。",
    "下面列出用户过往在语音输入后手动改成并成功发送的文字对照（前半为当时的识别稿或片段，后半为用户最终发送稿）。",
    "注意：同一句话第二次语音识别得到的字词常与第一次不完全相同（识别引擎随机误差）。若你能判断「当前语音稿」与某一习惯的识别稿讲的是同一句或同一意图，应优先把输出对齐到该习惯的「发送稿」（允许为衔接做最小字面修补）。",
    "若与所有习惯都不相关，保持当前语音稿一字不改。不要扩写、不要加修辞、不要擅自加标点发挥。",
    "",
    "习惯对照：",
    ...lines,
    "",
    "当前语音稿：",
    trimmed,
    "",
    "只输出校对后的正文本身，不要解释、不要引号包裹。",
  ].join("\n");

  const { content } = await chatCompletionNonStream(model, userPrompt, undefined, {
    timeoutMs: 35_000,
    enableWebSearch: false,
    enableWorkspaceSearch: false,
    recordRunsInWorkspace: false,
  });
  const out = typeof content === "string" ? content.trim() : "";
  return out.length > 0 ? out : draft;
}

/**
 * After ASR settles: optionally run model correction using remembered pairs.
 * Returns the final text the user should be on if they did not type over the ASR draft during the request.
 */
export async function runVoiceComposerPipeline(args: {
  asrCombined: string;
  model: string | null;
  memoryEnabled: boolean;
  setInput: (updater: (prev: string) => string) => void;
}): Promise<{ pipelineFinal: string }> {
  const asr = args.asrCombined.trim();
  if (!asr || !args.memoryEnabled || !args.model) {
    return { pipelineFinal: asr };
  }
  const pairs = await selectPairsForDraft(asr);
  if (!pairs.length) {
    return { pipelineFinal: asr };
  }
  const afterPhrase = applyStoredPhraseReplacements(asr, pairs);
  const draftForModel = afterPhrase.trim() !== asr.trim() ? afterPhrase.trim() : asr;
  try {
    const corrected = await correctVoiceTranscriptWithModel(args.model, draftForModel, pairs);
    const appliedBase = afterPhrase.trim() !== asr.trim() ? afterPhrase.trim() : asr;
    const cand = corrected.trim();
    const applied =
      cand.length > 0 && cand !== appliedBase ? cand : appliedBase;
    let pipelineFinal = asr;
    args.setInput((cur) => {
      if (cur.trim() !== asr) {
        pipelineFinal = cur.trim();
        return cur;
      }
      pipelineFinal = applied;
      return applied;
    });
    return { pipelineFinal };
  } catch {
    const fb = afterPhrase.trim() !== asr.trim() ? afterPhrase.trim() : asr;
    args.setInput((cur) => {
      if (cur.trim() !== asr) {
        return cur;
      }
      return fb;
    });
    return { pipelineFinal: fb };
  }
}
