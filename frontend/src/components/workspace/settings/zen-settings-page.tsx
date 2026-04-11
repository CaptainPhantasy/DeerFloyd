"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircleIcon,
  CheckIcon,
  Loader2Icon,
  RefreshCwIcon,
  XIcon,
  ZapIcon,
} from "lucide-react";
import { useCallback, useMemo, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { useI18n } from "@/core/i18n/hooks";
import { cn } from "@/lib/utils";

import { SettingsSection } from "./settings-section";

// ---------------------------------------------------------------------------
// Types -- mirror deerflow_integration.py response shapes
// ---------------------------------------------------------------------------

interface ZenModel {
  name: string;
  model: string;
  display_name: string;
  provider: string;
  source: "zen" | "portkey";
  description: string;
  supports_thinking: boolean;
  supports_vision: boolean;
  context_window: number;
  input_price: number | null;
  output_price: number | null;
}

interface ZenRoleEntry {
  role: string;
  assigned: boolean;
  model: { model_id: string; display_name: string; provider: string } | null;
}

// ---------------------------------------------------------------------------
// API layer -- calls deerflow_integration.py on port 8464
// ---------------------------------------------------------------------------

const ZEN_API = "http://localhost:8464";

async function fetchZenModels(): Promise<ZenModel[]> {
  const res = await fetch(`${ZEN_API}/api/models`);
  if (!res.ok) throw new Error(`Zen API error: ${res.status}`);
  const data = (await res.json()) as { models: ZenModel[] };
  return data.models;
}

async function fetchZenRoles(): Promise<ZenRoleEntry[]> {
  const res = await fetch(`${ZEN_API}/api/roles`);
  if (!res.ok) throw new Error(`Zen API error: ${res.status}`);
  const data = (await res.json()) as { roles: ZenRoleEntry[] };
  return data.roles;
}

async function assignRole(role: string, modelId: string): Promise<void> {
  const res = await fetch(`${ZEN_API}/api/roles/${role}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ model_id: modelId }),
  });
  if (!res.ok) throw new Error(`Failed to assign role: ${res.status}`);
}

async function clearRole(role: string): Promise<void> {
  const res = await fetch(`${ZEN_API}/api/roles/${role}`, { method: "DELETE" });
  if (!res.ok) throw new Error(`Failed to clear role: ${res.status}`);
}

async function refreshModels(): Promise<void> {
  const res = await fetch(`${ZEN_API}/api/refresh`, { method: "POST" });
  if (!res.ok) throw new Error(`Failed to refresh: ${res.status}`);
}

interface RoleTestResult {
  role: string;
  status: "pass" | "fail" | "unassigned";
  model: string | null;
  latency_ms: number | null;
  error: string | null;
}

interface TestRolesResponse {
  results: RoleTestResult[];
  passed: number;
  total_assigned: number;
}

async function testAllRoles(): Promise<TestRolesResponse> {
  const res = await fetch(`${ZEN_API}/api/test-roles`, { method: "POST" });
  if (!res.ok) throw new Error(`Test failed: ${res.status}`);
  return res.json() as Promise<TestRolesResponse>;
}

// ---------------------------------------------------------------------------
// Provider filter logic
// ---------------------------------------------------------------------------

type ProviderFilter =
  | "all"
  | "gpt"
  | "claude"
  | "gemini"
  | "other"
  | "zen"
  | "portkey";

function getProviderFilter(model: ZenModel): ProviderFilter {
  const p = model.provider.toLowerCase();
  if (p === "gpt" || p === "openai") return "gpt";
  if (p === "claude" || p === "anthropic") return "claude";
  if (p === "gemini" || p === "google") return "gemini";
  return "other";
}

function matchesFilter(model: ZenModel, filter: ProviderFilter): boolean {
  if (filter === "all") return true;
  if (filter === "zen") return model.source === "zen";
  if (filter === "portkey") return model.source === "portkey";
  return getProviderFilter(model) === filter;
}

function countByProvider(models: ZenModel[]): Record<ProviderFilter, number> {
  const counts: Record<ProviderFilter, number> = {
    all: 0,
    gpt: 0,
    claude: 0,
    gemini: 0,
    other: 0,
    zen: 0,
    portkey: 0,
  };
  for (const m of models) {
    counts[getProviderFilter(m)]++;
    counts[m.source === "portkey" ? "portkey" : "zen"]++;
    counts.all++;
  }
  return counts;
}

// ---------------------------------------------------------------------------
// Price formatter
// ---------------------------------------------------------------------------

function formatPrice(price: number | null): string {
  if (price == null) return "--";
  return `$${price.toFixed(2)}`;
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export function ZenSettingsPage() {
  const { t } = useI18n();
  const queryClient = useQueryClient();
  const [filter, setFilter] = useState<ProviderFilter>("all");
  const [testResults, setTestResults] = useState<
    Record<string, RoleTestResult>
  >({});

  const {
    data: models = [],
    isLoading: modelsLoading,
    error: modelsError,
  } = useQuery({
    queryKey: ["zen-models"],
    queryFn: fetchZenModels,
    refetchOnWindowFocus: false,
    retry: 1,
  });

  const {
    data: roles = [],
    isLoading: rolesLoading,
    error: rolesError,
  } = useQuery({
    queryKey: ["zen-roles"],
    queryFn: fetchZenRoles,
    refetchOnWindowFocus: false,
    retry: 1,
  });

  const refreshMutation = useMutation({
    mutationFn: refreshModels,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["zen-models"] });
    },
  });

  const assignMutation = useMutation({
    mutationFn: ({ role, modelId }: { role: string; modelId: string }) =>
      assignRole(role, modelId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["zen-roles"] });
    },
  });

  const clearMutation = useMutation({
    mutationFn: (role: string) => clearRole(role),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["zen-roles"] });
    },
  });

  const testMutation = useMutation({
    mutationFn: testAllRoles,
    onSuccess: (data) => {
      const map: Record<string, RoleTestResult> = {};
      for (const r of data.results) {
        map[r.role] = r;
      }
      setTestResults(map);
    },
  });

  const counts = useMemo(() => countByProvider(models), [models]);

  const filteredModels = useMemo(
    () => models.filter((m) => matchesFilter(m, filter)),
    [models, filter],
  );

  const handleFilterChange = useCallback((value: string) => {
    if (value) setFilter(value as ProviderFilter);
  }, []);

  // ---- Error state ----
  const apiError = modelsError ?? rolesError;
  if (apiError && models.length === 0) {
    return (
      <div className="space-y-8">
        <SettingsSection
          title={t.settings.zen.title}
          description={t.settings.zen.description}
        >
          <div className="flex flex-col items-center gap-4 py-12 text-center">
            <AlertCircleIcon className="text-muted-foreground size-10" />
            <div className="space-y-1">
              <p className="text-sm font-medium">
                Unable to connect to Zen API
              </p>
              <p className="text-muted-foreground text-xs">
                Ensure{" "}
                <code className="bg-muted rounded px-1 py-0.5">
                  deerflow_integration.py
                </code>{" "}
                is running on port 8464.
              </p>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                void queryClient.invalidateQueries({
                  queryKey: ["zen-models"],
                });
                void queryClient.invalidateQueries({ queryKey: ["zen-roles"] });
              }}
            >
              <RefreshCwIcon className="mr-2 size-3" />
              Retry
            </Button>
          </div>
        </SettingsSection>
      </div>
    );
  }

  // ---- Loading state ----
  if (modelsLoading || rolesLoading) {
    return (
      <div className="space-y-8">
        <SettingsSection
          title={t.settings.zen.title}
          description={t.settings.zen.description}
        >
          <div className="flex items-center justify-center py-12">
            <Loader2Icon className="text-muted-foreground size-6 animate-spin" />
          </div>
        </SettingsSection>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* ---- Model Browser ---- */}
      <SettingsSection
        title={t.settings.zen.title}
        description={t.settings.zen.description}
      >
        {/* Vendor filter */}
        <div className="mb-4 flex items-center gap-3">
          <ToggleGroup
            type="single"
            value={filter}
            onValueChange={handleFilterChange}
            variant="outline"
            size="sm"
          >
            <ToggleGroupItem value="all">All ({counts.all})</ToggleGroupItem>
            <ToggleGroupItem value="zen">Zen ({counts.zen})</ToggleGroupItem>
            <ToggleGroupItem value="portkey">
              Portkey ({counts.portkey})
            </ToggleGroupItem>
            <ToggleGroupItem value="gpt">GPT ({counts.gpt})</ToggleGroupItem>
            <ToggleGroupItem value="claude">
              Claude ({counts.claude})
            </ToggleGroupItem>
            <ToggleGroupItem value="gemini">
              Gemini ({counts.gemini})
            </ToggleGroupItem>
            <ToggleGroupItem value="other">
              Other ({counts.other})
            </ToggleGroupItem>
          </ToggleGroup>

          <div className="flex-1" />

          <Button
            variant="outline"
            size="sm"
            disabled={refreshMutation.isPending}
            onClick={() => refreshMutation.mutate()}
          >
            <RefreshCwIcon
              className={cn(
                "mr-2 size-3",
                refreshMutation.isPending && "animate-spin",
              )}
            />
            Refresh
          </Button>
        </div>

        {/* Model cards grid */}
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {filteredModels.map((model) => (
            <ModelCard
              key={model.model}
              model={model}
              roles={roles}
              onAssign={(role) =>
                assignMutation.mutate({ role, modelId: model.model })
              }
            />
          ))}
        </div>

        {filteredModels.length === 0 && (
          <p className="text-muted-foreground py-8 text-center text-sm">
            No models match the selected filter.
          </p>
        )}
      </SettingsSection>

      <Separator />

      {/* ---- Role Assignments ---- */}
      <SettingsSection
        title={t.settings.zen.rolesTitle}
        description={t.settings.zen.rolesDescription}
      >
        <div className="mb-3 flex items-center gap-3">
          <Button
            variant="outline"
            size="sm"
            disabled={testMutation.isPending}
            onClick={() => testMutation.mutate()}
          >
            {testMutation.isPending ? (
              <Loader2Icon className="mr-2 size-3 animate-spin" />
            ) : (
              <ZapIcon className="mr-2 size-3" />
            )}
            {testMutation.isPending ? "Testing..." : "Test All Roles"}
          </Button>
          {testMutation.isSuccess && (
            <span className="text-xs">
              <span
                className={
                  testMutation.data.passed === testMutation.data.total_assigned
                    ? "text-green-600"
                    : "text-yellow-600"
                }
              >
                {testMutation.data.passed}/{testMutation.data.total_assigned}{" "}
                passed
              </span>
            </span>
          )}
          {testMutation.isError && (
            <span className="text-xs text-red-500">
              Test failed — is Zen API running?
            </span>
          )}
        </div>
        <div className="space-y-2">
          {roles.map((entry) => (
            <RoleRow
              key={entry.role}
              entry={entry}
              models={models}
              onAssign={(modelId) =>
                assignMutation.mutate({ role: entry.role, modelId })
              }
              onClear={() => clearMutation.mutate(entry.role)}
              isPending={assignMutation.isPending || clearMutation.isPending}
              testResult={testResults[entry.role]}
            />
          ))}
        </div>
      </SettingsSection>

      {/* ---- Status footer ---- */}
      <div className="text-muted-foreground flex items-center gap-2 text-xs">
        <span>{models.length} models cached</span>
        {refreshMutation.isSuccess && (
          <>
            <span>*</span>
            <span className="text-green-600">Refreshed</span>
          </>
        )}
        {refreshMutation.isError && (
          <>
            <span>*</span>
            <span className="text-red-500">Refresh failed</span>
          </>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// ModelCard
// ---------------------------------------------------------------------------

function ModelCard({
  model,
  roles,
  onAssign,
}: {
  model: ZenModel;
  roles: ZenRoleEntry[];
  onAssign: (role: string) => void;
}) {
  // Find which roles this model is assigned to
  const assignedRoles = roles
    .filter((r) => r.model?.model_id === model.model)
    .map((r) => r.role);

  return (
    <div className="flex flex-col gap-2 rounded-lg border p-4">
      <div className="flex items-start gap-3">
        <img
          alt={`${model.provider} logo`}
          className="bg-background size-5 rounded-full p-0.5 ring-1 dark:invert"
          height={20}
          width={20}
          src={`https://models.dev/logos/${providerToLogoKey(model.provider)}.svg`}
        />
        <div className="min-w-0 flex-1">
          <div className="truncate text-sm font-semibold">
            {model.display_name}
          </div>
          <div className="text-muted-foreground text-xs">{model.model}</div>
        </div>
      </div>

      <div className="text-muted-foreground grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
        <span>Input: {formatPrice(model.input_price)}/1M</span>
        <span>Output: {formatPrice(model.output_price)}/1M</span>
        <span>Context: {(model.context_window / 1000).toFixed(0)}K</span>
        <span>Provider: {model.provider}</span>
      </div>

      <div className="flex flex-wrap gap-1">
        <Badge
          variant={model.source === "portkey" ? "default" : "outline"}
          className={cn(
            "text-[10px]",
            model.source === "portkey"
              ? "bg-purple-600 text-white"
              : "border-green-600 text-green-600",
          )}
        >
          {model.source === "portkey" ? "Portkey" : "Zen"}
        </Badge>
        {model.supports_thinking && (
          <Badge variant="secondary" className="text-[10px]">
            Thinking
          </Badge>
        )}
        {model.supports_vision && (
          <Badge variant="secondary" className="text-[10px]">
            Vision
          </Badge>
        )}
      </div>

      {assignedRoles.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {assignedRoles.map((role) => (
            <Badge
              key={role}
              variant="outline"
              className="text-[10px] capitalize"
            >
              <CheckIcon className="mr-1 size-2.5" />
              {role}
            </Badge>
          ))}
        </div>
      )}

      {/* Quick assign dropdown */}
      <Select onValueChange={onAssign}>
        <SelectTrigger className="mt-1 h-7 text-xs">
          <SelectValue placeholder="Assign to role..." />
        </SelectTrigger>
        <SelectContent>
          {roles.map((r) => (
            <SelectItem
              key={r.role}
              value={r.role}
              className="text-xs capitalize"
            >
              {r.role}
              {r.assigned ? ` (${r.model?.display_name ?? "assigned"})` : ""}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}

// ---------------------------------------------------------------------------
// RoleRow
// ---------------------------------------------------------------------------

function RoleRow({
  entry,
  models,
  onAssign,
  onClear,
  isPending,
  testResult,
}: {
  entry: ZenRoleEntry;
  models: ZenModel[];
  onAssign: (modelId: string) => void;
  onClear: () => void;
  isPending: boolean;
  testResult?: RoleTestResult;
}) {
  return (
    <div className="flex items-center gap-3 rounded-md border px-3 py-2">
      <span className="w-24 text-sm font-medium capitalize">{entry.role}</span>
      <Select
        value={entry.model?.model_id ?? ""}
        onValueChange={onAssign}
        disabled={isPending}
      >
        <SelectTrigger className="h-8 flex-1 text-xs">
          <SelectValue placeholder="Select a model..." />
        </SelectTrigger>
        <SelectContent>
          {models.map((m) => (
            <SelectItem key={m.model} value={m.model} className="text-xs">
              <span
                className={cn(
                  "mr-1 inline-block rounded px-1 text-[9px] font-bold",
                  m.source === "portkey"
                    ? "bg-purple-600 text-white"
                    : "bg-green-600/20 text-green-600",
                )}
              >
                {m.source === "portkey" ? "PK" : "ZN"}
              </span>
              {m.display_name}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {/* Test result indicator */}
      {testResult?.status === "pass" && (
        <span
          className="flex items-center gap-1 text-xs text-green-600"
          title={`${testResult.latency_ms}ms`}
        >
          <CheckIcon className="size-3.5" />
          {testResult.latency_ms}ms
        </span>
      )}
      {testResult?.status === "fail" && (
        <span
          className="flex items-center gap-1 text-xs text-red-500"
          title={testResult.error ?? "Failed"}
        >
          <AlertCircleIcon className="size-3.5" />
          Fail
        </span>
      )}
      {testResult?.status === "unassigned" && (
        <span className="text-muted-foreground text-xs">--</span>
      )}
      {entry.assigned && (
        <Button
          variant="ghost"
          size="icon"
          className="size-8 shrink-0"
          onClick={onClear}
          disabled={isPending}
        >
          <XIcon className="size-3.5" />
        </Button>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/** Map provider family names to models.dev logo keys */
function providerToLogoKey(provider: string): string {
  const map: Record<string, string> = {
    gpt: "openai",
    openai: "openai",
    claude: "anthropic",
    anthropic: "anthropic",
    gemini: "google",
    google: "google",
  };
  return map[provider.toLowerCase()] ?? "opencode";
}
