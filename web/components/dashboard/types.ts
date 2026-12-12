/** Shapes of twinrun/bundle.py output and web/public/demo/index.json. */

export type Clip = { text: string; truncated: boolean; bytes: number };
export type Execution = {
  status: string; exit_code: number | null; deleted_files: string[];
  stdout: Clip; stderr: Clip; files: Record<string, Clip>;
} | null;

export type FieldDiff = { field: string; expected: string; actual: string };
export type RecordDiff = { record: number; expected: string; actual: string; fields?: FieldDiff[] };
export type OutputDiff = { matched: number; total: number; differences: RecordDiff[]; missing?: string };
export type Comparison = {
  parity: boolean; matched: number; total: number; oracle_status: string; python_status: string;
  outputs: Record<string, OutputDiff>;
} | null;

export type Uncovered = { line: number; source_line: string; verb: string; source: string };
export type ParagraphCoverage = { total: number; covered: number; ratio: number; reached: boolean; uncovered: Uncovered[] };
export type Trust = "TESTED" | "PARTIAL" | "UNTESTED" | "FAILING";

export type FunctionResult = {
  id: string; name: string; source_lines: [number, number]; cobol: string; python: string;
  trust: Trust; sensitive: boolean; cobol_coverage: ParagraphCoverage | null; coverage: number | null;
  branch_coverage: number; python_reached: boolean; parity: boolean | null; reached: boolean;
  attribution: "direct" | "upstream" | "unattributed" | null; survivors: number; unsupported: boolean;
  records: { total: number; matched: number; mismatched: number };
  mutants: { killed: number; total: number; survivors: Mutant[] };
  assumptions: string[]; explanation: string; model_id: string; prompt_hash: string;
};

export type Result = {
  parity: boolean; matched: number; total: number;
  splits?: Record<string, { parity: boolean; matched: number; total: number }>;
  cobol_coverage: { total: number; covered: number; ratio: number; measured_on?: string; paragraphs: Record<string, ParagraphCoverage> } | null;
  attribution: { fields: string[]; direct: string[]; upstream: string[]; unattributed_differences?: boolean };
  functions: FunctionResult[]; replayed: boolean; claim: string; baseline: boolean;
};

export type DataItem = {
  name: string; line: number; level: number; pic: string | null; usage: string; offset: number; length: number;
  occurs: number; parent: string | null; digits?: number; scale?: number; signed?: boolean; children?: DataItem[];
};
export type Paragraph = { name: string; line: number; start: number; end: number; source: string };
export type Hazard = { id: string; kind?: string; class: string; line: number; line_start?: number; line_end?: number; paragraph: string | null; reason: string };
export type Edge = { from: string; to: string; line: number };
export type Analysis = {
  expanded_source: string; source_map?: { file: string; line: number }[]; paragraphs: Paragraph[]; hazards: Hazard[];
  calls: Edge[]; fallthrough: Edge[]; unsupported: { line: number; construct: string; paragraph: string | null; reason: string }[];
  data_tree: DataItem[]; files: { name: string; assign: string; organization: string; record: string; record_length?: number; modes: string[]; layout?: DataItem[]; line: number }[];
  input_layouts: Record<string, DataItem[]>; layout_complete?: boolean;
};

export type Mutant = { id: string; operator: string; line: number; function: string; status: "killed" | "survived" | "invalid"; python_status?: string; diff?: string };
export type LedgerRow = Record<string, unknown> & { seq: number; stage: string; status: string; timestamp?: string; unit?: string };

export type Bundle = {
  id: string; label: { module?: string; config?: string; seed?: string; kind?: string; candidate?: string; corpus?: string; evaluated?: string };
  status: "queued" | "running" | "completed" | "failed"; stage: string; error?: string | null; replayed?: boolean;
  config: { model?: string; provider?: string; max_mutants?: number; max_repair_attempts?: number; seed?: number };
  provenance: Record<string, string | null | undefined>;
  ledger: LedgerRow[]; decisions: Record<string, unknown>[];
  analysis: Analysis | null; result: Result | null;
  diff: { train: Comparison; holdout: Comparison };
  outputs: Record<"train" | "holdout", { oracle: Execution; python: Execution }>;
  trace: { train: Record<string, number> | null; holdout: Record<string, number> | null };
  corpus: Record<"train" | "holdout", { files?: Record<string, Clip>; sha256?: string | null }>;
  translation: { program: string | null; functions: { name: string; python?: string; assumptions?: string[] }[] };
  mutation: { mutants: Mutant[]; killed: number; total: number; invalid: number; limits: string } | null;
  source: string | null;
};

export type IndexRun = {
  key: string; module: string; config: string; seed: string; model?: string; status: string; error?: string | null;
  parity: boolean | null; parity_ratio: number | null; matched: number | null; total: number | null;
  holdout_parity_ratio: number | null; mutation_killed: number | null; mutation_total: number | null;
  mutation_score: number | null; cobol_coverage: number | null; repair_attempts: number | null;
  functions_needing_inspection: number | null; elapsed_seconds: number | null; tokens: number | null; model_calls: number;
  hazard_detection?: { planted: number; detected: number; matched: number; recall: number; precision: number } | null;
};
export type OfflineRun = {
  key: string; module: string; candidate: string; corpus: "seeds" | "generated"; status: string;
  parity: boolean | null; matched: number | null; total: number | null;
  splits?: Record<string, { parity: boolean; matched: number; total: number }>;
};
export type DemoIndex = {
  modules: Record<string, { title: string; summary: string; reference: string; seed_inputs: Record<string, string>;
    copybooks: Record<string, string>; planted_hazards: { id: string; class: string; line_start: number; line_end: number; paragraph: string; reason: string }[] }>;
  runs: IndexRun[]; configs: Record<string, string>; offline: OfflineRun[];
};
