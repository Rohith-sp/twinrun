import Anthropic from "@anthropic-ai/sdk";
import { lookup } from "node:dns/promises";
import net from "node:net";
import { PRESETS, type PresetId } from "@/components/dashboard/providers";

/**
 * List the models a key can use, straight from the provider.
 *
 * POST so the key travels in the body, never in a URL or a log line. The key
 * is used for this one request and not stored. Runs on Vercel without the
 * TwinRun backend.
 */
export async function POST(request: Request) {
  let body: { preset?: string; apiKey?: string; baseUrl?: string };
  try {
    body = await request.json();
  } catch {
    return Response.json({ error: "Send JSON: {preset, apiKey, baseUrl}." }, { status: 400 });
  }
  const preset = PRESETS.find((p) => p.id === body.preset);
  if (!preset) return Response.json({ error: "Unknown provider." }, { status: 400 });
  const apiKey = (body.apiKey ?? "").trim();
  const baseUrl = (body.baseUrl || preset.baseUrl || "").trim().replace(/\/$/, "");
  if (preset.backend !== "gemini" && preset.backend !== "anthropic") {
    let url: URL;
    try {
      url = new URL(baseUrl);
    } catch {
      return Response.json({ error: "Enter the provider's base URL, for example https://api.openai.com/v1." }, { status: 400 });
    }
    const local = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
    // Outside development, only https: a plain-http URL would let a caller probe this server's network.
    if (url.protocol !== "https:" && !(local && process.env.NODE_ENV === "development")) {
      return Response.json({ error: "The base URL must use https. Local proxies work when the dashboard runs locally." }, { status: 400 });
    }
    if (!(local && process.env.NODE_ENV === "development") && !(await isPublicHost(url.hostname))) {
      return Response.json({ error: "The base URL must resolve to a public address." }, { status: 400 });
    }
  }
  if (!apiKey && !preset.keyOptional) return Response.json({ error: "Enter an API key first." }, { status: 400 });
  try {
    const models = await listModels(preset.id, apiKey, baseUrl);
    models.sort((a, b) => a.id.localeCompare(b.id));
    return Response.json({ models });
  } catch (error) {
    return Response.json({ error: describe(error, apiKey) }, { status: 502 });
  }
}

/** True when every address the host resolves to is publicly routable (blocks loopback, private, link-local, metadata). */
async function isPublicHost(hostname: string): Promise<boolean> {
  const host = hostname.replace(/^\[|\]$/g, "");
  try {
    const addrs = net.isIP(host) ? [{ address: host }] : await lookup(host, { all: true });
    return addrs.length > 0 && addrs.every((a) => isPublicIp(a.address));
  } catch {
    return false;
  }
}

function isPublicIp(ip: string): boolean {
  if (net.isIPv4(ip)) {
    const [a, b] = ip.split(".").map(Number);
    return !(a === 0 || a === 10 || a === 127 || a >= 224 || (a === 100 && b >= 64 && b <= 127) ||
      (a === 169 && b === 254) || (a === 172 && b >= 16 && b <= 31) || (a === 192 && b === 168) || (a === 192 && b === 0));
  }
  const v = ip.toLowerCase();
  const mapped = v.match(/^::ffff:(\d+\.\d+\.\d+\.\d+)$/);
  if (mapped) return isPublicIp(mapped[1]);
  return !(v === "::" || v === "::1" || v.startsWith("fe8") || v.startsWith("fe9") || v.startsWith("fea") || v.startsWith("feb") || v.startsWith("fc") || v.startsWith("fd") || v.startsWith("ff"));
}

type Model = { id: string; label?: string; context?: number };

async function listModels(preset: PresetId, apiKey: string, baseUrl: string): Promise<Model[]> {
  if (preset === "anthropic") {
    const client = new Anthropic({ apiKey, maxRetries: 1, timeout: 15_000 });
    const models: Model[] = [];
    for await (const model of client.models.list({ limit: 100 })) {
      models.push({ id: model.id, label: model.display_name, context: model.max_input_tokens ?? undefined });
    }
    return models;
  }
  if (preset === "gemini") {
    const models: Model[] = [];
    let pageToken = "";
    for (let page = 0; page < 10; page++) {
      const url = new URL("https://generativelanguage.googleapis.com/v1beta/models");
      url.searchParams.set("pageSize", "1000");
      if (pageToken) url.searchParams.set("pageToken", pageToken);
      const data = await getJson(url.toString(), { "x-goog-api-key": apiKey });
      for (const m of (data.models ?? []) as { name: string; displayName?: string; inputTokenLimit?: number; supportedGenerationMethods?: string[] }[]) {
        if (m.supportedGenerationMethods?.includes("generateContent")) {
          models.push({ id: m.name.replace(/^models\//, ""), label: m.displayName, context: m.inputTokenLimit });
        }
      }
      pageToken = data.nextPageToken ?? "";
      if (!pageToken) break;
    }
    return models;
  }
  const data = await getJson(`${baseUrl}/models`, apiKey ? { Authorization: `Bearer ${apiKey}` } : {});
  const rows = (Array.isArray(data) ? data : data.data ?? data.models ?? []) as { id?: string; name?: string; context_length?: number }[];
  return rows.filter((m) => m.id || m.name).map((m) => ({ id: (m.id ?? m.name) as string, context: m.context_length }));
}

class ProviderError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

async function getJson(url: string, headers: Record<string, string>) {
  const response = await fetch(url, { headers: { Accept: "application/json", ...headers }, cache: "no-store", signal: AbortSignal.timeout(15_000) });
  if (!response.ok) throw new ProviderError(response.status, `HTTP ${response.status}`);
  return response.json();
}

function describe(error: unknown, apiKey: string): string {
  const status = error instanceof ProviderError ? error.status : error instanceof Anthropic.APIError ? error.status : undefined;
  if (status === 401 || status === 403) return "The provider rejected this key. Check it and its permissions.";
  if (status === 404) return "No model list at this address. Check the base URL; you can still type a model name.";
  if (status === 429) return "The provider is rate limiting this key. Wait a moment, or type a model name.";
  if (error instanceof Error && error.name === "TimeoutError") return "The provider did not answer within 15 seconds.";
  const message = error instanceof Error ? error.message : String(error);
  return `Could not list models (${apiKey ? message.replaceAll(apiKey, "[key]") : message}). You can still type a model name.`;
}
