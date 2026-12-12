/** LLM providers the dashboard can configure. `backend` is the TwinRun gateway provider it maps to. */
export type PresetId =
  | "gemini" | "anthropic" | "openai" | "groq" | "openrouter" | "mistral" | "deepseek"
  | "together" | "cerebras" | "omniroute" | "ollama" | "custom";

export type Preset = {
  id: PresetId; label: string;
  backend: "gemini" | "anthropic" | "groq" | "openrouter" | "omniroute" | "openai-compatible";
  baseUrl?: string; keyOptional?: boolean; keyHint: string; suggested: string[];
};

export const PRESETS: Preset[] = [
  { id: "gemini", label: "Google Gemini", backend: "gemini", keyHint: "AIza…", suggested: ["gemini-3.5-flash", "gemini-3.5-pro"] },
  { id: "anthropic", label: "Anthropic Claude", backend: "anthropic", keyHint: "sk-ant-…", suggested: ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"] },
  { id: "openai", label: "OpenAI", backend: "openai-compatible", baseUrl: "https://api.openai.com/v1", keyHint: "sk-…", suggested: [] },
  { id: "groq", label: "Groq", backend: "groq", baseUrl: "https://api.groq.com/openai/v1", keyHint: "gsk_…", suggested: ["openai/gpt-oss-120b", "llama-3.3-70b-versatile"] },
  { id: "openrouter", label: "OpenRouter", backend: "openrouter", baseUrl: "https://openrouter.ai/api/v1", keyHint: "sk-or-v1-…", suggested: ["qwen/qwen3-coder:free"] },
  { id: "mistral", label: "Mistral", backend: "openai-compatible", baseUrl: "https://api.mistral.ai/v1", keyHint: "key", suggested: [] },
  { id: "deepseek", label: "DeepSeek", backend: "openai-compatible", baseUrl: "https://api.deepseek.com/v1", keyHint: "sk-…", suggested: [] },
  { id: "together", label: "Together AI", backend: "openai-compatible", baseUrl: "https://api.together.xyz/v1", keyHint: "key", suggested: [] },
  { id: "cerebras", label: "Cerebras", backend: "openai-compatible", baseUrl: "https://api.cerebras.ai/v1", keyHint: "csk-…", suggested: [] },
  { id: "omniroute", label: "OmniRoute (local)", backend: "omniroute", baseUrl: "http://localhost:20128/v1", keyOptional: true, keyHint: "optional", suggested: [] },
  { id: "ollama", label: "Ollama (local)", backend: "openai-compatible", baseUrl: "http://localhost:11434/v1", keyOptional: true, keyHint: "not needed", suggested: [] },
  { id: "custom", label: "Other OpenAI-compatible", backend: "openai-compatible", keyHint: "key", suggested: [] },
];

export function preset(id: string): Preset {
  return PRESETS.find((p) => p.id === id) ?? PRESETS[0];
}
